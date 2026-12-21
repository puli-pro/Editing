"""Story and motion QA (Phase 19): does the finished reel keep the promises the story and the plan made?

The older checks look at one frame or one second (caption on a face, loudness, SFX timing, a long hold). These look
at the reel as a viewer lives through it, from files that already exist: the Story Graph (what each idea is for),
the Visual Plan (what was meant to be shown), the plan, and the render's own record of segments and inserts.

Every function takes plain dicts and returns Findings, so a test can plant a defect (an idea with no picture, a hook
that is never paid, a cut that jumps the speaker's eyes) and see the check fail. Nothing here changes a plan: a
failure names the idea and the smallest fix, and the creative call stays with Claude and the creator.

Levels: `fail` for a defect a viewer feels at once (an idea promised a picture and got none, an unpaid hook, captions
that pick out nothing, a 10 s stretch with no change on screen); `warn` for things worth a look.
"""

from __future__ import annotations

import re

from reels.plan.story import importance_of, links_of, review_notes
from reels.qa.checks import Finding, visual_changes

PICTURE_NEEDS = ("structured_graphic", "real_world_broll", "custom_diagram", "layout_shift")
OUT_H = 1920

WINDOW_S = 10.0
MIN_CHANGES_PER_WINDOW = 2          # default; a preset sets pacing.min_changes_per_10s
COVER_SHARE = 0.4                   # an idea counts as shown when pictures cover this much of it ...
COVER_MIN_S = 1.0                   # ... or this many seconds, whichever is smaller
SAME_TEMPLATE_RUN = 3               # this many of one picture type in a row reads as a slideshow
DOMINANT_SHARE = 0.6                # one type above this share of four or more graphics
EYE_JUMP_PX = 60                    # eyes jump between adjacent talking-head cuts (60-80 px is a visible hop)
PATH_JUMP_PX = 80                   # the window jumps inside one segment (a follow path should glide)
REFRAME_WARN, REFRAME_FAIL = 0.6, 0.8   # share of cuts that change framing; most cuts reframing reads as flailing
MIN_CUTS_FOR_RHYTHM = 5
SKIN_HUE_DEG = 12.0                 # skin hue moved by the grade beyond this looks like another person
WPS_TOLERANCE = 0.15

# --- helpers -----------------------------------------------------------------------------------------------


def _overlap(a0: float, a1: float, b0: float, b1: float) -> float:
    return max(0.0, min(a1, b1) - max(a0, b0))


def _word_no(word_id: str | None) -> int | None:
    try:
        return int(str(word_id).split("_")[-1])
    except (TypeError, ValueError):
        return None


def _recorded_gaps(visuals: dict | None) -> set[str]:
    """Idea ids the Visual Plan already recorded as a capability gap (we cannot show it; that was said out loud)."""
    out: set[str] = set()
    for g in (visuals or {}).get("gaps") or []:
        for key in ("node", "id", "idea"):
            if isinstance(g, dict) and g.get(key):
                out.add(str(g[key]))
    return out


# --- 1. beat coverage and variety ----------------------------------------------------------------------------


def _decided_holds(visuals: dict | None) -> dict[str, str]:
    """Ideas the Visual Plan itself chose to hold on the face (tier 5), with its reason: a recorded decision, not a miss."""
    out = {}
    for it in (visuals or {}).get("items") or []:
        if (it.get("choice") or {}).get("type") == "face" and it.get("reason"):
            out[str(it["node"])] = str(it["reason"])
    return out


HOLD_MAX_S = 6.0                    # a decided face hold longer than this still earns a warning: that is a long stretch with no picture


