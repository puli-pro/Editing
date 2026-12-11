"""`reels visuals <slug>`: the Visual Plan. For every idea of the Story Graph, what the viewer should SEE (Phase 16).

    idea (story node) -> intent -> primitive or asset (with a fallback chain) -> layout mode -> reason

It replaces the 4-6 s windows of `reels beats` as the planner: the length of a picture is the length of the idea.
Code measures and proposes; Claude reviews `visuals.md`, fixes the `?` fields, and adds the chosen items to
edit_plan.json `inserts`; the creator approves. Nothing here writes the plan.

Intents: process (a screen or a flow), quantity (a number's size), comparison (old vs new), sequence (an order or
a history), definition (a new term), lookup (a code or a name to type), none (the face carries it).

Restraint rules (same spirit as Phase 14, now measured against ideas): hook and call to action stay on the face; no
primitive twice in a row; after two graphics the face checks in; 6-10 beats per 45-60 s; one focal graphic at a time.

`check()` is the pre-compose validator: it runs on the visual plan (and the plan's inserts) BEFORE anything renders
and scores slideshow risk, focal pile-ups, missing assets and covered faces.
"""
from __future__ import annotations

import re

from reels.plan import beats as B
from reels.plan.assets import Asset, match
from reels.render.primitives_html import NEW_PRIMITIVES  # noqa: F401  (registers the new primitives' templates)

INTENTS = ("process", "quantity", "comparison", "sequence", "definition", "lookup", "notice", "emphasis", "none")
LAYOUTS = ("full_bleed", "lower_stage", "split_50_50", "blur_chapter", "cutout_foreground", "before_after_canvas")
PRIM_INTENT = {"flow_diagram": "process", "ui_mockup": "process", "step_checklist": "sequence",
               "code_or_search_pill": "lookup", "stat_split_card": "quantity", "comparison_strike": "comparison"}
NEED_INTENT = {"demo": "process", "metric": "quantity", "contrast": "comparison", "list": "sequence"}
INTENT_CHAIN = {
    "process": ["ui_mockup", "flow_diagram", "step_checklist"],
    "quantity": ["stat_split_card", "chart_story", "count_up"],
    "comparison": ["comparison_strike", "before_after_wipe", "stat_split_card"],
    "sequence": ["timeline", "step_checklist"],
    "definition": ["definition_card"],
    "lookup": ["code_or_search_pill"],
    "notice": ["notification"],
    "emphasis": ["kinetic_text"],
    "none": [],
}
STOP = {"that", "this", "with", "from", "have", "your", "they", "them", "then", "what", "when", "there", "were", "been", "just", "like", "very"}
NOTICE_WORDS = {"notification", "notify", "alert", "otp", "sms", "credited", "debited", "received"}
DEFINE_WORDS = {"means", "called", "stands", "known", "definition", "meaning"}
DEICTIC = {"here", "this", "these", "tap", "click", "ఇక్కడ"}
CHECK_IN_S = B.CHECK_IN_S
MIN_GRAPHIC_S = B.MIN_BEAT_S
MIN_TAPS = 2                    # one tap word is not a screen demo: "you" and "now" are not UI
FOCAL_WINDOW_S = 0.5            # two different attention grabs inside this window fight each other
STATIC_HOLD_S = 7.0             # a graphic with one move held this long is a slide


def _tokens(words, overrides, glossary):
    from reels.render.loanwords import to_english

    def shown(w) -> str:
        return (overrides.get(w.id) or to_english(w.text, glossary) or w.text).strip(".,!?\"'")

    return [(w.id, p, w.text) for w in words for p in (shown(w).lower().split() or [shown(w).lower()])]


