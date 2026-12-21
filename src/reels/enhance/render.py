"""What the render takes from the enhancement stage: per-segment grades, steadying margins and shifts, the voice chain,
the music's ducking and the master fades. Only for a plan that carries an `enhance` block (`reels enhance --apply`,
or `reels plan build`); any other plan renders exactly as before."""

from __future__ import annotations

from reels.enhance import audio as au
from reels.enhance import color as co
from reels.enhance import config as cf
from reels.enhance import stability as stab
from reels.enhance.measure import load as load_measure


class EnhanceError(RuntimeError):
    """The plan asks for enhancement the render cannot honour as written (a clear message, never a broken graph)."""


def for_render(project, plan: dict, preset: dict, segments: list, words_by_id: dict, log=print) -> dict | None:
    block = plan.get("enhance")
    if block is None:
        return None
    if not isinstance(block, dict):
        if cf.norm(block) == "off":
            return None
        block = {}
    doc = load_measure(project)
    if not doc:
        log("note: the plan has an enhance block but analysis/enhance.json is missing: run `uv run reels enhance "
            f"{project.slug}`; rendering without it")
        return None
    from reels.enhance.measure import VERSION

    out: dict = {"looks": None, "margins": {}, "shake": {}, "voice": None, "duck": None, "fades": "", "balance": None,
                 "notes": []}
    if doc.get("version") != VERSION:
        out["notes"].append(f"measured by an older version ({doc.get('version')} < {VERSION}): `uv run reels enhance "
                            f"{project.slug}` measures again (rendering with the numbers on disk)")
    brief = project.brief()
    from reels.enhance.run import _signals

    cfg = cf.settings(preset, brief, plan, _signals(project))
    out["notes"] += cf.stale(preset, brief, plan)
    errs = cf.validate(plan.get("enhance"))
    if errs:
        raise EnhanceError("; ".join(errs))
    used = {s.source for s in segments}
    takes = doc.get("takes") or {}
    missing = sorted(n for n in used if n not in takes or takes[n].get("error"))
    for n in missing:
        out["notes"].append(f"{n}: not measured ({(takes.get(n) or {}).get('error', 'missing from analysis/enhance.json')}):"
                            f" no correction, no steadying, no balance for it")
    color = cfg["color"]
    if cf.norm(color.get("mode", "auto")) != "off":
        if color.get("look", "auto") == "auto":
            out["notes"].append("colour: no look decided yet (`reels enhance --apply`): the correction alone")
        try:
            layers, notes = co.segment_layers(doc, segments, color)
        except ValueError as exc:                      # an unknown look id: say which, never a half-built graph
            raise EnhanceError(f"colour: {exc} (library/creative/grades.yaml)") from exc
        out["looks"] = [{"grade": lay["correction"] + lay["look"]} for lay in layers]
        out["layers"] = layers
        out["notes"] += [f"colour {n}" for n in notes]
    if cf.active(cfg, "stabilize"):
        dec = stab.decide(doc, cfg["stabilize"])
        for k, s in enumerate(segments):
            d = dec.get(s.source)
            if d and d["apply"]:
                out["margins"][k] = d["margin"]
        out["notes"] += [f"steadiness {name}: {d['why']}" for name, d in dec.items() if name in used]
    if cf.active(cfg, "audio"):
        chain, notes = au.reel_chain(doc, segments, cfg["audio"])
        out["voice"] = chain or None
        out["notes"] += [f"sound {n}" for n in notes]
        gains, bal = au.take_balance(doc, segments)
        if any(gains):
            out["balance"] = gains
            out["notes"] += [f"sound balance {n}" for n in bal]
        if cf.switch(cfg, "audio", "eq") != "off":
            eqs, match = au.take_match(doc, segments)
            if any(eqs):
                out["take_eq"] = eqs
                out["notes"] += [f"sound tone {n}" for n in match]
        if cf.switch(cfg, "audio", "duck") != "off":
            out["duck"], why = au.duck_params(doc, segments, words_by_id, cfg["audio"])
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
        w, h = int(p["width"]), int(p["height"])
        crops[k].shake = stab.limit_to_crop(stab.segment_shake(doc_takes.get(s.source), s.start, s.duration, w, h),
                                            crops[k], w, h)