def check_beat_coverage(story: dict | None, render_info: dict, visuals: dict | None = None,
                        held: dict[str, list[str]] | None = None) -> list[Finding]:
    """Every idea the Story Graph says needs a picture has one on screen while it is spoken.

    The Visual Plan is the record of what was decided for each idea, so the check reads it: an idea the plan chose to
    hold on the face (with a reason) is not a miss, and one the plan drew but `--apply` could not place (open `?`
    fields, `held`) is a warning that names the open fields. An idea with no such record fails."""
    nodes = (story or {}).get("nodes") or []
    if not nodes:
        return [Finding("beat coverage", "warn", "no Story Graph (analysis/story.json): coverage not checked; run `reels story`")]
    gaps = _recorded_gaps(visuals)
    shown = [(i["start"], i["end"]) for i in render_info.get("inserts") or []]
    shown += [(s_start, s_end) for s_start, s_end in _layout_spans(render_info)]
    wanting = [n for n in nodes if n.get("visual_need") in PICTURE_NEEDS]
    found: list[Finding] = []
    missing = []
    for n in wanting:
        dur = n["end"] - n["start"]
        covered = sum(_overlap(n["start"], n["end"], a, b) for a, b in shown)
        if covered < min(COVER_MIN_S, COVER_SHARE * dur):
            missing.append(n)
    decided = _decided_holds(visuals)
    for n in missing:
        nid = str(n["id"])
        dur = n["end"] - n["start"]
        if held and nid in held:
            found.append(Finding("beat coverage", "warn", f"idea {nid} ({n['start']:.1f}-{n['end']:.1f} s): the Visual Plan drew a "
                                 f"picture but could not place it, open fields: {', '.join(held[nid])}; fill them (visual_overrides.json) "
                                 "or accept the face", {"node": nid, "held": held[nid]}))
            continue
        if nid not in gaps and nid in decided:
            long = dur > HOLD_MAX_S
            found.append(Finding("beat coverage", "warn" if long else "pass",
                                 f"idea {nid} ({n['start']:.1f}-{n['end']:.1f} s) held on the face by the Visual Plan: {decided[nid]}"
                                 + (f" ({dur:.1f} s with no picture is long)" if long else ""), {"node": nid, "decided_hold": True}))
            continue
        gap = nid in gaps
        found.append(Finding(
            "beat coverage", "warn" if gap else "fail",
            f"idea {n['id']} ({n.get('role')}, {n['start']:.1f}-{n['end']:.1f} s) wants a {n['visual_need'].replace('_', ' ')} "
            f"but nothing is on screen for it" + (" (recorded as a capability gap)" if gap else
                                                   "; add a picture, or set its visual_need to face_only if the face is the point"),
            {"node": n["id"], "recorded_gap": gap}))
    if not any(f.level != "pass" for f in found):
        found.append(Finding("beat coverage", "pass", f"all {len(wanting)} idea(s) that want a picture have one on screen"
                             if wanting else "no idea asks for a picture (all face-led)"))
    return found


def _layout_spans(render_info: dict) -> list[tuple[float, float]]:
    """Stretches where the speaker moved into a layout (a window, a cutout): the picture changed even without an insert."""
    spans, t = [], 0.0
    for s in render_info.get("segments") or []:
        d = s["end"] - s["start"]
        if s.get("layout"):
            spans.append((t, t + d))
        t += d
    return spans


def check_variety(inserts: list[dict]) -> list[Finding]:
    """Pictures that differ: no long run of one type, no type that owns the reel. `inserts`: [{id, start, template}]."""
    ordered = sorted((i for i in inserts if i.get("template") and not str(i.get("id", "")).endswith("-word")
                      and i.get("template") != "speech-lockup"),
                     key=lambda i: i["start"])       # set words (word play, Speech Design) are the captions, not a picture
    if len(ordered) < 3:
        return [Finding("variety", "pass", f"{len(ordered)} graphic(s); variety not applicable")]
    names = [i["template"] for i in ordered]
    run, best, at = 1, 1, 0
    for k in range(1, len(names)):
        run = run + 1 if names[k] == names[k - 1] else 1
        if run > best:
            best, at = run, k - run + 1
    out: list[Finding] = []
    if best >= SAME_TEMPLATE_RUN:
        out.append(Finding("variety", "warn", f"{best} {names[at]} graphics in a row from {ordered[at]['start']:.1f} s; "
                           "change the picture type (a different template, a layout change, B-roll)", {"run": best}))
    top = max(set(names), key=names.count)
    if len(names) >= 4 and names.count(top) / len(names) > DOMINANT_SHARE:
        out.append(Finding("variety", "warn", f"{names.count(top)} of {len(names)} graphics are {top}; mix the picture types"))
    if not out:
        out.append(Finding("variety", "pass", f"{len(names)} graphics across {len(set(names))} type(s), no long run"))
    return out


