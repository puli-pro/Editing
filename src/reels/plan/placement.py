"""Compositor-chosen overlay placement (Phase 17): graphics go where the picture has room, not where a template says.

A pop-up used to sit at a fixed zone and the render refused it when it landed on a face (then `--autoplace` moved it).
Now an insert flagged `place: auto` is placed by the compositor at render time, from the faces as they land in the
output frame, with three rules a human editor follows:

  clear      never on a face or the hair (the hard rule, margin included)
  off body   not over the torso and hands below the chin if there is any other room (gestures are part of the speaker)
  lead room  on the side with more free space beside the head: the speaker looks into that space, so the graphic
             sits where they are looking, not behind them

Tries the requested size first, then smaller (down to 60% of it). Nothing is written to the plan; the render report
records where each insert landed.
"""
from __future__ import annotations

from dataclasses import replace

from reels.plan.inserts import Insert, _bottom, _hits, face_zone, painted_rect

BODY_W = 1.8          # the torso and gesturing hands reach this many face widths either side of the face
MIN_SHRINK = 0.6


def body_zone(f: tuple) -> tuple:
    """Torso and hands: from the chin down to the bottom of the frame, BODY_W face widths either side."""
    w = f[2] - f[0]
    cx = (f[0] + f[2]) / 2
    return (cx - BODY_W * w, f[3], cx + BODY_W * w, 1920)


def lead_side(faces: list[tuple], width: int = 1080) -> int:
    """-1 left, +1 right: the side with more free space beside the head."""
    if not faces:
        return 0
    cx = sum((f[0] + f[2]) / 2 for f in faces) / len(faces)
    return 1 if cx < width / 2 else -1


def _overlap(a: tuple, b: tuple) -> float:
    ix, iy = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
    return max(ix, 0) * max(iy, 0)


CLEAR = 12            # air between two graphics, or a graphic and a caption strip


def _collides(r: tuple, ins: Insert, obstacles) -> bool:
    return any(t0 < ins.end and ins.start < t1 and r[0] < o[2] + CLEAR and o[0] - CLEAR < r[2]
               and r[1] < o[3] + CLEAR and o[1] - CLEAR < r[3] for t0, t1, o in obstacles or [])


HAND_AIR = 20         # px of air around a hand box (the box already grows 18% for blur and motion)
HAND_PAD_S = 0.35     # a hand seen this close to the graphic's window counts (samples are 1/3 s apart)
HAND_WEIGHT = 6.0     # a graphic over a gesturing hand costs twice what the same area over the torso does
REST_SHARE = 0.35     # a hand resting on the table counts this much of a gesturing one


def _hand_zones(ins: Insert, hands: list | None) -> list[tuple[tuple, float]]:
    out = []
    for t, b, moving in hands or []:
        if ins.start - HAND_PAD_S <= t <= ins.end + HAND_PAD_S:
            out.append(((b[0] - HAND_AIR, b[1] - HAND_AIR, b[2] + HAND_AIR, b[3] + HAND_AIR), 1.0 if moving else REST_SHARE))
    return out


def place(ins: Insert, faces_out: list[tuple[float, tuple]], zone: dict, obstacles: list | None = None,
          hands: list | None = None) -> tuple[float, float, float, str] | None:
    """(x, y, scale, why) for the best spot, or None when no size down to 60% fits off every face.
    `obstacles`: [(t0, t1, rect)] things already on screen in the insert's window (routed caption strips, other graphics,
    stage clips). The spot avoids them too; if that is impossible the graphic still avoids every face and the reason says
    it overlaps another element, so the conflict is reported and never silent.
    `hands`: [(t, box, gesturing)] from ingest.hands. A gesturing hand is kept clear like an obstacle; if that leaves no
    room, the spot with the least hand overlap wins and the reason says so. Without hand data the torso zone stands in."""
    spot = _place(ins, faces_out, zone, obstacles, hands, True)
    if spot is None and hands:
        spot = _place(ins, faces_out, zone, obstacles, hands, False)
    if spot is None and obstacles:
        spot = _place(ins, faces_out, zone, None, hands, False)
        if spot:
            spot = (*spot[:3], "no free room beside the captions and other graphics: it overlaps one, check the frame")
    return spot


def _place(ins: Insert, faces_out: list, zone: dict, obstacles: list | None, hands: list | None = None,
           hard_hands: bool = False) -> tuple[float, float, float, str] | None:
    hand_z = _hand_zones(ins, hands)
    faces = [f for t, f in faces_out if ins.start <= t <= ins.end]
    face_z = [face_zone(f) for f in faces]
    bodies = [body_zone(f) for f in faces]
    side = lead_side(faces)
    top, bottom = zone["y"][0], _bottom(ins, zone)
    left, right = zone["x"][0], zone["x"][1]
    cands = [(cx / 100, cy / 1000) for cx in range(5, 96, 2) for cy in range(50, 951, 10)]
    scale, fallback = ins.scale, None
    while scale >= ins.scale * MIN_SHRINK - 1e-6:
        best = None
        for cx, cy in cands:
            r = painted_rect(replace(ins, x=cx, y=cy, scale=scale))
            if r[0] < left or r[2] > right or r[1] < top or r[3] > bottom:
                continue
            if any(_hits(r, f) for f in face_z) or _collides(r, ins, obstacles):
                continue
            area = max((r[2] - r[0]) * (r[3] - r[1]), 1)
            moving_hit = hard_hands and any(w >= 1.0 and _overlap(r, z) > 0 for z, w in hand_z)
            if moving_hit:
                continue
            body = sum(_overlap(r, b) for b in bodies) / area                 # 0..1 share of the graphic over the body
            hand = sum(w * _overlap(r, z) for z, w in hand_z) / area          # 0..1 share over the hands (gesturing = 1)
            lead = -0.15 if side and (cx - 0.5) * side > 0 else 0.0
            dist = ((cx - ins.x) ** 2 + (cy - ins.y) ** 2) ** 0.5
            score = body * 3.0 + hand * HAND_WEIGHT + lead + dist * 0.8
            if best is None or score < best[0]:
                best = (score, cx, cy, body, hand)
        if best is not None:
            if hand_z and best[4] >= 0.02:
                if fallback is None:
                    fallback = (round(best[1], 3), round(best[2], 3), round(scale, 2),
                                "off every face, but over a hand: no clearer room, check the frame")
            elif best[3] < 0.05:
                why = "above the head or in free space" + (", clear of the hands" if hand_z else "") + \
                    (", on the lead-room side" if side and (best[1] - 0.5) * side > 0 else "")
                return round(best[1], 3), round(best[2], 3), round(scale, 2), why
            if fallback is None:
                fallback = (round(best[1], 3), round(best[2], 3), round(scale, 2), "off every face, but over the body: no clearer room")
        scale = round(scale - 0.05, 2)
    return fallback
