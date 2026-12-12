"""The asset library: B-roll, screen recordings and product shots a visual plan may use (Phase 16).

Two places: `assets/` (shared, licensed, committed sidecars and small files only) and `projects/<slug>/assets/`
(the creator's own recordings, never committed). Each file has a sidecar `<file>.json` with kind, tags and licence.
Duration and size are MEASURED with ffprobe, never trusted from the sidecar.
"""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path

KINDS = ("screen_recording", "product_shot", "broll")
MEDIA = {".mp4", ".mov", ".png", ".jpg", ".jpeg", ".webm"}
STILLS = {".png", ".jpg", ".jpeg"}
REPO = Path(__file__).resolve().parents[3]


@dataclass
class Asset:
    id: str
    path: Path
    kind: str
    tags: list[str]
    licence: str
    scope: str                       # "shared" | "project"
    duration_s: float | None = None
    size: tuple[int, int] | None = None
    notes: str = ""
    problems: list[str] = field(default_factory=list)

    @property
    def still(self) -> bool:
        return self.path.suffix.lower() in STILLS


def _licensed_files(root: Path) -> set[str]:
    p = root / "LICENSES.csv"
    if not p.exists():
        return set()
    with p.open(encoding="utf-8", newline="") as f:
        return {(r.get("file") or "").strip() for r in csv.DictReader(f)}


def _scan(folder: Path, scope: str, licensed: set[str] | None, measure) -> list[Asset]:
    out: list[Asset] = []
    if not folder.exists():
        return out
    for f in sorted(p for p in folder.rglob("*") if p.suffix.lower() in MEDIA):
        rel = f.relative_to(folder).as_posix()
        side = f.with_suffix(".json")
        probs: list[str] = []
        meta: dict = {}
        if not side.exists():
            probs.append("no sidecar .json (kind, tags, licence)")
        else:
            try:
                meta = json.loads(side.read_text(encoding="utf-8"))
            except ValueError as exc:
                probs.append(f"sidecar is not valid JSON: {exc}")
        kind, tags, lic = meta.get("kind"), [str(t).lower() for t in meta.get("tags") or []], str(meta.get("licence") or "")
        if side.exists() and kind not in KINDS:
            probs.append(f"kind must be one of {', '.join(KINDS)}")
        if side.exists() and not tags:
            probs.append("tags are empty: the planner cannot match it to anything said")
        if side.exists() and not lic:
            probs.append("licence is empty (use `own` for your own footage)")
        if scope == "shared" and lic and lic != "own" and licensed is not None and rel not in licensed:
            probs.append("no row in assets/LICENSES.csv")
        if scope == "shared" and lic == "own":
            probs.append("a shared asset needs a real licence, not `own`")
        dur, size = measure(f)
        if dur is None and f.suffix.lower() not in STILLS:
            probs.append("ffprobe could not read it")
        out.append(Asset(id=f"{scope}:{rel}", path=f, kind=kind or "?", tags=tags, licence=lic, scope=scope,
                         duration_s=dur, size=size, notes=str(meta.get("notes") or ""), problems=probs))
    return out


def _measure(path: Path) -> tuple[float | None, tuple[int, int] | None]:
    """Duration and display size of a library file. B-roll and stock clips are usually silent, so unlike
    `ff.probe_media` (talking-head takes need sound) this reads the video stream alone."""
    try:
        from reels.ff import _rotation, ffprobe_json

        data = ffprobe_json(path)
        v = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
        if v is None:
            return None, None
        w, h = int(v["width"]), int(v["height"])
        if _rotation(v) in (90, 270):
            w, h = h, w
        dur = v.get("duration") or data.get("format", {}).get("duration")
        return (float(dur) if dur not in (None, "N/A") else None), (w, h)
    except Exception:                                   # unreadable or ffprobe missing: reported as a problem
        return None, None


def load(project=None, measure=_measure, shared_root: Path | None = None) -> list[Asset]:
    root = shared_root or REPO / "assets"
    found = _scan(root, "shared", _licensed_files(root), measure)
    if project is not None:
        found += _scan(project.root / "assets", "project", None, measure)
    return found


def match(assets: list[Asset], cues: set[str], kinds: tuple[str, ...] = KINDS, need_s: float = 0.0) -> list[tuple[Asset, int]]:
    """Usable assets whose tags meet the cues, best first. A clip must be at least `need_s` long; stills always fit."""
    hits = []
    for a in assets:
        if a.problems or a.kind not in kinds:
            continue
        if not a.still and a.duration_s is not None and a.duration_s + 0.05 < need_s:
            continue
        n = len(cues & set(a.tags))
        if n:
            hits.append((a, n))
    return sorted(hits, key=lambda h: (-h[1], h[0].scope != "project", h[0].id))
