"""Transition and zoom pacing (Phase 17): how the framing moves from cut to cut, decided from the clip itself.

Gate review (real-nasa, creator, 2026-12-12): "a few transitions were too fast for this video". Before this module every
glide between framings lasted 0.33 s whatever the clip, and the framing changed at nearly every cut. A human editor
paces by the speaker: a calm explainer glides slowly and moves the frame rarely; an excited rapid-fire clip cuts quickly.

  energy         0 calm .. 1 energetic, from speaking pace and stressed words (measured, never typed)
  glide          the zoom move between framings on continuous speech: 800 ms (calm) .. 320 ms (energetic)
  hold 1.00      the baseline; the framing changes only where the idea does (a topic shift) or on a real jump cut
  punch          1.15 (calm) .. 1.22 (energetic), then back to 1.00 at the next shift
  dwell          after a change, no other change for 6 s (calm) .. 3.5 s (energetic)
  flash          a theme-colour flash only on a chapter turn (story role `turn`), never as a habit

`plan()` proposes `zoom`, `transition` and `ramp_ms` for every segment, with a reason. `apply()` writes them into the
edit plan (segments marked `pacing: manual` are never touched). `check()` is the cut-rhythm check.
"""
from __future__ import annotations

from reels.plan.story import CONTINUES, VIEWER_EFFECTS, links_of, viewer_effect_of

