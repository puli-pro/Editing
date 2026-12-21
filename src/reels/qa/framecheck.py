"""framecheck: does the finished file play the way it was built? (Phase 14.5)

Two deterministic checks on the rendered reel, no tokens (ffmpeg + numpy):

1. One-frame flicker. Frame i is a flicker when it differs strongly from both neighbours while those neighbours
   match each other (a flash, a stray overlay frame, a wrong-frame glitch). A cut or a fast move does not
   match that pattern, because frame i+1 is then close to frame i or far from frame i-1. Planned chapter
   flashes (`transition: flash`) are excluded by their windows.
2. Seek determinism. The same frame read by exact sequential decode and by a fast seek must match, and the
   frame count must match the duration at the delivery frame rate. A mismatch means variable frame rate,
   duplicated or dropped frames, or an encode that a platform re-encode will play differently.

3. Flash safety (2026-12-13, knowledge base 28.3). No more than three general flashes in any one second (the WCAG
   2.3.1 threshold): a flash is a pair of opposing changes of at least 10% relative luminance where the darker state
   is under 0.80, over an area of at least a quarter of the frame. Measured on overlapping quarter-frame blocks, so a
   flashing corner graphic counts only when it is large. Red flashes are not measured separately.

4. Grade seams (2026-12-20, enhancement stage). At a picture-only cut (the next segment starts where the last one
   ended in the same take, same zoom and layout) the viewer sees one continuous shot, so the colour must not step.
   The mean colour of the two frames either side of the cut is compared with the clip's own frame-to-frame motion;
   a step well above it is a grade seam (a per-scene correction that changed at an invisible cut). A warning, never a
   failure: a real light change can land on a cut.

Frames are compared at 1/8 size in grey, so a 50 s reel is about 1500 small frames.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from reels.qa.checks import Finding

FPS = 30
SCALE_W, SCALE_H = 135, 240
FLICKER_DIFF = 7.0            # mean absolute grey-level jump (of 255) that a viewer sees as a flash
FLICKER_MATCH = 0.35          # neighbours must agree to within this share of the jump
FLASH_PAD_S = 0.35            # slack around a planned transition window (the longest, colour bloom, is 0.3 s)
SEEK_POINTS = 5
SEEK_TOLERANCE = 2.5          # mean abs grey difference allowed between sequential decode and fast seek
FRAME_SLACK = 1               # frames of difference tolerated between count and duration * fps
SEAM_MIN = 6.0                # levels (of 255) of mean colour step at a picture-only cut that a viewer can see
SEAM_K = 3.0                  # ... and this many times the clip's own 95th-percentile frame-to-frame step


def read_gray(render: Path, w: int = SCALE_W, h: int = SCALE_H):
    """Every frame of the render as a (n, h, w) uint8 grey array."""
    import numpy as np

    from reels.ff import tool

    proc = subprocess.run([tool("ffmpeg"), "-v", "error", "-i", str(render), "-vf", f"scale={w}:{h}:flags=area,format=gray",
                           "-fps_mode", "passthrough", "-f", "rawvideo", "-"], capture_output=True)
    size = w * h
    n = len(proc.stdout) // size
    return np.frombuffer(proc.stdout[:n * size], dtype=np.uint8).reshape(n, h, w)


def flicker_frames(gray, ignore: list[tuple[float, float]] | None = None, fps: float = FPS,
                   jump: float = FLICKER_DIFF, match: float = FLICKER_MATCH) -> list[int]:
    """Indices of one-frame outliers: far from both neighbours, while the neighbours agree with each other."""
    import numpy as np

    g = gray.astype(np.float32)
    if len(g) < 3:
        return []
    d_prev = np.abs(g[1:-1] - g[:-2]).mean(axis=(1, 2))
    d_next = np.abs(g[2:] - g[1:-1]).mean(axis=(1, 2))
    d_skip = np.abs(g[2:] - g[:-2]).mean(axis=(1, 2))
    hit = (d_prev > jump) & (d_next > jump) & (d_skip < match * np.minimum(d_prev, d_next))
    out = []
    for k in np.nonzero(hit)[0]:
        i = int(k) + 1
        t = i / fps
        if any(a - FLASH_PAD_S <= t <= b + FLASH_PAD_S for a, b in (ignore or [])):
            continue
        out.append(i)
    return out


FLASH_DELTA = 0.10            # relative-luminance change that counts as one transition
FLASH_DARK = 0.80             # the darker state must be below this (WCAG general flash)
FLASH_MAX_PER_S = 3           # flashes allowed in any one-second window
FLASH_GRID = 4                # 4x4 tiles; 2x2 tile blocks = a quarter of the frame


def _relative_luminance(gray):
    """sRGB-encoded grey (0-255) to linear relative luminance (0-1)."""
    import numpy as np

    c = gray.astype(np.float32) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _transitions(series) -> list[int]:
    """Frame indices where luminance reverses by at least FLASH_DELTA with the darker side under FLASH_DARK."""
    out: list[int] = []
    ext, dirn = float(series[0]), 0
    for i, x in enumerate(series[1:], start=1):
        x = float(x)
        if dirn and (x - ext) * dirn > 0:
            ext = x                                   # still moving the same way: extend the extreme
            continue
        if abs(x - ext) >= FLASH_DELTA and min(x, ext) < FLASH_DARK:
            dirn = 1 if x > ext else -1
            out.append(i)
            ext = x
        elif not dirn:
            ext = x if abs(x - ext) < FLASH_DELTA / 2 else ext
    return out


def flash_rate(gray, fps: float = FPS) -> tuple[float, float]:
    """(most flashes in any one-second window, its start time) over quarter-frame blocks."""
    import numpy as np

    n = len(gray)
    if n < 3:
        return 0.0, 0.0
    lum = _relative_luminance(gray)
    h, w = lum.shape[1] // FLASH_GRID * FLASH_GRID, lum.shape[2] // FLASH_GRID * FLASH_GRID
    tiles = lum[:, :h, :w].reshape(n, FLASH_GRID, h // FLASH_GRID, FLASH_GRID, w // FLASH_GRID).mean(axis=(2, 4))
    win = max(1, int(round(fps)))
    # A block (2x2 tiles, a quarter of the frame) flashes only when all four of its tiles do: a small bright graphic
    # flashing in one corner moves its tile but not the whole quarter.
    per_tile = [[_transitions(tiles[:, r, c]) for c in range(FLASH_GRID)] for r in range(FLASH_GRID)]
    starts = sorted({t for row in per_tile for tr in row for t in tr})
    worst, at = 0.0, 0.0
    for r in range(FLASH_GRID - 1):
        for c in range(FLASH_GRID - 1):
            block = [per_tile[r][c], per_tile[r][c + 1], per_tile[r + 1][c], per_tile[r + 1][c + 1]]
            for start in starts:
                flashes = min(sum(1 for t in tr if start <= t < start + win) for tr in block) / 2.0
                if flashes > worst:
                    worst, at = flashes, start / fps
    return worst, at


def check_flash_safety(gray, fps: float = FPS) -> Finding:
    rate, at = flash_rate(gray, fps)
    if rate > FLASH_MAX_PER_S:
        return Finding("flash safety", "fail", f"{rate:g} flashes in one second from {at:.2f}s (limit {FLASH_MAX_PER_S}): "
                       "photosensitive risk; slow the flashes or make them smaller or dimmer",
                       {"flashes_per_s": rate, "at_s": round(at, 2)})
    return Finding("flash safety", "pass", f"at most {rate:g} flash(es) in any second (limit {FLASH_MAX_PER_S})")


def flash_windows(render_info: dict) -> list[tuple[float, float]]:
    """Output-time windows of planned transitions that change the picture on purpose: the cut into or out of a
    segment whose transition is `flash` or any other typed transition (render/transitions.py)."""
    from reels.render.transitions import TYPED

    t, spans = 0.0, []
    segs = render_info.get("segments") or []
    for k, s in enumerate(segs):
        dur = s["end"] - s["start"]
        if s.get("transition") in TYPED:
            spans.append((t, t))                              # the cut into this segment
        if k + 1 < len(segs) and segs[k + 1].get("transition") in TYPED:
            spans.append((t + dur, t + dur))                  # the cut into the next
        t += dur
    return sorted(set((round(a, 3), round(b, 3)) for a, b in spans))


def _frame_at(render: Path, index: int, sequential: bool):
    """Grey frame `index`. The fast seek aims 1 ms BEFORE the frame: ffmpeg returns the first frame at or after the
    requested time, so a time rounded up in the 4th decimal (43.0667 for 43.06667) skipped to the next frame, which on
    a cut or a move looked like a seek mismatch (found on my-first-reel, frame 1292)."""
    import numpy as np

    from reels.ff import tool

    if sequential:
        argv = [tool("ffmpeg"), "-v", "error", "-i", str(render), "-vf",
                f"select=eq(n\\,{index}),scale={SCALE_W}:{SCALE_H}:flags=area,format=gray",
                "-frames:v", "1", "-fps_mode", "passthrough", "-f", "rawvideo", "-"]
    else:
        argv = [tool("ffmpeg"), "-v", "error", "-ss", f"{max(index / FPS - 0.001, 0):.4f}", "-i", str(render), "-frames:v", "1", "-vf",
                f"scale={SCALE_W}:{SCALE_H}:flags=area,format=gray", "-f", "rawvideo", "-"]
    proc = subprocess.run(argv, capture_output=True)
    if len(proc.stdout) < SCALE_W * SCALE_H:
        return None
    return np.frombuffer(proc.stdout[:SCALE_W * SCALE_H], dtype=np.uint8).reshape(SCALE_H, SCALE_W)


def seek_mismatches(render: Path, frame_count: int) -> list[dict]:
    import numpy as np

    out = []
    for p in range(1, SEEK_POINTS + 1):
        idx = int(frame_count * p / (SEEK_POINTS + 1))
        a, b = _frame_at(render, idx, True), _frame_at(render, idx, False)
        if a is None or b is None:
            continue
        diff = float(np.abs(a.astype(np.float32) - b.astype(np.float32)).mean())
        if diff > SEEK_TOLERANCE:
            out.append({"frame": idx, "diff": round(diff, 2)})
    return out


def check_frames(render: Path, render_info: dict | None) -> list[Finding]:
    from reels.ff import ffprobe_json

    gray = read_gray(render)
    if len(gray) == 0:
        return [Finding("frame integrity", "warn", "could not decode frames for the flicker check")]
    found: list[Finding] = []
    flashes = flash_windows(render_info or {})
    bad = flicker_frames(gray, flashes)
    if bad:
        times = ", ".join(f"{i / FPS:.2f}s" for i in bad[:5])
        found.append(Finding("flicker", "fail", f"{len(bad)} one-frame flash(es) at {times}: a stray frame between two "
                             "matching ones; check inserts and cuts at those times", {"frames": bad[:20]}))
    else:
        found.append(Finding("flicker", "pass", f"no one-frame flicker in {len(gray)} frames"))
    found.append(check_flash_safety(gray))
    v = next((s for s in ffprobe_json(render)["streams"] if s.get("codec_type") == "video"), {})
    duration = float(v.get("duration") or ffprobe_json(render)["format"].get("duration") or 0)
    expected = round(duration * FPS)
    if abs(len(gray) - expected) > FRAME_SLACK:
        found.append(Finding("seek determinism", "fail", f"{len(gray)} frames for {duration:.2f} s at {FPS} fps "
                             f"(expected about {expected}): duplicated or dropped frames", {"frames": len(gray), "expected": expected}))
    else:
        miss = seek_mismatches(render, len(gray))
        if miss:
            found.append(Finding("seek determinism", "fail", f"{len(miss)} of {SEEK_POINTS} sampled frames differ between "
                                 f"sequential decode and seek (e.g. frame {miss[0]['frame']}, diff {miss[0]['diff']}): "
                                 "the file is not frame-accurate", {"mismatches": miss}))
        else:
            found.append(Finding("seek determinism", "pass", f"{len(gray)} frames match {duration:.2f} s; "
                                 f"{SEEK_POINTS} sampled frames identical by decode and seek"))
    return found


def read_rgb_means(render: Path, w: int = 32, h: int = 56):
    """The mean R, G, B of every frame (n, 3), from a tiny decode."""
    import numpy as np

    from reels.ff import tool

    proc = subprocess.run([tool("ffmpeg"), "-v", "error", "-i", str(render), "-vf", f"scale={w}:{h}:flags=area,format=rgb24",
                           "-fps_mode", "passthrough", "-f", "rawvideo", "-"], capture_output=True)
    size = w * h * 3
    n = len(proc.stdout) // size
    return np.frombuffer(proc.stdout[:n * size], dtype=np.uint8).reshape(n, h * w, 3).mean(1)


def seam_cuts(render_info: dict, fps: float = FPS) -> list[tuple[int, str]]:
    """(frame index of the first frame after the cut, "a->b") for every picture-only cut with no framing change."""
    segs = (render_info or {}).get("segments") or []
    out, t = [], 0.0
    for a, b in zip(segs, segs[1:]):
        t += float(a["end"]) - float(a["start"])
        same_take = a.get("source") == b.get("source") and abs(float(b["start"]) - float(a["end"])) < 0.002
        same_frame = abs(float(a.get("zoom") or 1) - float(b.get("zoom") or 1)) < 1e-3 and \
            (a.get("layout") or {}).get("mode") == (b.get("layout") or {}).get("mode")
        plain = b.get("transition") in (None, "", "ease", "cut")
        if same_take and same_frame and plain:
            out.append((int(round(t * fps)), f"{a.get('id')}->{b.get('id')}"))
    return out


def grade_seams(means, cuts: list[tuple[int, str]]) -> list[dict]:
    """The cuts where the mean colour steps well above the clip's own frame-to-frame change."""
    import numpy as np

    if len(means) < 8 or not cuts:
        return []
    steps = np.abs(np.diff(means, axis=0)).max(1)
    base = float(np.percentile(steps, 95))
    out = []
    for i, label in cuts:
        if not 2 <= i <= len(means) - 2:
            continue
        before, after = means[i - 2:i].mean(0), means[i:i + 2].mean(0)
        step = float(np.abs(after - before).max())
        if step > max(SEAM_MIN, SEAM_K * base):
            out.append({"cut": label, "frame": i, "step": round(step, 1), "baseline": round(base, 1)})
    return out