def data_for(prim: str, cands: list[dict], toks: list, words_cues: list[str]) -> tuple[dict | None, list[str]]:
    """Data for one primitive from what this idea says, plus what still needs confirming ('?' fields)."""
    by = {c["primitive"]: c for c in cands}
    ids = [i for i, _, _ in toks]
    if prim in by and prim in B.PRIMITIVES:
        conf = list(by[prim]["confirm"])
        if prim == "step_checklist":                       # the item text is raw words (often a mid-sentence fragment)
            conf.append(f"{ids[0]}: checklist wording is copied from the speech; rewrite each item as a short step")
        return by[prim]["data"], conf
    if prim == "chart_story" and "stat_split_card" in by:
        sides = by["stat_split_card"]["data"]["sides"]
        return {"items": [{"label": s["label"] or "?", "value": re.sub(r"\D", "", s["value"]) or "0", "at": s["at"]}
                          for s in sides]}, ["chart labels and the unit: check what each number measures"]
    if prim == "before_after_wipe" and "comparison_strike" in by:
        d = by["comparison_strike"]["data"]
        return ({"before": {"text": d["old"]["text"], "at": d["old"]["at"]}, "after": {"text": d["new"]["text"], "at": d["new"]["at"]}},
                list(by["comparison_strike"]["confirm"]))
    if prim == "notification":
        k = next((i for i, t in enumerate(words_cues) if t in NOTICE_WORDS), None)
        if k is None:
            return None, []
        return {"title": "?", "body": "?", "app": "?", "icon": "bell", "at": ids[k]}, \
               [f"{ids[k]}: what does the notification say (title, one line of body) and from which app?"]
    if prim == "count_up":
        # One number said once: it counts up on its word (kinetic-text `number-count-up`, the existing effect).
        nums = [(i, t) for i, (_, t, _) in enumerate(toks) if re.fullmatch(r"\d{2,}%?", t)]
        if len(nums) != 1:
            return None, []
        i, t = nums[0]
        label = " ".join(x for _, x, _ in toks[i + 1:i + 3] if not re.fullmatch(r"\d+%?", x))
        d = {"effect": "number-count-up", "from": 0, "to": int(t.rstrip("%")), "at": ids[i]}
        if t.endswith("%"):
            d["suffix"] = "%"
        if label:
            d["label"] = label
        return d, [] if label else [f"{ids[i]}: what does the number measure? add data.label"]
    if prim == "kinetic_text":
        return None, []                                  # built in plan(): it needs the story's emphasis word
    if prim == "timeline":
        steps = [k for k, t in enumerate(words_cues) if t in B.STEP_WORDS]
        if len(steps) >= 2:
            return {"items": [{"label": "?", "when": words_cues[k].title(), "at": ids[k]} for k in steps[:5]]}, \
                   ["timeline labels: what happens at each step"]
        return None, []
    if prim == "definition_card":
        k = next((i for i, t in enumerate(words_cues) if t in DEFINE_WORDS), None)
        if k is None:
            return None, []
        return {"term": "?", "meaning": "?", "at": ids[k]}, [f"{ids[k]}: which term is being defined, and what does it mean (under 90 characters)"]
    return None, []


def _key_phrase(toks: list, node: dict) -> dict | None:
    """Kinetic text for a claim: up to 4 Latin words ending on the speaker's stressed word. Telugu script is skipped
    (character-splitting effects break it: the `latin_only` guard)."""
    for e in node.get("emphasis") or []:
        k = next((i for i, (wid, _, _) in enumerate(toks) if wid == e), None)
        if k is None or not re.fullmatch(r"[a-z][a-z'-]{3,}", toks[k][1]) or toks[k][1] in STOP:
            continue
        j = k
        while j > max(0, k - 3) and re.fullmatch(r"[a-z][a-z'-]+", toks[j - 1][1]):
            j -= 1
        phrase = toks[j:k + 1]
        if len(phrase) >= 2:
            text = " ".join(t for _, t, _ in phrase)
            return {"effect": "marker-highlight", "text": text.capitalize(), "emph": toks[k][1], "at": phrase[0][0]}
    return None


