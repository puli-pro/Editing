"""Cuts already in the footage: where the source itself changes shot (an edited drama, a documentary, an interview
cut between two cameras). Measured once per take with FFmpeg's scene score (no model), in analysis/shots.json.

A raw talking-head take has none, and then nothing downstream changes. When the source does cut, the picture
changes there by itself, so:
  - pacing and the hold limit count a source cut as a change of picture (no punch-in needed to wake a held shot);
  - a plan cut that lands on a different source shot is not a jump cut (the camera angle already changed);
  - QA's change density and retention count source cuts, and its eye-line and cut-rhythm checks skip plan cuts that
    change shot, where the crop must follow a different face (speaker-following is correct there);
  - the Story Graph draft prefers idea boundaries at shot changes (dialogue: a new shot is often a new speaker).
"""
from __future__ import annotations

import bisect
from pathlib import Path

SHOTS_VERSION = 1
EDGE_S = 0.15          # a source cut this close to a segment's edge belongs to the plan cut itself


def detect(src: Path, video_offset: float = 0.0) -> list[float]:
    """Source-time seconds where the footage cuts to a new shot (hard cuts)."""
    from reels.refs.measure import detect_cuts

    return [round(t + video_offset, 3) for t in detect_cuts(src)]


def measure(project, log=print) -> dict:
    """Detect every take's cuts and write analysis/shots.json: {"version": 1, "sources": {name: [t, ...]}}."""
    probes = project.read_json(project.analysis / "probe.json")
    out: dict = {"version": SHOTS_VERSION, "sources": {}}
    for src in project.sources():
        if src.name not in probes:
            continue
        cuts = detect(src, float(probes[src.name].get("video_offset") or 0.0))
        out["sources"][src.name] = cuts
        dur = float(probes[src.name].get("duration") or 0) or 1.0
        log(f"shots  {src.name}: " + (f"{len(cuts)} cut(s) already in the footage "
                                      f"(a shot every {dur / (len(cuts) + 1):.1f} s on average)" if cuts
                                      else "one continuous shot"))
    project.write_json(project.analysis / "shots.json", out)
    return out


def load(project, make: bool = False, log=print) -> dict[str, list[float]]:
    """{source name: [cut times]}. Missing file: measured now when `make`, else {} (every take one shot)."""
    path = project.analysis / "shots.json"
    if path.exists():
        data = project.read_json(path)
        if isinstance(data, dict) and data.get("version") == SHOTS_VERSION:
            return {k: [float(t) for t in v] for k, v in (data.get("sources") or {}).items()}
    if make and (project.analysis / "probe.json").exists():
        return measure(project, log)["sources"]
    return {}


def shot_index(cuts: list[float], t: float) -> int:
    """Which shot of a take time `t` falls in (0 = before the first cut)."""
    return bisect.bisect_right(cuts, t)


def inside(cuts: list[float], start: float, end: float) -> list[float]:
    """Source cuts strictly inside [start, end], away from its edges."""
    return [c for c in cuts if start + EDGE_S < c < end - EDGE_S]


def changes_shot(shots: dict, a_source: str, a_end: float, b_source: str, b_start: float) -> bool:
    """Does the cut from (a_source at a_end) to (b_source at b_start) show a different source shot?
    A different take counts as a change only through the caller's own rule; this answers within one take."""
    if a_source != b_source:
        return False
    cuts = shots.get(a_source) or []
    if not cuts:
        return False
    return shot_index(cuts, a_end - EDGE_S) != shot_index(cuts, b_start + EDGE_S)


def output_edges(segments, shots: dict) -> list[float]:
    """Output times of the source cuts the kept segments contain. `segments`: objects or dicts with source, start,
    end and a duration (Resolved) or end - start (render info)."""
    out, t = [], 0.0
    for s in segments:
        src, start, end = _get(s, "source"), float(_get(s, "start")), float(_get(s, "end"))
        dur = float(s.duration) if hasattr(s, "duration") else end - start
        for c in inside(shots.get(src) or [], start, end):
            out.append(round(t + (c - start), 3))
        t += dur
    return out


def plan_cut_changes(segments, shots: dict) -> list[bool]:
    """For each plan cut (between segment k-1 and k), whether the source shot changes across it."""
    return [changes_shot(shots, _get(a, "source"), float(_get(a, "end")), _get(b, "source"), float(_get(b, "start")))
            for a, b in zip(segments, segments[1:])]


def annotate(render_info: dict, shots: dict) -> dict:
    """Mark a render's segments with the source cuts they hold (`shot_cuts`, output seconds from the segment start)
    and whether the cut into them changes shot (`shot_change`). QA reads these; render info without them is a single
    shot per segment, exactly as before."""
    segs = render_info.get("segments") or []
    if not shots or not segs:
        return render_info
    changes = plan_cut_changes(segs, shots)
    for k, s in enumerate(segs):
        start, end = float(s["start"]), float(s["end"])
        s["shot_cuts"] = [round(c - start, 3) for c in inside(shots.get(s["source"]) or [], start, end)]
        s["shot_change"] = bool(k and changes[k - 1])
    return render_info


def _get(s, key):
    return s[key] if isinstance(s, dict) else getattr(s, key)


def cuts_for(shots: dict, source: str | None) -> list[float]:
    """The cuts of one take; a word without a source name (older single-take transcripts) belongs to the only take."""
    if source:
        return shots.get(source) or []
    return next(iter(shots.values())) if len(shots) == 1 else []
