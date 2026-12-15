"""`reels assets fetch <slug>`: retrieve licence-safe stock footage for the Visual Plan's open requests (tier 3).

Before this module the sources ladder stopped at a REQUEST: an idea the story marked `real_world_broll` got the face
until someone found footage by hand. Here the request is served, under the rules the asset review set
(docs/asset-resolution-review.md):

  - only when the brief gives the standing OK (`visuals.allow_web_media: true`) and the creator runs the command;
  - only Pexels and Pixabay video (never music), with the API key from the environment (`.env`, never printed);
  - portrait or square first, at least 1080 px on the short side when available, at least as long as the idea;
  - each file lands in projects/<slug>/assets/stock/ with a sidecar (kind broll, tags from the query, licence, page,
    author) and a row in projects/<slug>/assets/LICENSES.csv, so `reels visuals` matches it as a library asset (tier 1)
    on the next build, and QA checks it like any other picture;
  - the Visual Plan's external budget (`max_external_per_60s`) already capped the requests.

Endpoints and field names follow the providers' public documentation as of 2026-12; they were not exercised against
the live APIs here (no keys on this machine). `--dry-run` shows what would be searched without any network call.
"""
from __future__ import annotations

import csv
import json
import os
import re
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path
from typing import Callable

PROVIDERS = ("pexels", "pixabay")
KEY_ENV = {"pexels": "PEXELS_API_KEY", "pixabay": "PIXABAY_API_KEY"}
LICENCE = {"pexels": "Pexels licence", "pixabay": "Pixabay licence"}
MAX_BYTES = 80 * 1024 * 1024        # a B-roll clip for a reel never needs more; refuse anything larger
TIMEOUT_S = 30
UA = "reels-editor/1.0 (stock fetcher)"


def pending(project) -> list[dict]:
    """The Visual Plan's open stock requests: tier 3, with queries, not dropped by the budget."""
    p = project.analysis / "visuals.json"
    if not p.exists():
        return []
    doc = json.loads(p.read_text(encoding="utf-8"))
    nodes = {it.get("node"): it for it in doc.get("items") or []}
    out = []
    for r in doc.get("requests") or []:
        if r.get("kind") != "stock_media" or not r.get("queries") or str(r.get("status", "")).startswith("dropped"):
            continue
        it = nodes.get(r["node"]) or {}
        need = max(0.0, float(it.get("end", 0) or 0) - float(it.get("start", 0) or 0))
        out.append({**r, "need_s": round(need, 2)})
    return out


def _get_json(url: str, headers: dict) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA, **headers})
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _download(url: str, dest: Path) -> int:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    size = 0
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp, tmp.open("wb") as f:
        while chunk := resp.read(1 << 20):
            size += len(chunk)
            if size > MAX_BYTES:
                f.close()
                tmp.unlink(missing_ok=True)
                raise ValueError(f"larger than {MAX_BYTES // (1024 * 1024)} MB; skipped")
            f.write(chunk)
    tmp.replace(dest)
    return size


def _score(w: int, h: int, dur: float, need_s: float) -> float:
    """Higher is better: portrait over square over landscape, enough pixels, long enough."""
    shape = 2.0 if h > w else (1.0 if h == w else 0.0)
    pixels = min(min(w, h) / 1080.0, 1.0)
    long_enough = 1.0 if dur >= need_s else dur / max(need_s, 0.1)
    return shape + pixels + 2.0 * long_enough


def search_pexels(query: str, key: str, need_s: float, get_json=_get_json) -> list[dict]:
    url = "https://api.pexels.com/v1/videos/search?" + urllib.parse.urlencode(
        {"query": query, "orientation": "portrait", "per_page": 8})
    data = get_json(url, {"Authorization": key})
    out = []
    for v in data.get("videos") or []:
        files = [f for f in v.get("video_files") or [] if f.get("link") and f.get("width") and f.get("height")
                 and str(f.get("file_type", "video/mp4")).endswith("mp4")]
        if not files:
            continue
        # The smallest file that still has 1080 px on its short side, else the largest.
        files.sort(key=lambda f: min(f["width"], f["height"]))
        f = next((x for x in files if min(x["width"], x["height"]) >= 1080), files[-1])
        out.append({"provider": "pexels", "id": str(v.get("id")), "url": f["link"], "width": int(f["width"]),
                    "height": int(f["height"]), "duration": float(v.get("duration") or 0), "page": v.get("url", ""),
                    "author": (v.get("user") or {}).get("name", ""), "tags": []})
    return out


