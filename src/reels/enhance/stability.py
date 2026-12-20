"""Stabilisation through the crop: the window the reel already cuts from each take is moved against the camera's
shake, frame by frame, so the picture holds still without a second filter pass and without blurred edges.

enhance/measure.py measured, per take, how far the backdrop jitters once the intended motion (a pan, a slow drift) is
smoothed away. A take steadier than `SHAKE_RMS` (about 2.5 px at 1080 wide) is left alone (`mode: auto`): a tripod
needs nothing. A shaky take gets:
- a small extra zoom (`margin`), just enough to hold the 99th percentile of the correction inside the source, capped at
  MAX_MARGIN so a very shaky take is steadied as far as a gentle zoom allows, never cropped into a close-up
- the correction added to the crop window's position for every frame of every segment cut from it (render/graph.py
  `Crop.shake`), clamped inside the source

Near the edge of the source the correction is eased into the room that is left (soft_limit: a tanh knee), never
cut off at the border: a hard clamp stops the steadying dead for a few frames and reads as a jolt.

Seek-safe by construction: the correction is indexed by the take's own clock, so a segment cut from anywhere in the
take gets exactly its own frames' correction (a two-pass stabiliser run per segment would restart at every cut).
"""

from __future__ import annotations

import numpy as np

SHAKE_RMS = 0.0025              # share of the frame width: steadier than this is left alone
MAX_MARGIN = 1.08               # the extra zoom a steadied take may take


def decide(doc: dict, cfg: dict) -> dict[str, dict]:
    """{take: {"apply", "rms", "margin", "why"}} from the measured shake and the `stabilize` settings."""
    from reels.enhance.config import norm

    mode = norm((cfg or {}).get("mode", "auto"))
    out = {}
    for name, take in (doc.get("takes") or {}).items():
        sh = ((take.get("video") or {}).get("shake")) or {}
        rms = float(sh.get("rms", 0.0))
        dx, dy = np.asarray(sh.get("dx") or [0.0]), np.asarray(sh.get("dy") or [0.0])
        need = float(max(np.percentile(np.abs(dx), 99), np.percentile(np.abs(dy), 99) * 9 / 16)) if len(dx) > 1 else 0.0
        apply = mode == "on" or (mode == "auto" and rms > SHAKE_RMS)
        if mode == "off":
            why = "off"
        elif not sh.get("dx"):
            apply, why = False, "no shake measured"
        elif apply:
            why = f"shake {rms * 1080:.1f} px RMS at 1080 wide: steadied"
        else:
            why = f"steady ({rms * 1080:.1f} px RMS at 1080 wide): left alone"
        margin = round(min(MAX_MARGIN, 1 / max(1 - 2 * need, 0.5)), 4) if apply else 1.0
        out[name] = {"apply": bool(apply), "rms": rms, "margin": margin, "why": why}
    return out


def segment_shake(take: dict, start: float, duration: float, src_w: int, src_h: int, fps: int = 30) -> tuple:
    """((t, dx, dy), ...) in source pixels for every frame of a segment, from the take's measured correction."""
    sh = ((take or {}).get("video") or {}).get("shake") or {}
    dx, dy = sh.get("dx") or [], sh.get("dy") or []
    if not dx:
        return ()
    out = []
    n = max(1, int(round(duration * fps)))
    for i in range(n + 1):
        t = i / fps
        k = min(len(dx) - 1, max(0, int(round((start + t) * fps))))
        out.append((round(t, 4), round(dx[k] * src_w, 2), round(dy[k] * src_h, 2)))
    return tuple(out)


def soft_limit(v: float, low_room: float, high_room: float) -> float:
    """v eased into [-low_room, high_room] with a tanh knee: slope 1 at 0 (small corrections pass untouched), never
    past the room, never a hard stop."""
    room = high_room if v >= 0 else low_room
    if room <= 0:
        return 0.0
    return float(room * np.tanh(v / room))


def limit_to_crop(shake: tuple, crop, src_w: int, src_h: int) -> tuple:
    """The per-frame shifts eased into the room the crop window has inside the source at that moment."""
    from reels.render.graph import crop_at

    out = []
    for t, dx, dy in shake:
        x, y = crop_at(crop, t)
        out.append((t, round(soft_limit(dx, x, src_w - crop.w - x), 2), round(soft_limit(dy, y, src_h - crop.h - y), 2)))
    return tuple(out)
