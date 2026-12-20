"""Stage 5 of Speech Design: the picture listens too (creator, 2026-12-20).

The Phrase Map and the sequence Speech Design composed say where the reel peaks. This step turns that into picture
decisions through the engines that already exist (segment keyframes, pause tightening, padding), never new render code:

- punch on the peak   the hero of a peak phrase gets a short punch-and-settle on its own word (segment `keyframes`,
                      word-anchored, eased): fast in on the word, settling back a little while the line finishes. Only
                      on a shot with room (zoom at most `max_zoom`), never in a shot where a word sits behind the head
                      (its matte is cut frame by frame), never on a creator's segment (`pacing: manual`, own keyframes or
                      move), at most one every `punch_every_s`. One primary motion per beat (playbook decision_policy):
                      a punched phrase's lockup drops its slam.
- hold the landing    a peak followed by a real pause keeps its silence: pause tightening skips that segment.
- reaction beat       a peak or a punchline that ends a cut keeps the speaker on screen a little longer (`pad_ms` after,
                      inside the schema's limit), when the take has that silence and the next cut does not use it.

Everything this step writes is recorded on the segment (`speech_cut: {did, was}`), so a re-run restores the segment
first and a creator's own values are never lost. Times are word IDs, never seconds (hard rule 2).
"""

from __future__ import annotations

KEY = "speech_cut"


def restore(plan: dict) -> dict:
    """The plan with every segment this step changed put back as it was."""
    segs = []
    for s in plan.get("segments") or []:
        mark = s.get(KEY)
        if not isinstance(mark, dict):
            segs.append(s)
            continue
        s = {k: v for k, v in s.items() if k != KEY}
        for field, old in (mark.get("was") or {}).items():
            if old is None:
                s.pop(field, None)
            else:
                s[field] = old
        segs.append(s)
    return {**plan, "segments": segs}


def _seg_of(segs: list[dict], wid: str) -> int | None:
    return next((k for k, s in enumerate(segs) if s.get("from_word", "") <= wid <= s.get("to_word", "")), None)


