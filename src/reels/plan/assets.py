"""The asset library: B-roll, screen recordings and product shots a visual plan may use (Phase 16).

Two places: `assets/` (shared, licensed, committed sidecars and small files only) and `projects/<slug>/assets/`
(the creator's own recordings, never committed). Each file has a sidecar `<file>.json` with kind, tags and licence.
Duration and size are MEASURED with ffprobe, never trusted from the sidecar.
"""
from __future__ import annotations

import csv
import re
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


# --- ranking candidates for one idea (Objective 2) ---------------------------------------------------------------------
# A candidate must SHOW the line (ghost-editor's rule, as an idea: "no picture beats a weak one"). Ranking is an order of
# plain tests, not weighted percentages, so the reason a clip won can be said in one line:
#   gates   licence and sidecar clean, long enough, not shown already in this reel, not rejected by the creator,
#           names the idea (a specific word, not only a mood word such as "money" or "people"; one word is enough
#           only when the concept is Claude's reviewed reading, never a draft's)
#   order   how well it names the idea (the whole phrase or two specific words, then one) > how much of it survives the
#           stage crop > enough pixels for the stage > the creator's own footage before shared stock > id
GENERIC = frozenset({"money", "people", "person", "man", "woman", "men", "women", "business", "technology", "tech",
                     "background", "abstract", "life", "lifestyle", "success", "work", "time", "concept", "digital",
                     "graphic", "animation", "icon", "symbol", "video", "footage", "stock", "closeup", "close-up",
                     "hand", "hands", "light", "color", "colour", "black", "white", "red", "blue", "green", "modern",
                     "beautiful", "happy", "day", "night", "still-image", "minimalism", "design", "object"})
LEVELS = ("strong", "partial")                     # accepted; "weak" (mood words only) and "none" are rejected
MIN_KEPT = 0.35                                    # under this share survives the stage crop: stock is unusable
MAX_UPSCALE = 1.5                                  # beyond this the stage shows a soft picture


def _stems(words) -> set[str]:
    from reels.plan.story_reading import stem

    out = set()
    for w in words:
        for part in re.split(r"[\s_/-]+", str(w).lower()):
            if len(part) > 2:
                out.add(stem(part))
    return out


def relevance(tags, concept: dict) -> tuple[str, list[str]]:
    """(level, the idea's words the tags name). strong: the whole phrase, or two specific words; partial: one specific
    word; weak: mood words only; none."""
    have = _stems(tags)
    words = [w for w in concept.get("words") or [] if w]
    hit = [w for w in words if _stems([w]) & have]
    specific = [w for w in hit if w not in GENERIC]
    phrase = [w for w in re.findall(r"[a-z0-9]+", str(concept.get("phrase", "")).lower()) if len(w) > 2]
    whole = len(phrase) >= 2 and all(_stems([w]) & have for w in phrase)
    level = "strong" if whole or len(specific) >= 2 else "partial" if specific else "weak" if hit else "none"
    return level, hit


def stage_box() -> tuple[int, int]:
    """The free stage a library clip plays in (the lower_stage layout's default geometry)."""
    from reels.render.layout import resolve

    _, _, w, h = resolve({"mode": "lower_stage"}).stage
    return w, h


def fit(size: tuple[int, int] | None, stage: tuple[int, int]) -> tuple[float, float]:
    """(share of the picture that survives a cover-crop into the stage, upscale needed). Unknown size: (1, 1)."""
    if not size or not size[0] or not size[1]:
        return 1.0, 1.0
    a, s = size[0] / size[1], stage[0] / max(stage[1], 1)
    return round(min(a, s) / max(a, s), 2), round(max(stage[0] / size[0], stage[1] / size[1]), 2)


def rank(assets: list[Asset], concept: dict, need_s: float = 0.0, used: set[str] | frozenset = frozenset(),
         rejected: set[str] | frozenset = frozenset(), stage: tuple[int, int] | None = None,
         kinds: tuple[str, ...] = KINDS) -> tuple[list[dict], list[dict]]:
    """(accepted candidates best first, rejected ones), each {id, level, names, kept, upscale, why}."""
    stage = stage or stage_box()
    ok, out = [], []
    for a in assets:
        if a.kind not in kinds:
            continue
        if a.problems:
            out.append({"id": a.id, "why": "not usable: " + "; ".join(a.problems)})
            continue
        if a.id in rejected:
            out.append({"id": a.id, "why": "rejected by the creator (visual_overrides.json)"})
            continue
        if a.id in used:
            out.append({"id": a.id, "why": "already shown in this reel"})
            continue
        if not a.still and a.duration_s is not None and a.duration_s + 0.05 < need_s:
            out.append({"id": a.id, "why": f"{a.duration_s:.1f} s, the idea lasts {need_s:.1f} s"})
            continue
        level, names = relevance(a.tags, concept)
        if level not in LEVELS:
            if names or level == "weak":
                out.append({"id": a.id, "why": f"names only mood words ({', '.join(names)}), not what is said"})
            continue                               # a clip that names nothing of the idea is not a candidate at all
        if level == "partial" and not concept.get("sure"):
            # One word of a GUESSED reading is keyword matching, not meaning: Claude's reviewed concept can accept it.
            out.append({"id": a.id, "why": f"names one word ({names[0]}) of a draft reading of the idea; a reviewed "
                                           "meaning (stock_query) would decide"})
            continue
        kept, up = fit(a.size, stage)
        if kept < MIN_KEPT and a.licence != "own":
            out.append({"id": a.id, "why": f"only {kept:.0%} of it survives the stage crop"})
            continue                               # the creator's own clip is never refused for its shape: QA warns
        if up > MAX_UPSCALE:
            out.append({"id": a.id, "why": f"too small for the stage (x{up} upscale)"})
            continue
        why = (f"names {', '.join(names)} ({level}); {kept:.0%} survives the stage crop"
               + (f"; x{up} upscale" if up > 1.0 else "") + ("; your own footage" if a.licence == "own" else ""))
        ok.append({"id": a.id, "level": level, "names": names, "kept": kept, "upscale": up, "why": why,
                   "_key": (LEVELS.index(level), -len([n for n in names if n not in GENERIC]), -kept, up > 1.0,
                            a.licence != "own", a.scope != "project", a.id)})
    ok.sort(key=lambda c: c.pop("_key"))
    return ok, out