def source_step(path: Path, t: float, fps: float = FPS, w: int = 32, h: int = 32) -> float | None:
    """The source's own colour step at `t` (seconds), measured like grade_seams (2 frames before against 2 after)."""
    import numpy as np

    from reels.ff import tool

    start = max(0.0, t - 2.5 / fps)
    proc = subprocess.run([tool("ffmpeg"), "-v", "error", "-ss", f"{start:.4f}", "-i", str(path), "-frames:v", "5",
                           "-vf", f"scale={w}:{h}:flags=area,format=rgb24", "-f", "rawvideo", "-"], capture_output=True)
    size = w * h * 3
    n = len(proc.stdout) // size
    if n < 4:
        return None
    m = np.frombuffer(proc.stdout[:n * size], dtype=np.uint8).reshape(n, h * w, 3).mean(1)
    k = min(2, n // 2)
    return float(np.abs(m[k:k + 2].mean(0) - m[max(0, k - 2):k].mean(0)).max())


FOOTAGE_SHARE = 0.6        # the source steps at least this share of the render's step: the light changed in the scene


def footage_seams(seams: list[dict], render_info: dict, raw: Path) -> list[dict]:
    """The seams the footage makes itself (a lamp, a film's light cue at the cut), measured on the source at the cut's
    source time (2026-12-21: a film clip's lights rising at a picture-only cut read as a grade seam)."""
    segs = {f"{a.get('id')}->{b.get('id')}": b for a, b in zip(render_info.get("segments") or [],
                                                                (render_info.get("segments") or [])[1:])}
    own = []
    for sm in seams:
        b = segs.get(sm["cut"])
        src = raw / str((b or {}).get("source") or "")
        if b is None or not src.is_file():
            continue
        # The light may ramp across the cut over a few frames: the strongest source step within 2 frames of it counts.
        steps = [source_step(src, float(b["start"]) + d / FPS) for d in (-2, -1, 0, 1, 2)]
        step = max((x for x in steps if x is not None), default=None)
        if step is not None and step >= FOOTAGE_SHARE * sm["step"]:
            own.append({**sm, "source_step": round(step, 1)})
    return own


def check_grade_seams(render: Path, render_info: dict | None) -> list[Finding]:
    cuts = seam_cuts(render_info or {})
    if not cuts:
        return []
    seams = grade_seams(read_rgb_means(render), cuts)
    raw = Path(render).resolve().parents[2] / "raw"
    own = footage_seams(seams, render_info or {}, raw) if seams and raw.is_dir() else []
    seams = [sm for sm in seams if sm["cut"] not in {o["cut"] for o in own}]
    if own and not seams:
        return [Finding("grade seams", "pass", f"no colour step made by the grade at {len(cuts)} picture-only cut(s); "
                        f"the footage's own light changes at {', '.join(o['cut'] for o in own)}", {"footage": own})]
    if seams:
        worst = max(seams, key=lambda s: s["step"])
        return [Finding("grade seams", "warn", f"the colour steps at {len(seams)} picture-only cut(s), worst "
                        f"{worst['cut']} ({worst['step']:.0f} levels against the clip's own {worst['baseline']:.0f}): "
                        "the viewer sees one shot change colour; check enhance.color (one correction per stretch)",
                        {"seams": seams})]
    return [Finding("grade seams", "pass", f"no colour step at {len(cuts)} picture-only cut(s)")]