def search_pixabay(query: str, key: str, need_s: float, get_json=_get_json) -> list[dict]:
    url = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode(
        {"key": key, "q": query, "per_page": 8, "safesearch": "true"})
    data = get_json(url, {})
    out = []
    for h in data.get("hits") or []:
        vids = h.get("videos") or {}
        f = next((vids[s] for s in ("large", "medium", "small") if (vids.get(s) or {}).get("url")), None)
        if not f:
            continue
        out.append({"provider": "pixabay", "id": str(h.get("id")), "url": f["url"], "width": int(f.get("width") or 0),
                    "height": int(f.get("height") or 0), "duration": float(h.get("duration") or 0),
                    "page": h.get("pageURL", ""), "author": h.get("user", ""),
                    "tags": [t.strip().lower() for t in str(h.get("tags", "")).split(",") if t.strip()]})
    return out


SEARCH = {"pexels": search_pexels, "pixabay": search_pixabay}


def fetch(project, *, dry_run: bool = False, providers: tuple[str, ...] = PROVIDERS, limit: int | None = None,
          get_json=_get_json, download: Callable[[str, Path], int] = _download, log=print) -> dict:
    """Serve the open stock requests. {"fetched": [...], "skipped": [...], "refused": reason | None}."""
    brief = project.brief()
    if not (brief.get("visuals") or {}).get("allow_web_media"):
        return {"fetched": [], "skipped": [], "refused": "brief.yaml visuals.allow_web_media is not true: the creator's "
                "standing OK for stock downloads is missing"}
    reqs = pending(project)[: limit or None]
    keys = {p: os.environ.get(KEY_ENV[p], "") for p in providers}
    usable = [p for p in providers if keys[p]]
    if not reqs:
        return {"fetched": [], "skipped": [], "refused": None}
    if not usable and not dry_run:
        names = " or ".join(KEY_ENV[p] for p in providers)
        return {"fetched": [], "skipped": [], "refused": f"no API key: add {names} to .env"}
    folder = project.root / "assets" / "stock"
    fetched, skipped = [], []
    for r in reqs:
        q = r["queries"][0] if " " in r["queries"][0] else " ".join(r["queries"][:2])   # a phrase is searched as is
        if dry_run:
            log(f"would search {', '.join(usable) or 'pexels/pixabay (no key yet)'} for {q!r} ({r['node']}, "
                f"at least {r['need_s']} s)")
            continue
        cands = []
        for p in usable:
            try:
                cands += SEARCH[p](q, keys[p], r["need_s"], get_json)
            except Exception as exc:                       # one provider failing must not stop the other
                log(f"{p}: search for {q!r} failed ({type(exc).__name__})")
        if not cands:
            skipped.append({"node": r["node"], "query": q, "why": "no result"})
            continue
        best = max(cands, key=lambda c: _score(c["width"], c["height"], c["duration"], r["need_s"]))
        folder.mkdir(parents=True, exist_ok=True)
        stem = f"{best['provider']}-{best['id']}"
        dest = folder / f"{stem}.mp4"
        if not dest.exists():
            try:
                size = download(best["url"], dest)
            except Exception as exc:
                skipped.append({"node": r["node"], "query": q, "why": f"download failed ({exc})"})
                continue
        else:
            size = dest.stat().st_size
        tags = sorted({*(t for t in r["queries"]), *(t for t in best["tags"] if re.fullmatch(r"[a-z][a-z -]{2,}", t))})
        side = {"kind": "broll", "tags": tags, "licence": LICENCE[best["provider"]], "source": best["page"],
                "author": best["author"], "fetched": date.today().isoformat(), "for_node": r["node"],
                "notes": "stock clip: muted in the reel, graded with the footage's look, placed off the face"}
        dest.with_suffix(".json").write_text(json.dumps(side, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        _licence_row(project.root / "assets", f"stock/{dest.name}", best)
        fetched.append({"node": r["node"], "file": str(dest), "bytes": size, "provider": best["provider"],
                        "size": [best["width"], best["height"]], "duration": best["duration"]})
        log(f"{r['node']}: {dest.name} ({best['width']}x{best['height']}, {best['duration']:g} s) from {best['page']}")
    return {"fetched": fetched, "skipped": skipped, "refused": None}


def _licence_row(root: Path, rel: str, c: dict) -> None:
    p = root / "LICENSES.csv"
    new = not p.exists()
    with p.open("a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["file", "source_url", "licence", "commercial_use", "attribution_required", "added"])
        w.writerow([rel, c["page"], LICENCE[c["provider"]], "yes", "no (credit appreciated)", date.today().isoformat()])