def plan(words: list, segments: list, overrides: dict | None, glossary: tuple, story: dict,
         assets: list[Asset] | None = None, prosody: dict | None = None, emphasis: list[str] | None = None,
         plan_inserts: list[dict] | None = None) -> dict:
    """The visual plan: {total_s, target, items: [...], confirm: [...], coverage}.
    `segments` are the plan's resolved segments: their punch-ins, the caption `emphasis` words and the plan's kinetic
    inserts are fixed moments the planner works AROUND (a graphic never enters within FOCAL_WINDOW_S of one)."""
    from reels.plan.inserts import output_times

    overrides = overrides or {}
    assets = assets or []
    by_word = {w.id: w for w in words}
    kept = [by_word[wid] for s in segments for wid in s.word_ids if wid in by_word]
    times = output_times(segments, words)
    total = round(sum(s.duration for s in segments), 1)
    nodes = story.get("nodes") or []
    items, confirm = [], []

    for n in nodes:
        span = [w for w in kept if n["from_word"] <= w.id <= n["to_word"]] or [by_word[n["from_word"]]]
        toks = _tokens(span, overrides, glossary)
        cues = [B.cue_of(t) for _, t, _ in toks]
        start, end = times[span[0].id][0], times[span[-1].id][1]
        cands = [c for c in B.read_window(toks) if not (c["primitive"] == "ui_mockup" and len(c["data"]["taps"]) < MIN_TAPS)
                 and not (c["primitive"] == "step_checklist" and len(set(c["cues"])) < 2)]   # one "then" is narration, not steps
        base = {"node": n["id"], "role": n["role"], "from_word": span[0].id, "to_word": span[-1].id,
                "start": round(start, 2), "end": round(end, 2), "text": n.get("claim", "")[:80]}
        if n["role"] in ("hook", "cta"):
            items.append({**base, "intent": "none", "choice": {"type": "face"}, "chain": [], "layout_mode": "full_bleed",
                          "reason": "hook: the face sells the promise" if n["role"] == "hook" else "call to action: eye contact", "score": 0.0})
            continue
        intent = (PRIM_INTENT.get(cands[0]["primitive"]) if cands else None) or NEED_INTENT.get(n.get("need", ""), None)
        if intent in (None, "process") and set(cues) & NOTICE_WORDS and not (set(cues) & {"tap", "click", "open", "enter"}):
            intent = "notice"
        if intent is None and set(cues) & DEFINE_WORDS:
            intent = "definition"
        kin = _key_phrase(toks, n) if intent is None and n["role"] == "claim" else None
        intent = intent or ("emphasis" if kin else "none")
        chain, data_by, conf_by = [], {}, {}
        if kin:
            chain, data_by, conf_by = ["kinetic_text"], {"kinetic_text": kin}, {"kinetic_text": []}
            intent = "emphasis"
        for prim in ([] if kin else INTENT_CHAIN.get(intent, [])):
            d, c = data_for(prim, cands, toks, cues)
            if d is not None:
                chain.append(prim)
                data_by[prim], conf_by[prim] = d, c
        asset_hit = None
        hits = match(assets, set(cues) | {t for _, t, _ in toks}, need_s=end - start) if intent in ("process", "none", "lookup") else []
        if hits:
            asset_hit = hits[0][0]
        score = cands[0]["score"] if cands and cands[0]["primitive"] in chain[:1] else (1.0 if chain else 0.0)
        item = {**base, "intent": intent, "chain": chain, "score": score, "layout_mode": "full_bleed"}
        if asset_hit:
            item.update(choice={"type": "asset", "asset": asset_hit.id, "kind": asset_hit.kind},
                        layout_mode="lower_stage",
                        reason=f"{asset_hit.kind.replace('_', ' ')} '{asset_hit.id}' matches what is said ({', '.join(sorted(set(cues) & set(asset_hit.tags)))}); "
                               f"it needs the lower_stage layout so the speaker stays visible (Phase 17 compositor)")
            if set(cues) & DEICTIC and asset_hit.kind == "screen_recording":
                item["annotate"] = {"primitive": "annotation", "template": B.PRIMITIVES["annotation"],
                                    "data": {"shape": "ring", "label": "?", "at": span[0].id},
                                    "note": "point at the spot on the recording: fill label and place the ring"}
                confirm.append(f"{n['id']}: annotation on {asset_hit.id}: which spot, and its label")
        elif chain:
            from reels.qa.readcheck import count_words, need_seconds, primary_text

            words_on_screen = count_words(primary_text({"template": B.PRIMITIVES[chain[0]], "data": data_by[chain[0]]}))
            if words_on_screen:                          # text the viewer must read: how long it has to stay up
                item["min_hold_s"] = round(need_seconds(words_on_screen), 2)
            item.update(choice={"type": "primitive", "name": chain[0], "template": B.PRIMITIVES[chain[0]], "data": data_by[chain[0]]},
                        reason=f"{intent}: {chain[0].replace('_', ' ')} shows it" +
                               (f" (fallbacks: {', '.join(chain[1:])})" if len(chain) > 1 else ""))
            confirm += [f"{n['id']}: {c}" for c in conf_by[chain[0]]]
        else:
            item.update(choice={"type": "face"}, reason="nothing in these words is showable: the face carries it")
        item["_conf"] = conf_by
        item["_data"] = data_by
        items.append(item)

    _restrain(items, total)
    fixed = focal_events([], plan_inserts, times, segments, emphasis)
    for it in items:
        _clear_of(it, fixed, [(w.id, times[w.id][0]) for w in kept if it["from_word"] <= w.id <= it["to_word"]])
    _assign_zoom(items)
    for it in items:
        it.pop("_conf", None)
        it.pop("_data", None)
    graphics = [i for i in items if i["choice"]["type"] != "face"]
    lo, hi = B.target_beats(total)
    return {"slug": story.get("slug"), "story_status": story.get("status", "draft"), "total_s": total, "target": [lo, hi],
            "items": items, "confirm": confirm, "count": len(graphics), "under_target": len(graphics) < lo,
            "coverage": coverage(items)}