# --- 2. visual changes per 10 s ----------------------------------------------------------------------------------


def check_change_density(render_info: dict, min_changes: int = MIN_CHANGES_PER_WINDOW) -> list[Finding]:
    """Something on screen changes in every 10 s window (sliding, 5 s steps). None at all fails; fewer than the
    preset's floor warns. The picture's own record decides (cuts that reframe, graphics in and out)."""
    total = float(render_info.get("duration") or 0)
    if total <= WINDOW_S:
        return [Finding("change density", "pass", f"{total:.0f} s reel, shorter than one {WINDOW_S:g} s window")]
    changes = [c for c in visual_changes(render_info) if 0 < c < total]
    worst, at, empty = None, 0.0, None
    t = 0.0
    while t + WINDOW_S <= total + 1e-6:
        n = sum(1 for c in changes if t < c <= t + WINDOW_S)
        if worst is None or n < worst:
            worst, at = n, t
        if n == 0 and empty is None:
            empty = t
        t += WINDOW_S / 2
    if empty is not None:
        return [Finding("change density", "fail", f"nothing on screen changes from {empty:.1f} s to {empty + WINDOW_S:.1f} s: "
                        "a viewer sees the same picture for 10 s; add a cut, a graphic or a framing change", {"at": empty})]
    if worst < min_changes:
        return [Finding("change density", "warn", f"only {worst} visual change(s) in the 10 s from {at:.1f} s "
                        f"(preset floor {min_changes})", {"at": at, "changes": worst})]
    return [Finding("change density", "pass", f"at least {worst} visual changes in every 10 s window (floor {min_changes})",
                    {"min": worst})]


# --- 3. hook promise paid, pacing against energy ---------------------------------------------------------------------


def check_hook_payoff(story: dict | None) -> list[Finding]:
    """A hook that opens a loop must have a later idea that closes it (open_loop_id -> payoff_id)."""
    nodes = (story or {}).get("nodes") or []
    if not nodes:
        return []
    by_id = {n["id"]: n for n in nodes}
    index = {n["id"]: k for k, n in enumerate(nodes)}
    found: list[Finding] = []
    # A later idea that answers or delivers on a node pays its loop too (Story Graph links), so a graph that links
    # the answer back to the hook needs no duplicate payoff_id.
    answered = {x["to"]: m["id"] for m in nodes for x in links_of(m) if x["type"] in ("answers", "delivers")}
    for n in nodes:
        pay = n.get("payoff_id") or (answered.get(n["id"]) if n.get("open_loop_id") else None)
        if n.get("open_loop_id") or (n.get("role") == "hook" and pay):
            if not pay or pay not in by_id:
                found.append(Finding("hook payoff", "fail", f"idea {n['id']} opens a loop but its payoff "
                                     f"{pay or '(none)'} is not in the reel: the promise is never paid", {"node": n["id"]}))
            elif index[pay] <= index[n["id"]]:
                found.append(Finding("hook payoff", "fail", f"idea {n['id']}'s payoff {pay} comes before the promise", {"node": n["id"]}))
    hook = next((n for n in nodes if n.get("role") == "hook"), None)
    if not found:
        if hook is None:
            found.append(Finding("hook payoff", "warn", "the Story Graph has no hook idea"))
        elif not (hook.get("open_loop_id") or hook.get("payoff_id") or answered.get(hook["id"])) \
                and hook.get("hook_formula") == "curiosity_gap":
            found.append(Finding("hook payoff", "warn", f"hook {hook['id']} is a curiosity gap but names no payoff; "
                                 "set payoff_id to the idea that answers it"))
        else:
            found.append(Finding("hook payoff", "pass", "the hook's promise is paid"
                                 if hook.get("payoff_id") or answered.get(hook["id"]) else
                                 "the hook opens no loop that needs paying"))
    return found


