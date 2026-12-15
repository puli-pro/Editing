"""Speaker compositions: where the speaker goes for each graphic, chosen from the library (`reels layouts`).

The moves are data (library/compositions.yaml). Which of them a video may use is the Creative Compatibility Engine's
call: only compositions whose technique is in this video's recipe are offered. For each graphic, every offered move is
built from the speaker's eye position in that take (the eye-line grid), checked (graphic large enough, face clear), and
scored: the technique's score, the size the graphic gets, minus repeating the last move. The best one wins.

A composition aims the FACE: eyes on `eye_line`, face centre on `face_x`; the window follows from where the eyes are in
the picture, so a take framed differently gets different numbers and the same look.
"""
from __future__ import annotations

from pathlib import Path

from reels.paths import find_repo_root
from reels.project import load_yaml
from reels.plan.inserts import OUT_H, OUT_W
from reels.plan.layouts import _contiguous, _out_times, fit_to_stage
from reels.render import layout as L

MIN_SHOW_S = 1.6            # shorter than this, a move and its return read as a twitch
MIN_SHARE = 0.5             # a layout holds a whole segment: the graphic must be on screen for most of it
FIT_WEIGHT = 4.0           # a graphic the viewer can read outweighs how often a move was seen
READABLE_SCALE = 0.62      # above this a graphic reads well anywhere: more size stops buying score, so the largest stage
                           # (window-below) no longer wins every moment (two-tutorials: 5 of 5 layouts were window-below)
MIN_DESIGN_SIZE = 0.72     # a graphic shown at less than this share of the size it was designed at (its canvas in
                           # px) reads as a thumbnail on a phone (draft 7: a 1000 px flow at 0.54 of the frame put its
                           # labels at 23 px); such a composition is refused, and the graphic keeps its own size
REPEAT_PENALTY = 0.75      # per earlier use of the same move in this reel, so moves rotate
STANDS_OUT = ("hook", "turn", "payoff", "claim")
CUTOUT_BONUS = 0.6         # on an idea that stands out, the speaker in front of the stage (one person, no window)


def load(repo: Path | None = None) -> list[dict]:
    return load_yaml((repo or find_repo_root()) / "library" / "compositions.yaml") or []


def sized(inserts, plan_inserts: list[dict], repo: Path | None = None) -> list:
    """Graphics not rendered yet have no measured size, and layouts are planned before the render: take the template's
    own canvas (template.json `size`), treated as fully painted, so a slot is never larger than the real picture."""
    from dataclasses import replace

    root = (repo or find_repo_root()) / "hyperframes" / "templates"
    template = {p.get("id"): p.get("template") for p in plan_inserts}
    out = []
    for i in inserts:
        meta = root / str(template.get(i.id)) / "template.json"
        if not i.width and meta.exists():
            w, h = load_yaml(meta)["size"]           # JSON is YAML
            i = replace(i, width=w, height=h)
        out.append(i)
    return out


