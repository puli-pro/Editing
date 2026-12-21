"""Planner-chosen layouts and graphic slots (Phase 17): the pipeline decides when the speaker steps aside.

Until now only a tier-2 library clip got a layout (`lower_stage`); every other layout was written by hand. This module
finds the moments that need one, from what is on screen, and composes the graphics around the speaker ("slots"):

  crowded      a large overlay graphic (>= 35% of the frame, >= 2 s) over a full-bleed face fights the speaker for
               the frame. The speaker moves into a window (`lower_stage`) and the graphic is fitted into the free stage.
  stands out   on a `hook` or `turn` idea with a graphic, and a matte model available, the speaker stands in front of
               the stage (`cutout_foreground`), the editor's "person in front of the title" shot.
  slot         `compose_slots`: the graphic's x, y and size are computed to fill the layout's stage with padding, never
               by a fixed zone, so the picture and the graphic read as one composition.

Never touched: a layout the creator wrote (only `source: auto` ones are re-derived), a graphic that spans a cut (the
layout is per segment, the graphic would hop), a stage too small to hold the graphic at >= 50% of its size.
"""
from __future__ import annotations

from reels.plan.inserts import OUT_H, OUT_W
from reels.render import layout as L

CROWD_AREA = 0.35
CROWD_MIN_S = 2.0
PAD = 24
MIN_SLOT_SCALE = 0.5
MAX_SLOT_SCALE = 0.95
STANDS_OUT = ("hook", "turn")


def fit_to_stage(ins, stage: tuple[int, int, int, int]) -> tuple[float, float, float] | None:
    """(x, y, scale) that puts the insert's painted area in the middle of `stage` at the largest size that fits."""
    sx, sy, sw, sh = stage
    sw, sh = sw - 2 * PAD, sh - 2 * PAD
    if sw <= 0 or sh <= 0 or not ins.width:
        return None
    c = ins.content
    ratio = ins.height / ins.width
    cw, ch = (c[2] - c[0]), (c[3] - c[1])
    if cw <= 0 or ch <= 0:
        return None
    scale = min(sw / (cw * OUT_W), sh / (ch * ratio * OUT_W), MAX_SLOT_SCALE)
    if scale < MIN_SLOT_SCALE * 0.999:
        return None
    w = OUT_W * scale
    h = w * ratio
    scx, scy = sx + (sw + 2 * PAD) / 2, sy + (sh + 2 * PAD) / 2
    x = (scx - (c[0] + c[2]) / 2 * w + w / 2) / OUT_W
    y = (scy - (c[1] + c[3]) / 2 * h + h / 2) / OUT_H
    return round(x, 3), round(y, 3), round(scale, 2)


def _out_times(segments) -> list[tuple[float, float]]:
    t, out = 0.0, []
    for s in segments:
        out.append((t, t + (s.end - s.start)))
        t += s.end - s.start
    return out


def _role_at(story: dict | None, seg, order: dict) -> str | None:
    for n in (story or {}).get("nodes") or []:
        ids = getattr(seg, "word_ids", None) or []
        if ids and n["from_word"] in order and n["to_word"] in order and ids[0] in order \
                and order[n["from_word"]] <= order[ids[0]] <= order[n["to_word"]]:
            return n.get("role")
    return None


def _contiguous(a, b) -> bool:
    return a.source == b.source and abs(b.start - a.end) < 0.02


def plan(segments, inserts, story: dict | None, words: list, has_matte: bool = False) -> dict:
    """{"segments": [{id, layout, slots: [{insert, x, y, scale}], reason}], "held": [str]} (proposals, nothing written).
    A graphic over several segments that are one continuous take gives them all the same layout (no glide between them);
    over a real jump cut it is held, because the speaker window would hop."""
    order = {w.id: i for i, w in enumerate(words)}
    times = _out_times(segments)
    out, held, taken = [], [], set()
    for ins in sorted(inserts, key=lambda i: i.start):
        if getattr(ins, "mode", "overlay") != "overlay" or getattr(ins, "band", False):
            continue
        span = [k for k, (t0, t1) in enumerate(times) if min(ins.end, t1) - max(ins.start, t0) > 0.05]
        if not span or taken & set(span):
            continue
        if any(not _contiguous(segments[a], segments[b]) for a, b in zip(span, span[1:])):
            held.append(f"{ins.id}: the graphic spans a jump cut; a layout is per segment, so it stays an overlay")
            continue
        if any((getattr(segments[k], "layout", None) or {}).get("source", "creator") != "auto"
               and getattr(segments[k], "layout", None) for k in span):
            continue                                               # the creator's layout stays
        shown = min(ins.end, times[span[-1]][1]) - max(ins.start, times[span[0]][0])
        run = times[span[-1]][1] - times[span[0]][0]
        c = ins.content
        area = (c[2] - c[0]) * (c[3] - c[1]) * ins.scale ** 2 * (ins.height / ins.width if ins.width else 1)
        if shown < CROWD_MIN_S or area < CROWD_AREA * (OUT_H / OUT_W) * 0.5 or shown < 0.5 * run:
            continue
        role = _role_at(story, segments[span[0]], order)
        mode = "cutout_foreground" if has_matte and role in STANDS_OUT else "lower_stage"
        lay = {"mode": mode, "source": "auto"}
        if mode == "cutout_foreground" and role == "hook" and span[0] == 0:       # the silhouette opener
            lay["silhouette_s"] = round(min(1.2, 0.35 * run), 2)
        slot = fit_to_stage(ins, L.resolve(lay).stage)
        if slot is None and mode == "cutout_foreground":
            mode, lay = "lower_stage", {"mode": "lower_stage", "source": "auto"}
            slot = fit_to_stage(ins, L.resolve(lay).stage)
        if slot is None:
            held.append(f"{ins.id}: the stage a layout leaves is too small for it at half size or more; it stays an overlay")
            continue
        taken |= set(span)
        why = (f"the speaker stands in front of the stage ({role} idea)" if mode == "cutout_foreground"
               else "a large graphic fights the face for the frame: the speaker steps into a window")
        for n, k in enumerate(span):
            out.append({"id": segments[k].id, "layout": dict(lay),
                        "slots": [{"insert": ins.id, "x": slot[0], "y": slot[1], "scale": slot[2]}] if n == 0 else [],
                        "reason": f"{why}; {ins.id} fitted to the stage at scale {slot[2]}"})
    return {"segments": out, "held": held}