def check_story_judgment(story: dict | None) -> list[Finding]:
    """A REVIEWED Story Graph should leave no editing call half-made: an idea marked trimmable (a restatement) that
    is still in the reel, or a restatement kept as core. Fields left `uncertain` after review are a deliberate record
    (the words do not say) and are only counted. A draft is not judged here (status lists the review)."""
    if not story or story.get("status") != "reviewed":
        return []
    nodes = story.get("nodes") or []
    unsure = sum(1 for n in nodes if n.get("uncertain"))
    tail = f"; {unsure} idea(s) keep a field marked uncertain" if unsure else ""
    notes = review_notes(story, uncertain=False)
    if notes:
        return [Finding("story judgment", "warn", f"{len(notes)} story call(s) left open: " + "; ".join(notes[:3]) +
                        ". Cut it in the plan (needs approval again) or mark it supporting" + tail,
                        {"notes": notes, "uncertain": unsure})]
    core = sum(1 for n in nodes if importance_of(n) == "core")
    return [Finding("story judgment", "pass", f"every editing call is made; {core} core idea(s) protected" + tail,
                    {"uncertain": unsure})]


def check_slips_shown(story: dict | None, plan: dict) -> list[Finding]:
    """A corrected slip ("99 dollars... sorry, 49") may stay in the cut as the speaker said it, but nothing may present
    its value as fact: no emphasised caption word and no graphic that enters on it. Catches a hand edit or a manual
    override that undid what `visuals` and `caption_impact` leave out on their own."""
    from reels.plan.story import in_slip, superseded

    slips = superseded(story)
    if not slips:
        return []
    inside = in_slip(story)
    emph = [w for w in (plan.get("captions") or {}).get("emphasis") or [] if inside(w)]
    shown = [i.get("id", "?") for i in plan.get("inserts") or []
             if i.get("from_word") and inside(str((i.get("data") or {}).get("at") or i["from_word"]))]
    if emph or shown:
        what = ([f"caption emphasis on {', '.join(emph[:3])}"] if emph else []) + \
               ([f"graphic {', '.join(shown[:3])}"] if shown else [])
        return [Finding("slip shown", "fail", "a corrected slip is presented as fact (" + "; ".join(what) +
                        "): drop the emphasis or the graphic, or cut the slip", {"emphasis": emph, "inserts": shown})]
    return [Finding("slip shown", "pass", f"{len(slips)} corrected slip(s): none emphasised or drawn")]


OPENING_WORDS = (10, 15)            # shorts-skills scoring target for the spoken opening line (a target, not a limit)
OPENING_MAX = 22                    # past this the hook is a paragraph: warn
WEAK_OPENERS = ("in this video", "in today's video", "today i", "today we", "hi guys", "hey guys", "hello guys",
                "hi everyone", "hello everyone", "welcome back", "welcome to", "so guys", "ee video lo", "ee video",
                "namaskaram")
_DATE = re.compile(r"^\s*(\d{1,2}[/.-]\d{1,2}([/.-]\d{2,4})?|(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d)",
                   re.I)