def _clamp_ats(data, first: str):
    """Word-timed moves that would fall before the graphic's (moved) first word start on that word instead."""
    if isinstance(data, dict):
        return {k: (first if k == "at" and isinstance(v, str) and v < first else _clamp_ats(v, first)) for k, v in data.items()}
    if isinstance(data, list):
        return [_clamp_ats(v, first) for v in data]
    return data


def _clear_of(it: dict, fixed: list[dict], word_starts: list[tuple[str, float]]) -> None:
    """Planner-side focal rule: move a graphic's entry to the first word that is at least FOCAL_WINDOW_S from every fixed
    attention grab (punch-in, caption pop, kinetic title); if no such word leaves a graphic worth showing, the idea
    goes back to the face, whose own punch-in or title carries the moment."""
    if it["choice"]["type"] == "face":
        return
    t0 = it["start"] + it.get("graphic_start_s", 0.0)
    if it.get("graphic_start_s") and not it.get("graphic_from_word"):      # a face check-in: start on the next word
        first = next(((wid, t) for wid, t in word_starts if t >= t0), None)
        if first:
            it["graphic_from_word"], t0 = first
            it["graphic_start_s"] = round(t0 - it["start"], 2)
            if it["choice"]["type"] == "primitive":
                it["choice"]["data"] = _clamp_ats(it["choice"]["data"], first[0])
    hit = [e for e in fixed if abs(e["t"] - t0) < FOCAL_WINDOW_S]
    if not hit:
        return
    clear = lambda t: all(abs(e["t"] - t) >= FOCAL_WINDOW_S for e in fixed)
    new = next(((wid, t) for wid, t in word_starts if t > t0 and clear(t) and it["end"] - t >= MIN_GRAPHIC_S), None)
    what = ", ".join(sorted({e["kind"].replace("_", " ") for e in hit}))
    if new is None:
        it["choice"] = {"type": "face"}
        it["reason"] = f"a {what} at {hit[0]['t']:.1f} s already holds the eye and no later word leaves room for a graphic: the face keeps this idea"
        it.pop("graphic_start_s", None)
        it.pop("graphic_from_word", None)
        return
    wid, t = new
    it["graphic_start_s"] = round(t - it["start"], 2)
    it["graphic_from_word"] = wid
    if it["choice"]["type"] == "primitive":
        it["choice"]["data"] = _clamp_ats(it["choice"]["data"], wid)
    it["reason"] += f"; entry moved {t - t0:.1f} s to {t:.1f} s, clear of the {what} at {hit[0]['t']:.1f} s"