FRAMED_UPSCALE = 2.0      # a 9:16 fill of a square or landscape source that enlarges it more than this goes soft
FRAMED_ASPECT = 1.2       # height / width under this: not a portrait source (a 9:16 crop would cut the scene)
FRAMED_TOP = 270          # px: the platform safe zone's top (platforms/reels.yaml), highest edge a framed card starts
FRAMED_GROUND = 1134      # px: top of the lower lockup/caption ground (1:1 864px hangs at 270; 4:3/16:9 hug above lockups)
FRAMED_SIGNALS = {"edited_source", "dialogue", "finished_footage"}   # a film scene: its composition is the picture, cropping loses it


def shape(segments, probes: dict, signals) -> list[dict]:
    """`framed` proposals (the whole source as a card, render/layout.py) for segments whose source shape a 9:16 crop
    would ruin: a square or landscape source that the fill would upscale past FRAMED_UPSCALE, or an edited film scene
    (FRAMED_SIGNALS). Squares stay at FRAMED_SCALE (0.8) from FRAMED_TOP; wider clips (4:3, 16:9) widen to
    FRAMED_WIDE_SCALE (0.94) and anchor above FRAMED_GROUND so there is no dead void above captions."""
    from reels.render.layout import FRAMED_SCALE, FRAMED_WIDE_SCALE

    out, sig = [], set(signals or ())
    for s in segments:
        pr = probes.get(getattr(s, "source", None)) or {}
        w, h = float(pr.get("width") or 0), float(pr.get("height") or 0)
        if not w or not h or h / w >= FRAMED_ASPECT:
            continue
        up = 1920 / h
        film = sig & FRAMED_SIGNALS
        if up <= FRAMED_UPSCALE and not film:
            continue
        keep = min(1.0, (h * 9 / 16) / w)
        why = (f"a {int(w)}x{int(h)} source: a 9:16 crop keeps {keep:.0%} of the picture"
               + (f" and enlarges it {up:.1f}x" if up > FRAMED_UPSCALE else "")
               + (f" ({', '.join(sorted(film))})" if film else "") + "; the whole scene plays as a card")
        card_scale = FRAMED_SCALE if (h / w) >= 0.9 else FRAMED_WIDE_SCALE
        wh = min(1080.0 * card_scale * h / w, 1920 * 0.8)
        top = max(float(FRAMED_TOP), FRAMED_GROUND - wh)
        cy = round((top + wh / 2) / 1920, 4)
        out.append({"id": s.id, "layout": {"mode": "framed", "source": "auto", "speaker": {"y": cy}}, "slots": [],
                    "reason": why + "; card sized and anchored above the lockup/caption ground"})
    return out


def stage_segments(plan_dict: dict) -> set[str]:
    """Ids of the segments that hold a stage clip (an insert with `mode: stage`, placed by `reels visuals`). Their
    `lower_stage` layout belongs to the clip: the layouts round must neither drop it nor replace it (the n09 bug,
    2026-12-20: the round deleted every auto layout it had not proposed itself, so the clip played with no window)."""
    out = set()
    for ins in plan_dict.get("inserts") or []:
        if ins.get("mode") != "stage" or not ins.get("from_word") or not ins.get("to_word"):
            continue
        for s in plan_dict.get("segments") or []:
            if s.get("from_word", "") <= ins["from_word"] and ins["to_word"] <= s.get("to_word", ""):
                out.add(s["id"])
    return out


def apply(plan_dict: dict, prop: dict) -> tuple[dict, dict]:
    """Write the layouts and slots into the edit plan. A creator's layout is never replaced."""
    new = dict(plan_dict)
    new["segments"] = [dict(s) for s in plan_dict.get("segments") or []]
    new["inserts"] = [dict(i) for i in plan_dict.get("inserts") or []]
    rep = {"set": [], "slots": [], "kept_creator": []}
    by_seg = {s["id"]: s for s in new["segments"]}
    by_ins = {i["id"]: i for i in new["inserts"]}
    proposed = {p["id"] for p in prop["segments"]}
    staged = stage_segments(new)
    for s in new["segments"]:                        # an auto layout nobody asks for any more goes
        if (s.get("layout") and s["layout"].get("source") == "auto" and s["id"] not in proposed
                and s["id"] not in staged):         # ...but a stage clip's window is the Visual Plan's (visuals_apply)
            del s["layout"]
    for p in prop["segments"]:
        seg = by_seg.get(p["id"])
        if seg is None or p["id"] in staged:
            continue
        if seg.get("layout") and seg["layout"].get("source") != "auto":
            rep["kept_creator"].append(p["id"])
            continue
        seg["layout"] = p["layout"]
        rep["set"].append(p["id"])
        for s in p["slots"]:
            ins = by_ins.get(s["insert"])
            if ins is not None:
                ins.update(x=s["x"], y=s["y"], scale=s["scale"])
                ins.pop("place", None)
                rep["slots"].append(s["insert"])
    return new, rep