def check_opening_line(story: dict | None) -> list[Finding]:
    """The hook's spoken line: concrete, about 10-15 words, no weak opener (KB 9.2). Warnings only: the speaker's
    real line decides, and a short punchy line can be right."""
    nodes = (story or {}).get("nodes") or []
    hook = next((n for n in nodes if n.get("role") == "hook"), None)
    if hook is None:
        return []
    text = " ".join(str(hook.get("claim") or "").lower().split())
    a, b = _word_no(hook.get("from_word")), _word_no(hook.get("to_word"))
    n = b - a + 1 if a is not None and b is not None and b >= a else len(text.split())
    stripped = text.strip(" .,!?:;\"'")
    weak = next((w for w in WEAK_OPENERS if stripped.startswith(w)), None)
    if weak:
        return [Finding("opening line", "warn", f"hook {hook['id']} opens with {weak!r}: lead with the subject and the "
                        "change, result, count or problem instead", {"node": hook["id"], "words": n})]
    if _DATE.match(stripped) or re.fullmatch(r"[\d.,%]+", stripped or "x"):
        return [Finding("opening line", "warn", f"hook {hook['id']} opens on a bare date or number: give it a subject "
                        "and what it means", {"node": hook["id"], "words": n})]
    if n > OPENING_MAX:
        return [Finding("opening line", "warn", f"hook {hook['id']} runs {n} words before the first idea lands "
                        f"(aim for about {OPENING_WORDS[0]}-{OPENING_WORDS[1]}): start nearer the point",
                        {"node": hook["id"], "words": n})]
    return [Finding("opening line", "pass", f"hook {hook['id']}: {n} words, no weak opener", {"node": hook["id"], "words": n})]


def check_pacing_arc(story: dict | None, median_wps: float | None) -> list[Finding]:
    """Delivery speed (words per second of the idea) against the energy the Story Graph asked for."""
    nodes = (story or {}).get("nodes") or []
    if not nodes or not median_wps:
        return []
    bad = []
    for n in nodes:
        a, b = _word_no(n.get("from_word")), _word_no(n.get("to_word"))
        dur = n.get("end", 0) - n.get("start", 0)
        if a is None or b is None or dur <= 0 or b - a + 1 < 4:
            continue
        wps = (b - a + 1) / dur
        want = n.get("energy_target")
        if want in ("fast_hook", "peak") and wps < median_wps * (1 - WPS_TOLERANCE):
            bad.append(f"{n['id']} {want} at {wps:.1f} w/s (reel {median_wps:.1f})")
        elif want == "valley" and wps > median_wps * (1 + WPS_TOLERANCE):
            bad.append(f"{n['id']} valley at {wps:.1f} w/s (reel {median_wps:.1f})")
    if bad:
        return [Finding("pacing arc", "warn", "delivery does not match the energy asked for: " + "; ".join(bad[:4]) +
                        ". Tighten the pauses in a fast idea or let a valley breathe", {"ideas": bad})]
    return [Finding("pacing arc", "pass", "delivery speed follows the energy targets")]


# --- 4. motion: eye line, speaker position, rhythm --------------------------------------------------------------


def check_eye_jump(render_info: dict, px: int = EYE_JUMP_PX) -> list[Finding]:
    """Between two adjacent talking-head cuts the eyes should land at about the same height; a hop reads as a glitch."""
    segs = render_info.get("segments") or []
    bad = []
    t = 0.0
    for a, b in zip(segs, segs[1:]):
        t += a["end"] - a["start"]
        ea, eb = (a.get("crop") or {}).get("eye_y"), (b.get("crop") or {}).get("eye_y")
        if ea is None or eb is None or a.get("layout") or b.get("layout"):
            continue
        if a.get("source") and b.get("source") and a["source"] != b["source"]:
            continue        # a different recording is a new scene, not a jump cut (render/run.py matches one source only)
        if b.get("shot_change"):
            continue        # the footage itself cuts to a new shot here: the crop follows a different face, correctly
        d = abs(ea - eb) * OUT_H
        if d > px:
            bad.append((round(t, 2), round(d)))
    if bad:
        return [Finding("eye line", "warn", f"the eyes jump {bad[0][1]} px at {bad[0][0]} s"
                        + (f" and {len(bad) - 1} more cut(s)" if len(bad) > 1 else "") +
                        f" (limit {px} px): keep adjacent cuts on one eye-line, or hold the framing", {"cuts": bad[:8]})]
    return [Finding("eye line", "pass", f"eye height steady across talking-head cuts (limit {px} px)")]


