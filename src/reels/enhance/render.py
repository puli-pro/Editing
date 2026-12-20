"""What the render takes from the enhancement stage: per-segment grades, steadying margins and shifts, the voice chain,
the music's ducking and the master fades. Only for a plan that carries an `enhance` block (`reels enhance --apply`,
or `reels plan build`); any other plan renders exactly as before."""

from __future__ import annotations

from reels.enhance import audio as au
from reels.enhance import color as co
from reels.enhance import config as cf
from reels.enhance import stability as stab
from reels.enhance.measure import load as load_measure


def for_render(project, plan: dict, preset: dict, segments: list, words_by_id: dict, log=print) -> dict | None:
    block = plan.get("enhance")
    if not isinstance(block, dict):
        return None
    doc = load_measure(project)
    if not doc:
        log("note: the plan has an enhance block but analysis/enhance.json is missing: run `uv run reels enhance "
            f"{project.slug}`; rendering without it")
        return None
    cfg = cf.settings(preset, project.brief(), plan)
    out: dict = {"looks": None, "margins": {}, "shake": {}, "voice": None, "duck": None, "fades": "", "notes": []}
    color = {**cfg["color"], **(block.get("color") or {})}
    if cf.norm(color.get("mode", "auto")) != "off":
        grades, notes = co.segment_grades(doc, segments, color)
        out["looks"] = [{"grade": g} for g in grades]
        out["notes"] += [f"colour {n}" for n in notes]
    if cf.active(cfg, "stabilize"):
        dec = stab.decide(doc, cfg["stabilize"])
        for k, s in enumerate(segments):
            d = dec.get(s.source)
            if d and d["apply"]:
                out["margins"][k] = d["margin"]
        out["notes"] += [f"steadiness {name}: {d['why']}" for name, d in dec.items()
                         if name in {s.source for s in segments}]
    if cf.active(cfg, "audio"):
        chain, notes = au.reel_chain(doc, segments, cfg["audio"])
        out["voice"] = chain or None
        out["notes"] += [f"sound {n}" for n in notes]
        if cf.switch(cfg, "audio", "duck") != "off":
            out["duck"], why = au.duck_params(doc, segments, words_by_id)
            out["notes"].append(f"sound {why}")
        if cf.switch(cfg, "audio", "fades") != "off" and segments:
            first = segments[0]
            last = segments[-1]
            total = sum(s.duration for s in segments)
            fw = words_by_id.get(first.word_ids[0]) if first.word_ids else None
            lw = words_by_id.get(last.word_ids[-1]) if last.word_ids else None
            first_t = max(0.0, fw.start - first.start) if fw else None
            last_end = total - max(0.0, last.end - lw.end) if lw else None
            out["fades"], why = au.master_fades(first_t, last_end, total, preset.get("ending") == "loop")
            out["notes"].append(f"sound {why}")
    return out


def steady(crops: list, segments: list, enh: dict | None, doc_takes: dict, probes: dict) -> None:
    """Add the measured steadying shift to the crop of every segment cut from a steadied take (in place)."""
    if not enh or not enh.get("margins"):
        return
    for k in enh["margins"]:
        s = segments[k]
        p = probes[s.source]
        crops[k].shake = stab.segment_shake(doc_takes.get(s.source), s.start, s.duration, int(p["width"]), int(p["height"]))
