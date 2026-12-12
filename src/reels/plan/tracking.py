"""Speaker following (Phase 17 audit fix): the crop window follows the speaker instead of freezing on a segment median.

Before this a segment's window was placed once, from the median of the speaker's eyes. A speaker who leans, shifts or
stands up inside a segment (video-2 `step-2`: eyes moved 178 px up and down) drifted away from the eye-line, and a
punch-in zoomed into the wrong place. `follow()` turns the speaker's per-sample window targets into a few keyframes:

  median of 3      one bad landmark sample (a blink, a half-turned head) cannot move the frame
  dead band        movement smaller than DEADBAND of the window height is ignored: no breathing, no micro-jitter
  persistence      the window only starts moving when two samples in a row are outside the dead band (hysteresis)
  speed limit      it glides at most MAX_SPEED window-heights per second (a camera operator, not a snap)
  few keyframes    collinear points are dropped (at most MAX_KEYS), so the filter expression stays short

A speaker who stays within the dead band gets no path at all: the window stays static, exactly as before.
"""
from __future__ import annotations

DEADBAND = 0.025         # of the window height (about 38 px on a 1536 px window): below this the frame holds still
MAX_SPEED = 0.12         # window heights per second: 180 px/s on a 1536 px window, a slow pan
MAX_KEYS = 12
FLAT_PX = 3.0            # a keyframe closer than this to the line between its neighbours is dropped


def _median3(vals: list[float]) -> list[float]:
    out = []
    for i in range(len(vals)):
        w = sorted(vals[max(i - 1, 0):i + 2])
        out.append(w[len(w) // 2])
    return out


def _thin(keys: list[tuple[float, float, float]]) -> list[tuple[float, float, float]]:
    keys = list(keys)
    changed = True
    while changed and len(keys) > 2:
        changed = False
        for i in range(1, len(keys) - 1):
            (t0, x0, y0), (t1, x1, y1), (t2, x2, y2) = keys[i - 1], keys[i], keys[i + 1]
            u = (t1 - t0) / (t2 - t0) if t2 > t0 else 0.5
            if abs(x1 - (x0 + (x2 - x0) * u)) < FLAT_PX and abs(y1 - (y0 + (y2 - y0) * u)) < FLAT_PX:
                del keys[i]
                changed = True
                break
    while len(keys) > MAX_KEYS:                                   # still too many: drop the least-informative one
        i = min(range(1, len(keys) - 1), key=lambda i: abs(keys[i][1] - (keys[i - 1][1] + keys[i + 1][1]) / 2)
                + abs(keys[i][2] - (keys[i - 1][2] + keys[i + 1][2]) / 2))
        del keys[i]
    return keys


def follow(samples: list[tuple[float, float, float]], height: float, duration: float,
           deadband: float = DEADBAND, max_speed: float = MAX_SPEED) -> tuple[tuple[float, float, float], ...]:
    """Keyframes ((seconds, x, y), ...) for a window of `height` px that follows `samples` [(t, x, y)] (t in seconds from
    the segment start, x/y the window's top-left that would frame the speaker at that moment). () = hold still."""
    if len(samples) < 3:
        return ()
    ts = [s[0] for s in samples]
    xs, ys = _median3([s[1] for s in samples]), _median3([s[2] for s in samples])
    band = deadband * height
    cx, cy = xs[0], ys[0]
    keys = [(0.0, cx, cy)]
    t_prev = 0.0
    out_count = 0
    for i in range(1, len(samples)):
        t = ts[i]
        dt = max(t - t_prev, 1e-3)
        far = abs(xs[i] - cx) > band or abs(ys[i] - cy) > band
        out_count = out_count + 1 if far else 0
        if out_count >= 2 or (far and i == len(samples) - 1):
            step = max_speed * height * dt
            nx = cx + max(-step, min(step, xs[i] - cx))
            ny = cy + max(-step, min(step, ys[i] - cy))
            cx, cy = nx, ny
        keys.append((t, cx, cy))
        t_prev = t
    keys.append((max(duration, ts[-1]), cx, cy))
    if max(abs(k[1] - keys[0][1]) for k in keys) <= band and max(abs(k[2] - keys[0][2]) for k in keys) <= band:
        return ()
    return tuple((round(t, 3), round(x, 1), round(y, 1)) for t, x, y in _thin(keys))