def check_speaker_steady(render_info: dict, px: int = PATH_JUMP_PX) -> list[Finding]:
    """Inside one segment the window follows the speaker smoothly: no keyframe-to-keyframe lurch."""
    bad = []
    for s in render_info.get("segments") or []:
        path = (s.get("crop") or {}).get("path") or []
        for (t0, x0, y0), (t1, x1, y1) in zip(path, path[1:]):
            step = max(abs(x1 - x0), abs(y1 - y0))
            if step > px and (t1 - t0) < 0.5:
                bad.append((s["id"], round(t0, 2), round(step)))
    if bad:
        return [Finding("speaker position", "warn", f"the speaker's position jumps {bad[0][2]} px inside segment {bad[0][0]} "
                        f"at {bad[0][1]} s (limit {px} px): smooth the follow path or split the segment", {"jumps": bad[:8]})]
    return [Finding("speaker position", "pass", "the speaker never jumps within a segment")]


REFRAME_PX = 24                      # the crop window moves by more than this at a cut: a new framing


def _window(seg: dict) -> tuple[float, float, float, float] | None:
    """The crop window a segment shows (x, y, w, h). Measurements stored beside it (eye_y, the follow path) are not
    framing: two segments of one shot measure slightly different eye heights and must still count as one framing."""
    crop = seg.get("crop") or {}
    try:
        return tuple(float(crop[k]) for k in ("x", "y", "w", "h"))  # type: ignore[return-value]
    except (KeyError, TypeError, ValueError):
        return None


def _reframed(a: dict, b: dict, px: float = REFRAME_PX) -> bool:
    if abs(float(a.get("zoom") or 1.0) - float(b.get("zoom") or 1.0)) > 1e-3:
        return True
    wa, wb = _window(a), _window(b)
    if wa is None or wb is None:
        return wa != wb
    return max(abs(p - q) for p, q in zip(wa, wb)) > px


def check_cut_rhythm(render_info: dict) -> list[Finding]:
    """Framing that changes at most cuts reads as restless: a cut should change the picture on purpose, not by habit."""
    segs = render_info.get("segments") or []
    cuts = reframes = 0
    for a, b in zip(segs, segs[1:]):
        if b.get("shot_change"):
            continue        # a new source shot changes the camera anyway: re-centring on it is following, not habit
        cuts += 1
        if _reframed(a, b):
            reframes += 1
    if cuts < MIN_CUTS_FOR_RHYTHM:
        return [Finding("cut rhythm", "pass", f"{cuts} cut(s); rhythm not applicable")]
    share = reframes / cuts
    detail = {"cuts": cuts, "reframed": reframes}
    if share >= REFRAME_FAIL:
        return [Finding("cut rhythm", "fail", f"the framing changes at {reframes} of {cuts} cuts ({share:.0%}); keep most cuts "
                        "on one framing and change it only where the topic does", detail)]
    if share >= REFRAME_WARN:
        return [Finding("cut rhythm", "warn", f"the framing changes at {reframes} of {cuts} cuts ({share:.0%})", detail)]
    return [Finding("cut rhythm", "pass", f"the framing changes at {reframes} of {cuts} cuts ({share:.0%})", detail)]


# --- 5. captions that pick things out -------------------------------------------------------------------------------


