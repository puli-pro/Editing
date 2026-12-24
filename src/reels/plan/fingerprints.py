"""What a render reads besides the plan, as hashes: so a change to any of it is seen, never silently rendered.

Audit 2026-12-13: a re-transcription renumbered the words and the unchanged plan still validated; a graphic kept its old
text after the plan changed; a glossary or brief edit after approval changed the final's captions.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from reels.project import Project

# The plan fields that change a graphic's pixels. Position (x, y, scale) does not: the file is the same.
INSERT_FIELDS = ("template", "text", "data", "number", "emph", "accent", "compact", "pip", "from_word", "to_word")
STAMP_VERSION = 2


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _file(path: Path) -> str | None:
    if not path.is_file():
        return None
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def transcript_hash(project: Project) -> str | None:
    """The hash a plan records in `transcript`: word IDs only mean something against this exact words.json."""
    return _file(project.words_path)


def transcript_check(project: Project, plan: dict) -> tuple[list[str], list[str]]:
    """(errors, warnings) for the plan's `transcript` against words.json. A plan written against another transcript
    may point its word IDs at other words (one split word renumbers everything after it), so it is refused."""
    now = transcript_hash(project)
    have = plan.get("transcript")
    if not have:
        return [], ["the plan does not record which transcript its word IDs refer to; `reels plan build` writes "
                    "`transcript`, so a later re-transcription cannot silently move the cuts"]
    if now and have != now:
        return [f"words.json changed after this plan was written, so its word IDs may now point at other words. Check "
                f"every segment, insert and moment against analysis/takes_packed.md, then set \"transcript\": \"{now}\" "
                "in edit_plan.json"], []
    return [], []


def glossary_terms(project: Project) -> list[str]:
    from reels.learn.glossary import english_terms

    return sorted({*(str(g) for g in project.brief().get("glossary") or []), *english_terms()})


# Measurements the render reads besides the plan (audit 2026-12-18): re-running `reels look`, `reels eyes`,
# `reels hands` or `reels prosody` after approval changes colours, crops, placement or levels of the final.
ANALYSIS_INPUTS = ("look.json", "faces.json", "hands.json", "prosody.json", "probe.json", "diagnostics.json",
                   "enhance.json")
# Labels added in inputs version 2. An approval made before them did not cover them: the final says so, never refuses.
INPUTS_VERSION = 2
V2_PREFIXES = ("analysis ", "file ")
PATH_EXTS = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg",
             ".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".json", ".ass", ".ttf", ".otf"}


def _plan_paths(node, found: set) -> None:
    """Every string in the plan that names a media or data file (an asset, a stage clip, a background, a sound)."""
    if isinstance(node, dict):
        for v in node.values():
            _plan_paths(v, found)
    elif isinstance(node, list):
        for v in node:
            _plan_paths(v, found)
    elif isinstance(node, str) and len(node) < 300 and "\n" not in node and ("/" in node or "\\" in node) \
            and Path(node).suffix.lower() in PATH_EXTS:
        found.add(node)


def _resolve(project: Project, repo: Path, ref: str) -> Path | None:
    p = Path(ref)
    for cand in ([p] if p.is_absolute() else [project.root / p, repo / p]):
        if cand.is_file():
            return cand
    return None


def render_inputs(project: Project, plan: dict) -> dict[str, str | None]:
    """{label: hash} of everything the final reads besides the plan and the preset: the transcript, the brief, the
    caption glossary, the measurements (look, faces, hands, prosody, probe, diagnostics), the music bed, every graphic
    file, and every other file the plan names anywhere (stock clips, stage clips, assets, sounds)."""
    from reels.paths import find_repo_root

    repo = find_repo_root()
    out = {"transcript (words.json)": _file(project.words_path),
           "brief.yaml": _file(project.root / "brief.yaml"),
           "caption glossary": _sha(json.dumps(glossary_terms(project), ensure_ascii=False).encode("utf-8"))}
    for name in ANALYSIS_INPUTS:
        if (project.analysis / name).is_file():
            out[f"analysis {name}"] = _file(project.analysis / name)
    music = (plan.get("music") or {}).get("file")
    if music:
        out[f"music {music}"] = _file(repo / str(music))
    named = {str(music)} if music else set()
    for ins in plan.get("inserts") or []:
        if ins.get("file"):
            out[f"graphic {ins.get('id')}"] = _file(project.root / ins["file"])
            named.add(str(ins["file"]))
    audio = plan.get("audio") if isinstance(plan.get("audio"), dict) else {}
    sepc = audio.get("separation")
    if (sepc.get("use") if isinstance(sepc, dict) else sepc is True):
        # The separated stems are what the final plays instead of the takes' own audio (reels.audio.separate).
        stems = project.analysis / "stems"
        for d in sorted(stems.iterdir()) if stems.is_dir() else []:
            for name in ("voice.wav", "music.wav"):
                if (d / name).is_file():
                    out[f"stems {d.name}/{name}"] = _file(d / name)
    refs: set = set()
    _plan_paths(plan, refs)
    for ref in sorted(refs - named):
        hit = _resolve(project, repo, ref)
        if hit is not None:
            out[f"file {ref}"] = _file(hit)
    return out


def compare_inputs(then: dict, now: dict, version: int | None) -> tuple[list[str], list[str]]:
    """(changed, not covered). A label only in `now` that an older approval could not have recorded is not covered
    (a warning); any other difference is a change (a refusal)."""
    changed, uncovered = [], []
    for k in sorted({*then, *now}):
        if then.get(k) == now.get(k):
            continue
        if k not in then and (version or 1) < INPUTS_VERSION and k.startswith(V2_PREFIXES):
            uncovered.append(k)
        else:
            changed.append(k)
    return changed, uncovered


def insert_fingerprint(entry: dict) -> str:
    return _sha(json.dumps({k: entry.get(k) for k in INSERT_FIELDS}, sort_keys=True, ensure_ascii=False).encode("utf-8"))


def insert_context(project_root: Path, entry: dict, window_s: float | None, offsets: dict[str, float]) -> dict:
    """What else draws a graphic besides its plan entry, the same parts the insert cache keys on: the length of its word
    window in the reel (a cut inside it changes it), when each word it is timed on plays, the look measured from the
    footage (`reels look`), the template and page code, and the installed HyperFrames."""
    from reels.paths import find_repo_root
    from reels.render import insert_cache
    from reels.render.insert import FONTS, plan_accent

    repo = find_repo_root()
    chosen, look = plan_accent(project_root), _file(project_root / "analysis" / "look.json")
    template = entry.get("template") or ""
    return {"window": None if window_s is None else round(float(window_s), 2),
            "words": {k: round(float(v), 2) for k, v in sorted(offsets.items())},
            "look": f"{look}:{chosen}" if chosen else look,      # the plan's own accent recolours every graphic
            "source": insert_cache.source_fingerprint(repo, repo / "hyperframes" / "templates" / template, FONTS),
            "hyperframes": insert_cache.hyperframes_version(repo)}


CONTEXT_LABELS = {"window": "its word window's length in the reel", "words": "when its words play",
                  "look": "the look (reels look)", "source": "the template or page code",
                  "hyperframes": "the HyperFrames version"}


def _sidecar(project_root: Path, entry: dict) -> Path:
    return (project_root / entry["file"]).with_suffix(".src.json")


def stamp_insert(project_root: Path, entry: dict, context: dict | None = None) -> None:
    """Written by `reels insert` beside the graphic: what the plan asked for, and what else drew it, when it was drawn."""
    body = {"version": STAMP_VERSION, "fingerprint": insert_fingerprint(entry)}
    if context is not None:
        body["context"] = context
    _sidecar(project_root, entry).write_text(json.dumps(body, sort_keys=True) + "\n", encoding="utf-8")


def check_inserts(project_root: Path, plan: dict, contexts: dict[str, dict] | None = None
                  ) -> tuple[list[tuple[str, str]], list[str]]:
    """([(id, what changed)], [ids drawn before stamps existed]) for the plan's drawn graphics. `contexts` holds each
    graphic's insert_context as the plan stands now; without it only the plan entry is compared."""
    stale, unstamped = [], []
    for e in plan.get("inserts") or []:
        if not (e.get("template") and e.get("file") and (project_root / e["file"]).is_file()):
            continue
        side = _sidecar(project_root, e)
        if not side.is_file():
            unstamped.append(e["id"])
            continue
        then = json.loads(side.read_text(encoding="utf-8"))
        if then.get("fingerprint") != insert_fingerprint(e):
            stale.append((e["id"], "its plan entry"))
            continue
        now = (contexts or {}).get(e["id"])
        if now is not None and then.get("context") is not None:
            changed = [CONTEXT_LABELS.get(k, k) for k in sorted({*now, *then["context"]})
                       if now.get(k) != then["context"].get(k)]
            if changed:
                stale.append((e["id"], ", ".join(changed)))
    return stale, unstamped


def stale_inserts(project_root: Path, plan: dict, contexts: dict[str, dict] | None = None) -> list[str]:
    """Ids of graphics whose plan entry (or, with `contexts`, anything else that draws them) changed since they were drawn."""
    return [i for i, _ in check_inserts(project_root, plan, contexts)[0]]


def contexts_for(project_root: Path, plan: dict, resolved: list, segments: list, words: list) -> dict[str, dict]:
    """insert_context for every drawn graphic of the plan, from the resolved plan (the same numbers `reels insert` used)."""
    from reels.plan.inserts import output_times
    from reels.render.devices_html import word_refs

    times = output_times(segments, words)
    found = {i.id: i for i in resolved}
    out = {}
    for e in plan.get("inserts") or []:
        r = found.get(e.get("id"))
        if not (e.get("template") and r is not None):
            continue
        offsets = {w: times[w][0] - r.start for w in word_refs(e.get("data") or {}) if w in times}
        out[e["id"]] = insert_context(project_root, e, r.end - r.start, offsets)
    return out
