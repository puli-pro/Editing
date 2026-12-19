"""Caption zone routing (Phase 17): captions go where the faces are not.

The caption band sits low in the frame. On a close-up the chin is above it; on a wide or group shot a face can sit in
it, and the QA check "captions cross a face" fails (real-nasa, group shot, gate review). Routing reads the faces as they
land in the OUTPUT frame (through crop, zoom and layout) and, for every stretch where a face core sits in the band,
moves the captions to the nearest free strip: below the chin if it fits above the safe zone's floor, otherwise above
the head. The result is a list of (start, end, y) windows the caption builder turns into top-anchored positions.
"""
from __future__ import annotations

CARD_H = 170            # one caption line: 86 px type x 1.2 line height, 2 x 7 px outline and a little air
GAP = 28                # air between a face and a caption (about one outline plus a quarter line)
HAIR = 0.8              # the head extends 0.8 face heights above the detector's box (frame-reviewed, same as inserts.face_zone)
CLEAR = 12              # air between a caption strip and a graphic
STEP_S = 0.5            # face samples are about this far apart; a window reaches half a step either side


CUT_EPS = 0.02       # s: a face sample this close to a cut belongs to the shot that ends there


def _band(zone: dict, y_offset: int = 0) -> tuple[int, int, int, int]:
    y1 = zone["y"][1] - y_offset
    return zone["x"][0], y1 - CARD_H, zone["x"][1], y1


def _in_band(face: tuple, band: tuple) -> bool:
    fx0, fy0, fx1, fy1 = face
    core_top = fy0 + 0.2 * (fy1 - fy0)
    return band[1] < fy1 and band[3] > core_top and min(fx1, band[2]) - max(fx0, band[0]) >= 0.3 * max(1, fx1 - fx0)


def _hits_blocked(rect: tuple, a: float, b: float, blocked) -> bool:
    return any(t0 < b and a < t1 and rect[0] < r[2] + CLEAR and r[0] - CLEAR < rect[2]
               and rect[1] < r[3] + CLEAR and r[1] - CLEAR < rect[3] for t0, t1, r in blocked or [])


HAND_HOLD_S = 0.8       # a gesturing hand must be in the band twice within this long before captions give way to it
HAND_PAD_S = 0.35       # a hand seen this close to a card's window counts (samples are 1/3 s apart)


def _hand_in_band(hand: tuple, band: tuple) -> bool:
    x0, y0, x1, y1 = hand
    return band[1] < y1 and band[3] > y0 and min(x1, band[2]) - max(x0, band[0]) >= 0.3 * max(1, x1 - x0)


def cut_times(segments, shots: dict | None = None) -> list[float]:
    """Output times of the cuts between segments (each segment plays end - start seconds), plus, with `shots`
    (analysis/shots.json), the cuts already in the footage inside each segment: a new shot frames the faces
    somewhere else, so a caption strip never reaches across one either (drama test 2026-12-19)."""
    from reels.ingest.shots import inside

    out, t = [], 0.0
    segs = list(segments)
    for k, s in enumerate(segs):
        start, end = float(s.start), float(s.end)
        out += [round(t + c - start, 3) for c in inside((shots or {}).get(getattr(s, "source", None)) or [], start, end)]
        t += end - start
        if k < len(segs) - 1:
            out.append(round(t, 3))
    return sorted(out)


def routes(faces_out: list[tuple[float, tuple]], zone: dict, y_offset: int = 0, step_s: float = STEP_S,
           blocked: list | None = None, hands: list | None = None,
           cuts: list[float] | None = None) -> list[tuple[float, float, int]]:
    """[(start, end, y_top)] windows where captions move. `faces_out`: [(t, (x0, y0, x1, y1))] in output pixels.
    `blocked`: [(t0, t1, rect)] graphics that are already fixed on screen: a strip that would sit on one is not used, so
    captions and graphics are decided together (the caption strip wins over an automatic graphic, which moves instead).
    `hands`: [(t, box, gesturing)]: a face in the band always moves the captions (hard rule); a gesturing hand moves them
    only if it stays in the band (twice within HAND_HOLD_S) and a strip free of every hand exists, so a passing wave does
    not make the captions jump. A strip free of the hands is preferred for face moves too, but the face rule wins.
    `cuts`: output times where one segment ends; a window never reaches across a cut its faces were not seen on both
    sides of, because the next shot can frame the face somewhere else (two-tutorials test run: a strip chosen above a
    speaker in a window layout carried over the cut into a full-frame shot and sat on the mouth)."""
    band = _band(zone, y_offset)
    by_t: dict[float, list[tuple]] = {}
    for t, b in faces_out:
        by_t.setdefault(round(t, 2), []).append(b)
    face_hot = {t for t, bs in by_t.items() if any(_in_band(b, band) for b in bs)}
    sightings = sorted(round(t, 2) for t, b, moving in hands or [] if moving and _hand_in_band(b, band))
    hand_hot = {t for i, t in enumerate(sightings)
                if any(0 < abs(t - u) <= HAND_HOLD_S for k, u in enumerate(sightings) if k != i)} & set(by_t)
    hand_blocked = [(t - HAND_PAD_S, t + HAND_PAD_S, tuple(b)) for t, b, moving in hands or [] if moving]
    hot = [(t, by_t[t]) for t in sorted(face_hot | hand_hot)]
    out: list[tuple[float, float, int]] = []
    group: list[tuple[float, list]] = []

    def flush() -> None:
        if not group:
            return
        faces = [b for _, bs in group for b in bs]
        chin = max(b[3] for b in faces)
        head = min(b[1] - int(HAIR * (b[3] - b[1])) for b in faces)
        below, above = chin + GAP, head - GAP - CARD_H
        a, b = round(group[0][0] - step_s / 2, 2), round(group[-1][0] + step_s / 2, 2)
        before = [c for c in cuts or [] if c <= group[0][0]]
        after = [c for c in cuts or [] if c > group[-1][0] - CUT_EPS]
        if before:
            a = max(a, before[-1])
        if after:
            b = min(b, after[0])
        face_forced = any(t in face_hot for t, _ in group)
        y = None
        for obstacles in ([*(blocked or []), *hand_blocked], blocked) if face_forced else ([*(blocked or []), *hand_blocked],):
            for cand, ok in ((below, below + CARD_H <= zone["y"][1] - y_offset), (above, above >= zone["y"][0])):
                if ok and not _hits_blocked((zone["x"][0], cand, zone["x"][1], cand + CARD_H), a, b, obstacles):
                    y = cand
                    break
            if y is not None:
                break
        group.clear()
        if y is not None:                            # none free: the caption stays put (a face case is reported by check())
            out.append((a, b, int(y)))

    for t, bs in hot:
        # A cut between two hot samples ends the window too: one strip for faces from two shots sat on the mouth in
        # the second (draft 7, 15.0 s: a window layout cut to a full-frame shot).
        # A sample on the cut itself is the last frame of the shot that ends there (draft 8, 15.0 s): it stays with the
        # earlier shot, whose window then stops at the cut.
        if group and (t - group[-1][0] > step_s * 1.6 or any(group[-1][0] < c < t - CUT_EPS for c in cuts or [])):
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