def check_caption_impact(plan: dict, timed_words: int | None = None) -> list[Finding]:
    """Captions with nothing emphasised read as subtitles. Fails when captions are on and pick out no word at all."""
    caps = plan.get("captions") or {}
    if caps.get("enabled") is False or caps.get("display") == "off":
        return [Finding("caption impact", "pass", "captions are off")]
    emph = caps.get("emphasis") or []
    keywords = caps.get("highlight") in ("keywords", "all")
    if not emph and not keywords:
        return [Finding("caption impact", "fail", "the captions emphasise nothing: no word is picked out. Add the story's "
                        "emphasis words (captions.emphasis) or set captions.highlight to keywords")]
    if timed_words and emph and len(emph) / timed_words > 0.35:
        return [Finding("caption impact", "warn", f"{len(emph)} of {timed_words} words are emphasised; when most words are "
                        "special none is")]
    return [Finding("caption impact", "pass", f"{len(emph)} word(s) emphasised" + (", keywords highlighted" if keywords else ""))]


# --- 6. a persistent title spans its promise --------------------------------------------------------------------------


def check_persistent_title(visuals: dict | None, story: dict | None, inserts: list[dict]) -> list[Finding]:
    """A "3 settings" promise keeps its title on screen from the promise to the last item. `inserts`: [{id, start, end, template}]."""
    persistent = (visuals or {}).get("persistent") or []
    if not persistent:
        return []
    titles = [i for i in inserts if i.get("template") == "title-header" or str(i.get("id", "")).startswith("series-title")]
    if not titles:
        return [Finding("persistent title", "fail", "the Visual Plan promised a persistent series title but no title is in the reel")]
    nodes = (story or {}).get("nodes") or []
    items = [n for n in nodes if n.get("role") in ("step", "proof")]
    if not items:
        return [Finding("persistent title", "pass", f"{len(titles)} series title(s) in the reel")]
    first, last = min(titles, key=lambda i: i["start"]), max(titles, key=lambda i: i["end"])
    span_start, span_end = items[0]["start"], items[-1]["end"]
    on = sum(_overlap(span_start, span_end, i["start"], i["end"]) for i in titles)
    share = on / max(span_end - span_start, 1e-6)
    if share < 0.6:
        return [Finding("persistent title", "warn", f"the series title covers {share:.0%} of the items "
                        f"({span_start:.1f}-{span_end:.1f} s); it should stay up from the promise to the last item "
                        f"(now {first['start']:.1f}-{last['end']:.1f} s)", {"share": round(share, 2)})]
    return [Finding("persistent title", "pass", f"the series title covers {share:.0%} of the items")]


# --- 7. skin tone after the grade (needs frames) ----------------------------------------------------------------------


def hue_degrees(rgb) -> float:
    """Mean hue (0-360) of an Nx3 uint8 array, by averaging the vector so a red wrap-around cannot fool it."""
    import numpy as np

    a = np.asarray(rgb, dtype=np.float64).reshape(-1, 3) / 255.0
    r, g, b = a[:, 0], a[:, 1], a[:, 2]
    hue = np.degrees(np.arctan2(np.sqrt(3) * (g - b), 2 * r - g - b))
    rad = np.radians(hue)
    return float(np.degrees(np.arctan2(np.sin(rad).mean(), np.cos(rad).mean())) % 360)


def hue_shift(a: float, b: float) -> float:
    d = abs(a - b) % 360
    return min(d, 360 - d)


def check_skin_tone(pairs: list[tuple[float, float]], limit: float = SKIN_HUE_DEG) -> list[Finding]:
    """pairs: (source face hue, rendered face hue) at the same moments. The grade should warm or cool, not recolour a person."""
    if not pairs:
        return [Finding("skin tone", "pass", "no face samples to compare")]
    shifts = [hue_shift(a, b) for a, b in pairs]
    worst = max(shifts)
    if worst > limit:
        return [Finding("skin tone", "warn", f"the grade moves skin hue by {worst:.0f} degrees (limit {limit:g}); "
                        "soften the preset's grade_filter", {"worst_deg": round(worst, 1)})]
    return [Finding("skin tone", "pass", f"skin hue within {worst:.0f} degrees of the source (limit {limit:g})",
                    {"worst_deg": round(worst, 1)})]


