"""`reels golden snapshot|check <slug>`: prove a reel would render identically after a code, skill or prompt change.

Encoded video is not byte-reproducible (encoder threads), so the fingerprint covers everything that decides the
output instead: the resolved cuts (source, frames, zoom, push), the exact caption file, the complete FFmpeg
filtergraph (loudness left as a placeholder: it is measured from the same audio), the inserts' windows and the
sound cues. Same fingerprint -> same reel. Stored in tests/golden/fingerprints/<slug>.json (committed).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from reels.paths import find_repo_root

PARTS = ("cuts", "captions", "graph", "inserts", "sfx", "music", "moments")


def _h(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def fingerprint(slug: str) -> dict:
    from reels.plan.load import load_and_validate
    from reels.plan.qa_patch import apply_to_plan, load_patch
    from reels.project import Project, ProjectError
    from reels.render.graph import filtergraph
    from reels.render.run import caption_text_for, framing_for

    project = Project.open(slug)
    plan, result, platform, preset = load_and_validate(project)
    if not result.ok:
        raise ProjectError("plan has errors: " + "; ".join(result.errors[:3]))
    patch = load_patch(project.root, plan)
    rendered = apply_to_plan(plan, patch)
    probes = project.read_json(project.analysis / "probe.json")
    faces = project.read_json(project.analysis / "faces.json") if (project.analysis / "faces.json").exists() else {}
    from reels.render.run import _moment_factors, plan_motion, word_times_of

    default_push = float((preset.get("punch_in") or {}).get("push_in") or 1.0)
    pushes = [s.push or default_push for s in result.segments]
    ramp_zooms, motions = plan_motion(result.segments, default_push, _moment_factors(result, result.segments),
                                      word_times_of(project))
    crops, _ = framing_for(result.segments, probes, faces, ramp_zooms)
    ass = caption_text_for(project, rendered, result, preset, platform, patch) or ""
    mattes = {i.id: 900 + k for k, i in enumerate(result.inserts) if i.mode == "behind"}   # stable stand-in indices
    graph = filtergraph(result.segments, crops, "captions.ass" if ass else None, "fonts", "LOUDNORM",
                        result.inserts, pushes, None, mattes, motions)
    cuts = [[s.id, s.source, s.start, s.end, s.frames, s.zoom, s.push, s.tight] for s in result.segments]
    inserts = [[i.id, i.file, i.mode, i.start, i.end, i.x, i.y, i.scale] for i in result.inserts]
    sfx = [[c.id, c.sound, c.time, c.start, c.file, c.gain_db] for c in result.sfx]
    moments = [[m.id, m.type, m.start, m.end] for m in getattr(result, "moments", [])]
    return {
        "slug": slug,
        "duration": round(result.duration, 3),
        "cuts": _h(json.dumps(cuts)), "captions": _h(ass), "graph": _h(graph),
        "inserts": _h(json.dumps(inserts)), "sfx": _h(json.dumps(sfx)), "music": _h(json.dumps(result.music)), "moments": _h(json.dumps(moments)),
        "detail": {"segments": len(cuts), "caption_events": ass.count("Dialogue:"), "inserts": len(inserts),
                   "sfx": len(sfx)},
    }


def path(slug: str) -> Path:
    return find_repo_root() / "tests" / "golden" / "fingerprints" / f"{slug}.json"


def snapshot(slug: str) -> Path:
    out = path(slug)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(fingerprint(slug), indent=2) + "\n", encoding="utf-8")
    return out


def check(slug: str) -> list[str]:
    """Parts that changed since the snapshot (empty = identical)."""
    p = path(slug)
    if not p.exists():
        raise FileNotFoundError(f"No golden fingerprint for {slug}; run `reels golden snapshot {slug}` first")
    want = json.loads(p.read_text(encoding="utf-8"))
    have = fingerprint(slug)
    out = [f"{k}: changed" for k in PARTS if want.get(k) != have.get(k)]
    if want.get("duration") != have.get("duration"):
        out.append(f"duration: {want.get('duration')} -> {have.get('duration')} s")
    return out