def eyes_for(segments, probes: dict, faces: dict) -> dict:
    """Per segment id: {"eye": y, "face": (cx, cy, w, h)} as shares of the framed 9:16 picture, measured with the
    eye-line grid on. A segment with no eye landmarks is left out: no guess, so no composition there."""
    from dataclasses import replace

    from reels.ingest.faces import eye_for
    from reels.render.run import framing_for

    grid = [replace(s, grid="eyes", layout=None) for s in segments]
    crops, _ = framing_for(grid, probes, faces)
    out = {}
    for s, c in zip(segments, crops):
        p, info = probes[s.source], faces.get(s.source) or {}
        eye = eye_for(info, s.start, s.end, s.center)
        near = [f for q in info.get("samples", []) if s.start <= q["t"] <= s.end for f in q.get("faces", [])]
        if not eye or not near:
            continue
        if s.center is None:
            near = [f for f in near if abs(f["cx"] - eye["x"]) < 0.2] or near
        mid = lambda k: sorted(f[k] for f in near)[len(near) // 2]
        sw, sh = p["width"], p["height"]
        out[s.id] = {"eye": (eye["y"] * sh - c.y) / c.h,
                     "face": ((mid("cx") * sw - c.x) / c.w, (mid("cy") * sh - c.y) / c.h,
                              mid("w") * sw / c.w, mid("h") * sh / c.h)}
    return out


def place(comp: dict, eye: dict) -> dict:
    """The layout spec that puts this take's eyes and face where the composition aims them."""
    lo, hi = comp["scale"]
    ey, (fx, *_rest) = eye["eye"], eye["face"]
    cut = comp["mode"] == "cutout_foreground"
    # A cut-out stands on the bottom edge, so its size alone decides the eye height: eye = 1 - scale * (1 - ey).
    scale = (1 - comp["eye_line"]) / max(1 - ey, 0.2) if cut else (lo + hi) / 2
    scale = round(min(max(scale, lo), hi), 2)
    x = comp["face_x"] - (fx - 0.5) * scale
    y = 1 - scale / 2 if cut else comp["eye_line"] - (ey - 0.5) * scale
    lay = {"mode": comp["mode"], "source": "auto", "composition": comp["id"],
           "speaker": {"scale": scale, "x": round(x, 3), "y": round(y, 3)}}
    if comp.get("background"):
        lay["background"] = comp["background"]
    return lay


def stage_of(comp: dict, lay: dict) -> tuple[int, int, int, int]:
    if comp.get("stage"):
        x, y, w, h = comp["stage"]
        return (round(x * OUT_W), round(y * OUT_H), round(w * OUT_W), round(h * OUT_H))
    return L.resolve(lay).stage


def _face_box(eye: dict, lay: dict):
    cx, cy, w, h = eye["face"]
    return L.to_output(L.resolve(lay), ((cx - w / 2) * OUT_W, (cy - h / 2) * OUT_H,
                                        (cx + w / 2) * OUT_W, (cy + h / 2) * OUT_H))


def _covers(ins, slot: tuple, box) -> bool:
    x, y, scale = slot
    w = OUT_W * scale
    h = w * ins.height / ins.width
    left, top, c = x * OUT_W - w / 2, y * OUT_H - h / 2, ins.content
    return not (left + c[2] * w <= box[0] or left + c[0] * w >= box[2]
                or top + c[3] * h <= box[1] or top + c[1] * h >= box[3])


def score_move(tech_score: float, slot_scale: float, uses: int, last: bool, cutout: bool, role: str | None) -> float:
    """How good one composition is for one graphic: the technique's score, readability (saturating at READABLE_SCALE),
    minus how often the move was already used (more for back to back), plus a cut-out bonus on an idea that stands out."""
    s = tech_score + FIT_WEIGHT * min(slot_scale, READABLE_SCALE) - REPEAT_PENALTY * uses - (REPEAT_PENALTY if last else 0.0)
    if cutout and role in STANDS_OUT:
        s += CUTOUT_BONUS
    return s


def plan(segments, inserts, comps: list[dict], recipe: dict, eyes: dict, has_matte: bool = False,
         roles: dict | None = None) -> dict:
    """The same shape as `layouts.plan` (so `layouts.apply` writes it), plus `offered` and `left_out`."""
    score = {c["id"]: c["score"] for c in recipe.get("chosen") or []}
    offered = [c for c in comps if c["technique"] in score and (has_matte or c["mode"] != "cutout_foreground")]
    left_out = [f"{c['id']}: " + ("no matte model (`reels setup --cutout`)" if c["technique"] in score else
                f"the engine did not choose {c['technique']} for this video")
                for c in comps if c not in offered]
    times = _out_times(segments)
    out, held, taken, last = [], [], set(), None
    uses: dict[str, int] = {}
    roles = roles or {}
    for ins in sorted(inserts, key=lambda i: i.start):
        if getattr(ins, "mode", "overlay") != "overlay" or getattr(ins, "band", False) or ins.id.endswith("-word"):
            continue                       # a word moment is type over the head: the picture stays still under it
        span = [k for k, (t0, t1) in enumerate(times) if min(ins.end, t1) - max(ins.start, t0) > 0.05]
        if not span or taken & set(span) or not offered:
            continue
        if any(segments[a].source != segments[b].source for a, b in zip(span, span[1:])):
            held.append(f"{ins.id}: it spans two takes")
            continue
        if any((getattr(segments[k], "layout", None) or {}).get("source", "creator") != "auto"
               and getattr(segments[k], "layout", None) for k in span):
            continue
        run = times[span[-1]][1] - times[span[0]][0]
        shown = min(ins.end, times[span[-1]][1]) - max(ins.start, times[span[0]][0])
        if shown < MIN_SHOW_S or shown < MIN_SHARE * run:
            held.append(f"{ins.id}: on screen {shown:.1f}s of a {run:.1f}s cut; a move would outlast its reason")
            continue
        if any(segments[k].id not in eyes for k in span):
            held.append(f"{ins.id}: no eye data for this cut (run `reels eyes`)")
            continue
        eye, best, why_not = eyes[segments[span[0]].id], None, []
        for comp in offered:
            lay = place(comp, eye)
            slot = fit_to_stage(ins, stage_of(comp, lay))
            shown_at = slot[2] * OUT_W / max(getattr(ins, "width", 0) or OUT_W, 1) if slot else 0.0
            if slot is None or shown_at < MIN_DESIGN_SIZE:
                why_not.append(f"{comp['id']} stage too small" + (f" (the graphic would show at {shown_at:.0%} of its design size)" if slot else ""))
                continue
            boxes = [_face_box(eyes[segments[k].id], lay) for k in span]
            if any(b and _covers(ins, slot, b) for b in boxes):
                why_not.append(f"{comp['id']} would cover the face")
                continue
            s = score_move(score[comp["technique"]], slot[2], uses.get(comp["id"], 0), comp["id"] == last,
                           comp["mode"] == "cutout_foreground", roles.get(segments[span[0]].id))
            if best is None or s > best[0]:
                best = (s, comp, lay, slot)
        if best is None:
            held.append(f"{ins.id}: no composition works ({'; '.join(why_not)}); it stays an overlay")
            continue
        s, comp, lay, slot = best
        last = comp["id"]
        uses[comp["id"]] = uses.get(comp["id"], 0) + 1
        taken |= set(span)
        for n, k in enumerate(span):
            out.append({"id": segments[k].id, "layout": dict(lay),
                        "slots": [{"insert": ins.id, "x": slot[0], "y": slot[1], "scale": slot[2]}] if n == 0 else [],
                        "reason": f"{comp['name']} (score {s:.2f}); {ins.id} at scale {slot[2]}, eyes on {comp['eye_line']:.0%}"})
    return {"segments": out, "held": held, "offered": [c["id"] for c in offered], "left_out": left_out}