def face_visible(t: float, box: tuple, render_info: dict) -> bool:
    """True when no graphic covers the face box at output time `t` (a card or stage clip hides the whole frame; an
    overlay hides only the rectangle it paints). The colour of a face that is not on screen says nothing about the grade."""
    for ins in render_info.get("inserts") or []:
        if not ins["start"] <= t <= ins["end"]:
            continue
        if ins.get("mode") in ("card", "stage"):
            return False
        px0, py0, px1, py1 = ins.get("painted") or ins.get("box") or (0, 0, 0, 0)
        if min(box[2], px1) > max(box[0], px0) and min(box[3], py1) > max(box[1], py0):
            return False
    return True


def measure_skin_pairs(render, render_info: dict, faces: dict, probes: dict, project_raw, samples: int = 3) -> list[tuple[float, float]]:
    """Compare the face's colour in the source frame and in the render at the same moment (inner half of the face box)."""
    import subprocess

    import numpy as np

    from reels.ff import tool
    from reels.qa.checks import _frames_rgb, faces_in_output

    boxes = sorted(b for b in faces_in_output(render_info, faces, probes) if face_visible(b[0], b[1], render_info))
    if not boxes:
        return []
    pick = [boxes[int(k * (len(boxes) - 1) / max(samples - 1, 1))] for k in range(min(samples, len(boxes)))]
    frames = _frames_rgb(render, [t for t, _ in pick])
    pairs = []
    for (t_out, box), frame in zip(pick, frames):
        if frame is None:
            continue
        x0, y0, x1, y1 = box
        w, h = x1 - x0, y1 - y0
        ox0, oy0, ox1, oy1 = (int(max(v, 0)) for v in (x0 + w * .25, y0 + h * .25, x0 + w * .75, y0 + h * .75))
        inner = frame[oy0:max(oy1, oy0 + 1), ox0:max(ox1, ox0 + 1)]
        located = _source_at(render_info, t_out)
        if located is None or inner.size == 0:
            continue
        seg, t_src = located
        src = probes[seg["source"]]
        face = _nearest_face(faces, seg["source"], t_src)
        if face is None:
            continue
        sw, sh = src["width"], src["height"]
        fx0 = int((face["cx"] - face["w"] / 4) * sw)
        fx1 = int((face["cx"] + face["w"] / 4) * sw)
        fy0 = int((face["cy"] - face["h"] / 4) * sh)
        fy1 = int((face["cy"] + face["h"] / 4) * sh)
        proc = subprocess.run([tool("ffmpeg"), "-v", "error", "-ss", f"{t_src:.3f}", "-i", str(project_raw / seg["source"]),
                               "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
        if len(proc.stdout) < sw * sh * 3:
            continue
        sframe = np.frombuffer(proc.stdout[:sw * sh * 3], dtype=np.uint8).reshape(sh, sw, 3)
        patch = sframe[fy0:max(fy1, fy0 + 1), fx0:max(fx1, fx0 + 1)]
        if patch.size:
            pairs.append((hue_degrees(patch), hue_degrees(inner)))
    return pairs


def _source_at(render_info: dict, t_out: float):
    t = 0.0
    for s in render_info.get("segments") or []:
        d = s["end"] - s["start"]
        if t <= t_out <= t + d:
            return s, s["start"] + (t_out - t)
        t += d
    return None


def _nearest_face(faces: dict, source: str, t: float) -> dict | None:
    samples = (faces.get(source) or {}).get("samples") or []
    if not samples:
        return None
    s = min(samples, key=lambda q: abs(q["t"] - t))
    f = (s.get("faces") or [s])[0]
    return f if "cx" in f else None