FPS = 30
GLIDE_MS = (800, 320)            # calm .. energetic
DWELL_S = (6.0, 3.5)
PUNCH = (1.15, 1.22)
CLEAN_PUNCH = PUNCH[0]           # below this a punch-in reads as wobble (plan/schema.py MICRO_ZOOM), not as a decision
DEFAULT_GLIDE_MS = 333           # what a plan without `ramp_ms` gets (RAMP_FRAMES = 10)
CALM_BELOW = 0.4
SLOW_GLIDE_MS = 450              # a calm clip should glide at least this slowly
CLARITY_GLIDE_MS = -(-SLOW_GLIDE_MS // round(1000 / FPS)) * round(1000 / FPS)   # the same, in whole frames


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * max(0.0, min(1.0, t))


def energy(words: list, prosody_by_id: dict | None = None) -> float:
    """0 calm .. 1 energetic for a run of words: speaking pace and stressed words per 10 s."""
    words = [w for w in words if getattr(w, "end", 0) > getattr(w, "start", 0)]
    if len(words) < 3:
        return 0.5
    span = max(words[-1].end - words[0].start, 0.5)
    pace = len(words) / span
    stressed = sum(1 for w in words if (prosody_by_id or {}).get(w.id, {}).get("stress"))
    per10 = stressed * 10.0 / span
    pace_n = (pace - 2.0) / (4.0 - 2.0)
    stress_n = (per10 - 2.0) / (8.0 - 2.0) if prosody_by_id else pace_n
    return max(0.0, min(1.0, 0.5 * pace_n + 0.5 * stress_n))


def _glide_ms(e: float) -> int:
    ms = _lerp(GLIDE_MS[0], GLIDE_MS[1], e)
    return int(round(ms / (1000 / FPS))) * round(1000 / FPS)        # whole frames


def _node_of(story: dict, word_id: str, order: dict) -> dict | None:
    for n in story.get("nodes") or []:
        if n["from_word"] in order and n["to_word"] in order and order[n["from_word"]] <= order[word_id] <= order[n["to_word"]]:
            return n
    return None


def _contiguous(a, b) -> bool:
    return a.source == b.source and abs(b.start - a.end) < 0.02


def _longest_still(held_since: float, t: float, dur: float, edges: list[float]) -> float:
    """Longest stretch with no picture change between the last framing change and the end of this segment, where a
    graphic edge counts as a change."""
    marks = [held_since] + [e for e in edges if held_since < e < t + dur] + [t + dur]
    return max(b - a for a, b in zip(marks, marks[1:]))


def plan(segments: list, words: list, story: dict | None, prosody: dict | None = None, max_hold: float = 8.0,
         graphic_edges: list[float] | None = None, punches: bool = True,
         punch_max: float | None = None, dwell_scale: float = 1.0,
         source_edges: list[float] | None = None, shot_cuts: list[bool] | None = None) -> dict:
    """{"segments": [{id, zoom, transition, ramp_ms, kind, reason}], "energy": e, ...}

    `graphic_edges`: output times where a graphic comes or goes. The picture changes there, so the hold limit counts
    from the latest of a framing change and a graphic edge: a reel full of graphics is not static between them.
    `punches`: whether this reel's recipe took punch-ins on new ideas and jump cuts (the Compatibility Engine's call,
    `motion-punch-in-idea-change`). Without them a new idea holds the framing; the hold limit still moves it.
    `punch_max`: the strongest punch this reel may use (the effective preset's `punch_in.zoom`, which `reels style`
    caps by the source resolution and the pacing mode); the energy still chooses within it. When that cap is below a
    clean punch (CLEAN_PUNCH: a low-resolution source), the framing holds: a 1.10 punch reads as wobble, not a move.
    `source_edges`: output times where the footage itself cuts to a new shot (analysis/shots.json): the picture
    changes there, so they count for the hold limit like graphic edges.
    `shot_cuts`: per plan cut (segment k-1 to k), whether the source shot changes across it. Such a cut already
    changes the picture (a new camera angle, often a new speaker): it is not a jump cut and needs no punch-in."""
    by_id = {w.id: w for w in words}
    order = {w.id: i for i, w in enumerate(words)}
    pro = {w["id"]: w for w in (prosody or {}).get("words", [])} if prosody else None
    all_words = [by_id[i] for s in segments for i in s.word_ids if i in by_id]
    e_all = energy(all_words, pro)
    hi = min(PUNCH[1], punch_max) if punch_max else PUNCH[1]
    lo = min(PUNCH[0], hi)
    if punch_max and punch_max > PUNCH[1]:                 # a mode that wants bigger punches (fast lists, montage)
        hi = punch_max
    punch = round(_lerp(lo, hi, e_all), 2)
    clean = punch >= CLEAN_PUNCH - 1e-6
    # `dwell_scale` > 1 when the last draft's framing moved at too many cuts (QA cut rhythm, plan/qa_feedback.py).
    dwell = _lerp(DWELL_S[0], DWELL_S[1], e_all) * max(1.0, dwell_scale)
    edges = sorted([*(graphic_edges or []), *(source_edges or [])])
    out, zoom, last_change_t, held_since, t = [], 1.0, -99.0, 0.0, 0.0
    last_flash_t = -99.0
    prev_node = None
    for k, s in enumerate(segments):
        node = _node_of(story or {}, s.word_ids[0], order) if (story and s.word_ids) else None
        e_loc = energy([by_id[i] for i in s.word_ids if i in by_id], pro)
        e = 0.5 * e_all + 0.5 * e_loc
        glide = _glide_ms(e)
        kind, why = "flow", "the same idea carries on: the framing holds"
        new_zoom = zoom
        section = shift = False
        new_shot = False
        if k == 0:
            kind, why, new_zoom = "open", "the hook opens on the baseline framing", 1.0
        else:
            prev = segments[k - 1]
            new_idea = bool(node and prev_node and node["id"] != prev_node["id"])
            # A new section (multi-topic videos) is a topic shift even when the role repeats; a restatement of the idea
            # just before is not a new idea, whatever its role.
            # Both ideas must name their section: one unnamed side says nothing about a change of topic.
            section = new_idea and bool(node.get("section")) and bool(prev_node.get("section")) \
                and node["section"] != prev_node["section"]
            # Said again, narrowed, limited or fixed: the same thought carries on, whatever the role.
            continues = new_idea and any(x["type"] in CONTINUES for x in links_of(node))
            shift = section or (new_idea and not continues and node.get("role") != prev_node.get("role")
                                and not (node.get("role") == "step" and prev_node.get("role") == "step"))
            new_shot = bool(shot_cuts and k - 1 < len(shot_cuts) and shot_cuts[k - 1])
            jump = not _contiguous(prev, s) and not new_shot
            if new_shot and (shift or not _contiguous(prev, s)):
                kind, why = "shot", "the footage cuts to a new shot here: the picture already changes, the framing holds"
                if zoom > 1.001:
                    new_zoom, why = 1.0, "the footage cuts to a new shot here: it opens on the full 1.00 frame"
            elif shift or jump:
                kind = "topic" if shift else "jump"
                want = punch if zoom <= 1.001 else 1.0
                if not punches:
                    why = (f"{'a new idea' if shift else 'a jump cut'}, but this reel's recipe takes no punch-ins "
                           "(Compatibility Engine): the framing holds")
                elif want > 1 and not clean:
                    why = (f"{'a new idea' if shift else 'a jump cut'}, but this source allows only a {punch:g} punch "
                           f"(under a clean {CLEAN_PUNCH:g}; it would read as wobble): the framing holds")
                elif t - last_change_t >= dwell:
                    new_zoom = want
                    # Only a shift names its ideas: a jump cut without a story (no story.json yet) has none.
                    what = "" if not shift else (f"a new section ({node['section']})" if section else
                                                 f"a new idea ({prev_node['role']} to {node['role']})")
                    why = (f"{what if shift else 'a jump cut'}: "
                           f"{'punch-in ' + str(punch) if want > 1 else 'back to 1.00'}")
                else:
                    why = f"{'a new idea' if shift else 'a jump cut'}, but the last framing change was {t - last_change_t:.1f} s ago (dwell {dwell:.1f} s): it holds"
        # What the idea should do to the viewer, where the story says so explicitly (an unset effect changes nothing;
        # surprise is handled with the transition below). Each rule can only hold or settle the framing, never add a
        # punch-in, so no effect makes the reel busier.
        effect = node.get("viewer_effect") if node and node.get("viewer_effect") in VIEWER_EFFECTS else None
        entering = bool(node) and k > 0 and node["id"] != (prev_node or {}).get("id")
        if entering and effect == "curiosity" and new_zoom > zoom + 0.001:
            new_zoom, why = zoom, why.split(":")[0] + ": curiosity, the framing holds so the question hangs (the answer gets the move)"
        elif entering and effect == "reassurance":
            if new_zoom > 1.001 and zoom <= 1.001:
                new_zoom, why = 1.0, why.split(":")[0] + ": reassurance, it lands on the steady open frame (no punch-in)"
            elif zoom > 1.001 and abs(new_zoom - zoom) <= 0.001 and t - last_change_t >= dwell:
                new_zoom, kind, why = 1.0, "settle", "reassurance: the proof lands back on the open frame"
        if new_shot:
            held_since = max(held_since, t)          # the footage changed shot at this cut: the picture is new
        # The preset's hold limit wins over the dwell: one framing for too long reads as static, so the cut that would
        # break it moves the frame even inside an idea.
        if k > 0 and abs(new_zoom - zoom) <= 0.001 and _longest_still(held_since, t, s.duration, edges) > max_hold - 0.2 \
                and (clean or zoom > 1.001):
            new_zoom = punch if zoom <= 1.001 else 1.0
            kind, why = "rest", f"nothing on screen has changed for {_longest_still(held_since, t, s.duration, edges):.1f} s (preset limit {max_hold:g} s): this cut moves the framing to {new_zoom:g}"
        changed = abs(new_zoom - zoom) > 0.001
        if changed:
            last_change_t = held_since = t
        zoom = new_zoom
        if getattr(s, "tight", False):
            transition = "cut"
        elif node and viewer_effect_of(node) == "surprise" and k > 0 and node["id"] != (prev_node or {}).get("id") \
                and t - last_flash_t >= dwell:
            # A surprise lands with a flash, but not twice within one dwell: back-to-back flashes read as a tic.
            transition, last_flash_t = "flash", t
        elif entering and effect == "urgency":
            transition = "cut"                       # the ask arrives crisply, no glide into it
            why += "; urgency: a straight cut into the ask"
        else:
            transition = "ease"
        if effect == "clarity" and glide < CLARITY_GLIDE_MS:
            glide = CLARITY_GLIDE_MS                 # explaining: any framing move is calm
            why += f"; clarity: framing moves glide at least {CLARITY_GLIDE_MS} ms"
        elif effect == "urgency":
            glide = min(glide, GLIDE_MS[1])          # the ask: quick moves
        out.append({"id": s.id, "zoom": round(zoom, 2), "transition": transition, "ramp_ms": glide, "kind": kind, "reason": why,
                    "changed": changed, "energy": round(e, 2),
                    # What the cut means, for the typed-transition planner (plan/transitions.py).
                    "role": node.get("role") if entering else None,
                    "effect": viewer_effect_of(node) if entering else None,
                    "shift": "section" if section else ("idea" if shift else None),
                    "at": round(t, 3)})
        prev_node = node or prev_node
        t += s.duration
    changes = sum(1 for o in out[1:] if o["changed"])
    return {"energy": round(e_all, 2), "glide_ms": _glide_ms(e_all), "dwell_s": round(dwell, 1), "punch": punch,
            "punch_clean": clean,
            "segments": out, "changes": changes, "cuts": max(len(out) - 1, 0)}


PUNCH_TECHNIQUE = "motion-punch-in-idea-change"


def judged(prop: dict, engine) -> dict:
    """The engine's say on transitions: a flash only when this reel's recipe took it. Punch-ins are the engine's call
    too, but inside plan(punches=...), so the hold-limit moves and every reason stay true."""
    segs = []
    for p in prop["segments"]:
        tr = engine.transition(p["transition"])
        segs.append({**p, "transition": tr} if tr == p["transition"] else
                    {**p, "transition": tr, "reason": p["reason"] + f"; {p['transition']} is not in this reel's recipe, so {tr}"})
    return {**prop, "segments": segs}


def apply(plan_doc: dict, proposal: dict) -> tuple[dict, dict]:
    """Write the proposal into the edit plan's segments. `pacing: manual` segments keep every field they have."""
    by = {p["id"]: p for p in proposal["segments"]}
    done, kept = [], []
    segs = []
    for s in plan_doc.get("segments") or []:
        s = dict(s)
        p = by.get(s.get("id"))
        if p is None:
            segs.append(s)
            continue
        if s.get("pacing") == "manual":
            kept.append(s["id"])
            segs.append(s)
            continue
        s["zoom"] = p["zoom"]
        s["ramp_ms"] = p["ramp_ms"]
        if not s.get("_tight"):
            s["transition"] = p["transition"]
        s["pacing"] = "auto"
        done.append(s["id"])
        segs.append(s)
    return {**plan_doc, "segments": segs}, {"set": done, "kept_manual": kept}


def check(segments: list, ramp_default_ms: int = DEFAULT_GLIDE_MS, energy_all: float | None = None) -> list[str]:
    """Cut-rhythm problems in a resolved plan: framing changing at most cuts, changes closer than the dwell, and glides
    too fast for a calm clip (the gate complaint)."""
    out = []
    changes = [(k, s) for k, (a, s) in enumerate(zip(segments, segments[1:]), 1) if abs((a.zoom or 1.0) - (s.zoom or 1.0)) > 0.001]
    if len(segments) >= 4 and len(changes) > 0.5 * (len(segments) - 1):
        out.append(f"rhythm: the framing changes at {len(changes)} of {len(segments) - 1} cuts; hold 1.00 and move the frame only where the idea changes")
    if energy_all is not None:
        dwell = _lerp(DWELL_S[0], DWELL_S[1], energy_all)
        t, starts = 0.0, []
        for s in segments:
            starts.append(t)
            t += s.duration
        times = [starts[k] for k, _ in changes]
        close = [b for a, b in zip(times, times[1:]) if b - a < dwell * 0.6]
        if close:
            out.append(f"rhythm: {len(close)} framing change(s) come less than {dwell * 0.6:.1f} s after the previous one")
        slow = SLOW_GLIDE_MS
        if energy_all < CALM_BELOW:
            fast = [s.id for _, s in changes if (getattr(s, "ramp_ms", 0) or ramp_default_ms) < slow and getattr(s, "transition", "ease") == "ease"]
            if fast:
                out.append(f"rhythm: this clip is calm, but {len(fast)} framing glide(s) ({', '.join(fast[:4])}) take under {slow} ms; "
                           f"set `ramp_ms` {GLIDE_MS[0]}-{slow} (reels pacing --apply does it)")
    return out