def propose(plan: dict, phrases: dict, decisions: list[dict], words: list, times: dict, g: dict,
            energy: str = "mid", tighten_on: bool = False) -> dict:
    """{"segments": {segment id: {"did": [...], "set": {field: value}, "why": [...]}}, "lockups": {insert id: {...}},
    "notes": [...]}. Reads the plan with this step's earlier changes already restored."""
    cfg = g.get("cuts") or {}
    if cfg.get("enabled") is False:
        return {"segments": {}, "lockups": {}, "notes": ["cuts are off in the grammar"]}
    segs = plan.get("segments") or []
    style_max = float((((plan.get("style") or {}).get("punch_in") or {}).get("zoom") or [1.0, 1.15])[-1])
    strength = float((cfg.get("punch") or {}).get(energy, 1.08))
    by_pid = {p["id"]: p for p in phrases.get("phrases") or []}
    by_word = {w.id: k for k, w in enumerate(words)}
    behind_segs = {k for d in decisions if d.get("place") == "behind"
                   for k in (_seg_of(segs, d["from_word"]), _seg_of(segs, d["to_word"])) if k is not None}
    out: dict[str, dict] = {}
    lockups: dict[str, dict] = {}
    notes: list[str] = []
    last_punch = -1e9
    every = float(cfg.get("punch_every_s", 12.0))

    def note(seg: dict, did: str, field: str, value, why: str) -> None:
        o = out.setdefault(seg["id"], {"did": [], "set": {}, "why": []})
        o["did"].append(did)
        o["set"][field] = value
        o["why"].append(why)

    peaks = [d for d in decisions if d.get("arc") == "peak"
             or (d.get("emphasis") == "line" and (by_pid.get(d["phrase"]) or {}).get("feeling") == "humour")]
    for d in sorted(peaks, key=lambda d: times.get(d["from_word"], (0, 0))[0]):
        p = by_pid.get(d["phrase"]) or {}
        hero = p.get("hero")
        k = _seg_of(segs, hero) if hero else None
        if k is None:
            continue
        seg = segs[k]
        mine = seg.get("pacing") != "manual"
        t_hero = times.get(hero, (0.0, 0.0))[0]
        # 1. punch on the peak
        z = float(seg.get("zoom", 1.0))
        why_not = (None if mine and not seg.get("keyframes") and not seg.get("move") else "the creator's segment")
        why_not = why_not or ("a word sits behind the head in this shot" if k in behind_segs else None)
        why_not = why_not or (f"the shot is already at {z:g}x" if z > float(cfg.get("max_zoom", 1.05)) else None)
        why_not = why_not or (f"a punch {t_hero - last_punch:.1f} s after the last (at most one every {every:g} s)"
                              if t_hero - last_punch < every else None)
        why_not = why_not or ("the hero opens the shot: a punch there reads as a cut" if hero == seg.get("from_word") else None)
        if why_not is None:
            top = round(min(z * strength, style_max), 3)
            if top - z >= 0.03:
                settle = round(z + (top - z) * float(cfg.get("settle", 0.6)), 3)
                end_at = p.get("to_word") if p.get("to_word") and p["to_word"] != hero and p["to_word"] <= seg["to_word"] else "end"
                keys = [{"at": "start", "value": z}, {"at": hero, "value": z},
                        {"at": {"word": hero, "edge": "end"}, "value": top, "ease": cfg.get("punch_ease", "ease-out-expo")},
                        {"at": end_at if end_at == "end" else {"word": end_at, "edge": "end"}, "value": settle,
                         "ease": "ease-in-out"}]
                note(seg, "punch", "keyframes", {"zoom": keys},
                     f"punch to {top:g}x on '{_text(p, hero)}', the peak of its stretch, settling to {settle:g}x")
                note(seg, "punch", "tighten", False, "a punched shot keeps its timing whole (its keys are on its words)")
                last_punch = t_hero
                if d.get("insert"):
                    lockups[d["insert"]] = {"slam": False}
            else:
                notes.append(f"{d['phrase']}: no room to punch (style caps the zoom at {style_max:g}x)")
        else:
            notes.append(f"{d['phrase']}: no punch ({why_not})")
        # 2. hold the landing
        pause = p.get("pause_after") or 0
        end = p.get("to_word")
        if tighten_on and mine and end and pause >= float(cfg.get("hold_min_s", 0.35)) and seg.get("tighten") is not False:
            ke = _seg_of(segs, end)
            if ke is not None and segs[ke].get("to_word") != end:
                note(segs[ke], "hold", "tighten", False,
                     f"'{p.get('text', '')}' lands, then {pause:.2f} s of silence: kept, so the line can land")
        # 3. reaction beat
        ke = _seg_of(segs, end) if end else None
        if ke is not None and segs[ke].get("to_word") == end and segs[ke].get("pacing") != "manual" and end in by_word:
            i = by_word[end]
            nxt = words[i + 1] if i + 1 < len(words) else None
            gap = (nxt.start - words[i].end) if nxt and nxt.source == words[i].source else float(cfg.get("reaction_ms", 300)) / 1000
            follows = ke + 1 < len(segs) and nxt is not None and segs[ke + 1].get("from_word") == nxt.id
            pad = list(segs[ke].get("pad_ms") or [60, 120])
            want = min(int(cfg.get("reaction_ms", 300)), int((gap - 0.05) * 1000))
            if not follows and want > pad[1] and gap >= float(cfg.get("reaction_min_s", 0.25)):
                note(segs[ke], "reaction", "pad_ms", [pad[0], want],
                     f"after '{p.get('text', '')}' the speaker stays on screen {want} ms: the reaction is part of the line")
    return {"segments": out, "lockups": lockups, "notes": notes}


def _text(p: dict, wid: str) -> str:
    return next((r["text"] for r in p.get("words") or [] if r["id"] == wid), wid)


def apply(plan: dict, proposal: dict) -> tuple[dict, list[str]]:
    """Write the proposal (on a restored plan): each segment keeps what it was under `speech_cut.was`."""
    segs, done = [], []
    for s in plan.get("segments") or []:
        p = proposal["segments"].get(s.get("id"))
        if not p:
            segs.append(s)
            continue
        was = {f: s.get(f) for f in p["set"]}
        s = {**s, **p["set"], KEY: {"did": sorted(set(p["did"])), "was": was, "why": p["why"]}}
        done.append(f"{s['id']}: " + "; ".join(p["why"]))
        segs.append(s)
    ins = []
    for e in plan.get("inserts") or []:
        ch = proposal["lockups"].get(e.get("id"))
        if ch and isinstance(e.get("data"), dict):
            e = {**e, "data": {**e["data"], **ch}}
        ins.append(e)
    return {**plan, "segments": segs, "inserts": ins}, done