def _name(it: dict) -> str | None:
    c = it["choice"]
    return c.get("name") if c["type"] == "primitive" else c.get("asset") if c["type"] == "asset" else None


def _restrain(items: list[dict], total: float) -> None:
    """Variety and restraint, applied in order: no primitive twice in a row, a ceiling on graphics, face check-ins."""
    prev = None
    for it in items:
        c = it["choice"]
        if c["type"] == "primitive" and c["name"] == prev and len(it["chain"]) > 1:
            alt = next(p for p in it["chain"] if p != prev)
            c.update(name=alt, template=B.PRIMITIVES[alt], data=it["_data"][alt])
            it["reason"] += f"; {prev.replace('_', ' ')} was just used, so {alt.replace('_', ' ')} instead"
        prev = _name(it)
    prev = None
    for it in items:                                   # no alternative fits: the second one goes back to the face
        name = _name(it)
        if name and name == prev:
            it["choice"] = {"type": "face"}
            it["reason"] = f"{name.replace('_', ' ')} would repeat back to back and nothing else fits: the face holds this idea"
            name = None
        prev = name
    lo, hi = B.target_beats(total)
    graphics = [i for i in items if i["choice"]["type"] != "face"]
    for it in sorted(graphics, key=lambda x: x["score"])[:max(0, len(graphics) - hi)]:
        it["choice"] = {"type": "face"}
        it["reason"] = "dropped: more graphics than the length carries (the weakest idea goes back to the face)"
    run = 0
    for it in items:
        if it["choice"]["type"] == "face":
            run = 0
            continue
        run += 1
        if run <= B.MAX_RUN:
            continue
        if it["end"] - it["start"] - CHECK_IN_S >= MIN_GRAPHIC_S:
            it["graphic_start_s"] = CHECK_IN_S
            it["reason"] += f"; face check-in first ({CHECK_IN_S} s on the face, captions on)"
            run = 1
        else:
            it["choice"] = {"type": "face"}
            it["reason"] = "third graphic in a row and too short for a check-in: the face holds this idea"
            run = 0


def _assign_zoom(items: list[dict]) -> None:
    after_graphic = False
    for it in items:
        if it["choice"]["type"] == "face":
            it["zoom"] = ("slow push 1.00 -> 1.12 across the line" if it["role"] == "hook" else
                          "punch-in 1.18-1.22 on the first word" if after_graphic else "1.00")
            after_graphic = False if it["role"] != "hook" else after_graphic
        else:
            it["zoom"] = "1.00 (the graphic carries the moment)"
            after_graphic = True


def coverage(items: list[dict]) -> dict:
    """How much of the story has a picture, and how varied they are."""
    ideas = [i for i in items if i["role"] not in ("hook", "cta")]
    showable = [i for i in ideas if i["intent"] != "none"]
    shown = [i for i in showable if i["choice"]["type"] != "face"]
    names = [i["choice"].get("name") or i["choice"].get("asset") for i in items if i["choice"]["type"] != "face"]
    return {"family_names": sorted(set(names)), "ideas": len(ideas), "showable": len(showable), "with_picture": len(shown),
            "share_of_showable": round(len(shown) / len(showable), 2) if showable else 1.0,
            "families": len(set(names)), "graphics": len(names)}


# --- the pre-compose validator ---------------------------------------------------------------------------------------

