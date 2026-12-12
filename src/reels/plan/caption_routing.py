"""Caption zone routing (Phase 17): captions go where the faces are not.

The caption band sits low in the frame. On a close-up the chin is above it; on a wide or group shot a face can sit in
it, and the QA check "captions cross a face" fails (real-nasa, group shot, gate review). Routing reads the faces as they
land in the OUTPUT frame (through crop, zoom and layout) and, for every stretch where a face core sits in the band,
moves the captions to the nearest free strip: below the chin if it fits above the safe zone's floor, otherwise above
the head. The result is a list of (start, end, y) windows the caption builder turns into top-anchored positions.
"""
from __future__ import annotations

CARD_H = 170            # one line of caption type plus its outline
GAP = 28                # air between a face and a caption
HAIR = 0.8              # the head extends 0.8 face heights above the detector's box
STEP_S = 0.5            # face samples are about this far apart; a window reaches half a step either side


def _band(zone: dict, y_offset: int = 0) -> tuple[int, int, int, int]:
    y1 = zone["y"][1] - y_offset
    return zone["x"][0], y1 - CARD_H, zone["x"][1], y1


def _in_band(face: tuple, band: tuple) -> bool:
    fx0, fy0, fx1, fy1 = face
    core_top = fy0 + 0.2 * (fy1 - fy0)
    return band[1] < fy1 and band[3] > core_top and min(fx1, band[2]) - max(fx0, band[0]) >= 0.3 * max(1, fx1 - fx0)


def routes(faces_out: list[tuple[float, tuple]], zone: dict, y_offset: int = 0, step_s: float = STEP_S) -> list[tuple[float, float, int]]:
    """[(start, end, y_top)] windows where captions move. `faces_out`: [(t, (x0, y0, x1, y1))] in output pixels."""
    band = _band(zone, y_offset)
    by_t: dict[float, list[tuple]] = {}
    for t, b in faces_out:
        by_t.setdefault(round(t, 2), []).append(b)
    hot = [(t, bs) for t, bs in sorted(by_t.items()) if any(_in_band(b, band) for b in bs)]
    out: list[tuple[float, float, int]] = []
    group: list[tuple[float, list]] = []

    def flush() -> None:
        if not group:
            return
        faces = [b for _, bs in group for b in bs]
        chin = max(b[3] for b in faces)
        head = min(b[1] - int(HAIR * (b[3] - b[1])) for b in faces)
        below, above = chin + GAP, head - GAP - CARD_H
        if below + CARD_H <= zone["y"][1] - y_offset:
            y = below
        elif above >= zone["y"][0]:
            y = above
        else:
            group.clear()
            return                                   # no free strip: the caption stays put and QA says so
        out.append((round(group[0][0] - step_s / 2, 2), round(group[-1][0] + step_s / 2, 2), int(y)))
        group.clear()

    for t, bs in hot:
        if group and t - group[-1][0] > step_s * 1.6:
            flush()
        group.append((t, bs))
    flush()
    return out


def check(routed: list, faces_out: list, zone: dict, y_offset: int = 0) -> list[str]:
    """What routing could not solve: face-in-band moments that have no window."""
    band = _band(zone, y_offset)
    bad = []
    for t, b in faces_out:
        if _in_band(b, band) and not any(a <= t <= z for a, z, _ in routed):
            bad.append(round(t, 1))
    return [f"captions: no free strip at {sorted(set(bad))[:5]} s (faces fill the frame); use less zoom or a wider shot"] if bad else []