def check(doc: dict, assets: list[Asset] | None = None, plan_inserts: list[dict] | None = None,
          times: dict | None = None, segments: list | None = None, emphasis: list[str] | None = None) -> dict:
    """Findings before anything renders: {risk: 0-10, level, errors: [], warnings: [], focal: [...]}.
    `plan_inserts` and `times` (word id -> (start, end) on the output clock) add the plan's own inserts to the focal check."""
    errors, warnings = [], []
    items = doc.get("items") or []
    by_asset = {a.id: a for a in (assets or [])}
    risk = 0.0
    prev = None
    for it in items:
        c = it["choice"]
        name = c.get("name") or c.get("asset") if c["type"] != "face" else None
        dur = it["end"] - it["start"] - it.get("graphic_start_s", 0.0)
        if name and name == prev:
            risk += 2.0
            warnings.append(f"{it['node']}: {name} twice in a row")
        prev = name
        if c["type"] == "asset":
            a = by_asset.get(c["asset"])
            if a is None:
                errors.append(f"{it['node']}: asset {c['asset']} is not in the library")
            else:
                for p in a.problems:
                    errors.append(f"{it['node']}: asset {a.id}: {p}")
                if not a.still and a.duration_s is not None and a.duration_s + 0.05 < dur:
                    errors.append(f"{it['node']}: asset {a.id} is {a.duration_s:.1f} s but the idea lasts {dur:.1f} s")
            if it.get("layout_mode") not in ("lower_stage", "split_50_50", "cutout_foreground"):
                errors.append(f"{it['node']}: an asset must not sit full-bleed over the speaker (use lower_stage, split_50_50 or cutout_foreground)")
        if it.get("layout_mode") not in LAYOUTS:
            errors.append(f"{it['node']}: unknown layout_mode {it.get('layout_mode')!r}")
        if c["type"] == "primitive":
            moves = sum(1 for v in _ats(c.get("data")))
            if dur > STATIC_HOLD_S and moves < 2:
                risk += 1.0
                warnings.append(f"{it['node']}: {dur:.1f} s on one graphic with {moves} move(s): it will read as a slide")
        if it.get("min_hold_s") and dur + 0.05 < it["min_hold_s"]:
            risk += 1.0
            warnings.append(f"{it['node']}: its text needs {it['min_hold_s']} s to read but the idea leaves {dur:.1f} s")
        if "?" in repr(c.get("data", "")) and c["type"] == "primitive":
            warnings.append(f"{it['node']}: data still has '?' fields to fill before it can render")
    cov = doc.get("coverage") or coverage(items)
    uncovered = cov["showable"] - cov["with_picture"]
    if uncovered > 0:
        risk += min(3.0, 0.75 * uncovered)
        warnings.append(f"{uncovered} showable idea(s) have no picture")
    if cov["graphics"] >= 3 and cov["families"] < 2:
        risk += 2.0
        warnings.append("every picture is the same family: the reel will look like one slide repeated")
    if cov["graphics"] == 0 and cov["ideas"] >= 4:
        risk += 3.0
        warnings.append("no pictures at all: the reel is a talking head with captions")
    focal = focal_events(items, plan_inserts, times, segments, emphasis)
    for a, b in zip(focal, focal[1:]):
        if b["t"] - a["t"] < FOCAL_WINDOW_S and a["kind"] != b["kind"]:
            risk += 1.0
            warnings.append(f"focal pile-up at {a['t']:.1f} s: {a['kind']} and {b['kind']} within {FOCAL_WINDOW_S} s; stagger one of them")
    risk = round(min(risk, 10.0), 1)
    return {"risk": risk, "level": "high" if risk >= 6 else "medium" if risk >= 3 else "low",
            "errors": errors, "warnings": warnings, "focal": focal}


def _ats(data) -> list:
    out = []
    if isinstance(data, dict):
        for k, v in data.items():
            if k == "at" and v:
                out.append(v)
            else:
                out += _ats(v)
    elif isinstance(data, list):
        for v in data:
            out += _ats(v)
    return out


PUNCH_ZOOM = 1.15              # a segment zoom from here is a clean punch-in (below it, a push or no move)


def focal_events(items: list[dict], plan_inserts: list[dict] | None = None, times: dict | None = None,
                 segments: list | None = None, emphasis: list[str] | None = None) -> list[dict]:
    """Moments that each ask for the eye: a graphic entering, a punch-in, a kinetic title, a caption emphasis pop.
    With the plan's resolved `segments` the punch-ins are the real ones (zoom >= 1.15 at a cut) and `emphasis`
    (captions.emphasis word ids) gives the caption pops; without them the visual plan's own zoom notes stand in."""
    ev = []
    for it in items:
        t0 = it["start"] + it.get("graphic_start_s", 0.0)
        if it["choice"]["type"] != "face":
            ev.append({"t": t0, "kind": "graphic", "node": it["node"]})
        elif segments is None and str(it.get("zoom", "")).startswith("punch-in"):
            ev.append({"t": it["start"], "kind": "punch", "node": it["node"]})
    if segments is not None:
        t = 0.0
        for k, s in enumerate(segments):
            if k and (s.zoom or 1.0) >= PUNCH_ZOOM and getattr(s, "transition", "ease") != "flash":
                ev.append({"t": t, "kind": "punch", "node": s.id})
            t += s.duration
    for wid in emphasis or []:
        if times and wid in times:
            ev.append({"t": times[wid][0], "kind": "caption_pop", "node": wid})
    for ins in plan_inserts or []:
        if ins.get("template") == "kinetic-text" and times and ins.get("from_word") in times:
            ev.append({"t": times[ins["from_word"]][0], "kind": "kinetic", "node": ins.get("id", "")})
    return sorted(ev, key=lambda e: e["t"])


def markdown(slug: str, doc: dict, res: dict | None = None) -> str:
    cov = doc["coverage"]
    lines = [f"# Visual plan: {slug}", "",
             f"Story: {doc['story_status']}. {doc['total_s']} s; target {doc['target'][0]}-{doc['target'][1]} graphics, proposed {doc['count']}. "
             f"{cov['with_picture']} of {cov['showable']} showable ideas have a picture; {cov['families']} picture famil{'y' if cov['families'] == 1 else 'ies'}.",
             "Review, fill the `?` fields, then add the chosen items to edit_plan.json `inserts`. Assets need the lower_stage layout (Phase 17).", ""]
    if doc.get("story_status") == "draft":
        lines += ["> The story is still a draft: review `analysis/story.json` first, the pictures follow its roles.", ""]
    lines += ["| idea | time | role | intent | picture | layout |", "|---|---|---|---|---|---|"]
    for i in doc["items"]:
        c = i["choice"]
        pic = c.get("name") or c.get("asset") or "face"
        lines.append(f"| {i['node']} | {i['start']:.1f}-{i['end']:.1f} | {i['role']} | {i['intent']} | {pic} | {i['layout_mode']} |")
    lines.append("")
    for i in doc["items"]:
        c = i["choice"]
        lines.append(f"## {i['node']} {i['role']}: {c.get('name') or c.get('asset') or 'face'} ({i['start']:.1f}-{i['end']:.1f} s)")
        lines.append(f"- why: {i['reason']}")
        lines.append(f"- zoom: {i.get('zoom', '1.00')}")
        if i.get("min_hold_s"):
            lines.append(f"- keep it on screen at least {i['min_hold_s']} s (reading time for its text)")
        if i.get("graphic_from_word"):
            lines.append(f"- graphic enters on {i['graphic_from_word']} at {i['start'] + i['graphic_start_s']:.1f} s (use it as from_word)")
        if c["type"] == "primitive":
            lines.append(f"- template `{c['template']}`; data: `{c['data']}`")
        if i.get("annotate"):
            lines.append(f"- annotate: {i['annotate']['note']}")
        if i["chain"][1:]:
            lines.append(f"- fallbacks: {', '.join(i['chain'][1:])}")
        lines.append("")
    if doc["confirm"]:
        lines += ["## Needs confirmation", ""] + [f"- {c}" for c in doc["confirm"]] + [""]
    if res:
        lines += [f"## Pre-compose check: slideshow risk {res['risk']}/10 ({res['level']})", ""]
        lines += [f"- ERROR {e}" for e in res["errors"]] + [f"- {w}" for w in res["warnings"]]
        if not (res["errors"] or res["warnings"]):
            lines.append("- clean")
        lines.append("")
    return "\n".join(lines)
