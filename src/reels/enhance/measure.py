"""Measure every take once for the enhancement stage: scenes, colour, camera shake and sound (analysis/enhance.json).

One decode of the picture per take (30 fps, 384 px tall) gives, frame by frame:
- scene changes: a luma-and-colour histogram distance between neighbouring frames (a cut), and slow light drift inside
  one shot (a cloud, a lamp switched on) split into lighting sections, so every stretch is graded on its own numbers
- colour, every 6th frame: black, mid and white points, contrast, saturation, the colour of the near-neutral pixels
  (the white balance evidence), and of the skin-toned pixels (so a correction never turns a face green or grey)
- camera shake: the global shift of the backdrop (top band and both side columns, where the speaker rarely is) from
  the previous frame by phase correlation; the shake is what is left after the intended motion (a 0.5 s smoothing) is
  taken away. A tripod measures near zero and is left alone
One decode of the sound per take (48 kHz mono): speech level and spread, the noise floor, sample peaks and clipped
runs, and the spectrum of the speech in bands (rumble, mud, body, presence, sibilance, air).

Nothing here decides anything: enhance/color.py, enhance/audio.py and enhance/stability.py read these numbers. A take
whose content has not changed (content_stamp: its size and a hash of its first and last 4 MiB, so a copy or a touched
timestamp re-measures nothing and a re-export under the same name always re-measures) is not measured again, unless the measuring itself changed (VERSION and
a fingerprint of the constants below are part of the cache key). A take that fails to decode is recorded with its error
and the others are still measured; the decisions treat it as unmeasured (nothing applied to it).

Reliability (second pass, 2026-12-20):
- a flash (a camera flash, a phone screen lighting the face for a few frames) is a jump out and straight back: the
  frame after it matches the frame before it, so it is not a cut; two cuts closer than SCENE_MIN_S keep the stronger
- a backdrop shift counts only when at least two of the three backdrop strips agree (a hand in one side column, or a
  person walking behind, moves one strip and is not camera shake)
- exposure is read off the face as well as the whole frame (the face box from analysis/faces.json): a speaker in front
  of a bright window is judged by the face, not by the window
"""

from __future__ import annotations

import math
import subprocess
from pathlib import Path

import numpy as np

VERSION = 3
ANALYSIS_H = 384
FPS = 30
COLOUR_EVERY = 6               # colour stats on every 6th frame (5 a second)
SCENE_MIN_DIFF = 0.32          # histogram distance that is a cut whatever the clip's own noise
SCENE_MAD_K = 8.0              # ... or this many median absolute deviations above the clip's median
LIGHT_SHIFT = 0.07             # a sustained change of mean luma this large starts a new lighting section
LIGHT_MIN_S = 2.0              # lighting sections shorter than this are merged
SMOOTH_S = 0.5                 # the camera's intended motion: the trajectory smoothed over this sigma
FLASH_S = 0.25                 # a jump that comes straight back within this is a flash, not a cut
FLASH_MATCH = 0.5              # ... "straight back": the frames either side differ by under this share of the threshold
SCENE_MIN_S = 0.5              # two cuts closer than this keep the stronger one
STRIP_CONF = 4.0               # a strip's correlation peak must stand this far above its surface to be read
STRIP_AGREE = 1.5              # px (analysis size): strips that agree within this move together (the camera)
FACE_INNER = 0.6               # the inner share of the face box whose luma is the face's exposure
AUDIO_RATE = 48000

BANDS = {"rumble": (20, 80), "low": (80, 250), "mud": (250, 500), "body": (500, 2000),
         "presence": (2000, 5000), "sibilance": (5000, 9000), "air": (9000, 16000)}


STAMP_BYTES = 4 << 20


def content_stamp(path: Path) -> dict:
    """Identity of a take by its content, cheaply: size plus sha256 of the first and last STAMP_BYTES (a container's
    header and index sit there, so any re-encode or trim changes them). Name and mtime do not matter."""
    import hashlib

    size = path.stat().st_size
    h = hashlib.sha256(str(size).encode("utf-8"))
    with open(path, "rb") as f:
        h.update(f.read(STAMP_BYTES))
        if size > STAMP_BYTES:
            f.seek(max(STAMP_BYTES, size - STAMP_BYTES))
            h.update(f.read(STAMP_BYTES))
    return {"size": size, "sha256_ends": h.hexdigest()}


def settings_key() -> str:
    """A fingerprint of everything that shapes the numbers: a change here re-measures every take on the next run."""
    import hashlib

    vals = [VERSION, ANALYSIS_H, FPS, COLOUR_EVERY, SCENE_MIN_DIFF, SCENE_MAD_K, LIGHT_SHIFT, LIGHT_MIN_S, SMOOTH_S,
            FLASH_S, FLASH_MATCH, SCENE_MIN_S, STRIP_CONF, STRIP_AGREE, FACE_INNER, AUDIO_RATE, sorted(BANDS.items())]
    return hashlib.sha1(repr(vals).encode("utf-8")).hexdigest()[:12]


# ---- picture -----------------------------------------------------------------------------------------------------

def _hann2(h: int, w: int) -> np.ndarray:
    return np.outer(np.hanning(h), np.hanning(w)).astype(np.float32)


def phase_shift(a: np.ndarray, b: np.ndarray, win: np.ndarray | None = None) -> tuple[float, float, float]:
    """(dx, dy, confidence): how far b moved from a, in pixels (subpixel, parabolic peak). Confidence is the peak's
    height over the correlation surface's mean: low on a flat wall, where no shift can be read."""
    win = win if win is not None else _hann2(*a.shape)
    fa = np.fft.rfft2((a - a.mean()) * win)
    fb = np.fft.rfft2((b - b.mean()) * win)
    cross = fb * np.conj(fa)
    cross /= np.maximum(np.abs(cross), 1e-9)
    r = np.fft.irfft2(cross, s=a.shape)
    iy, ix = np.unravel_index(int(np.argmax(r)), r.shape)
    h, w = r.shape

    def sub(c, m, n) -> float:
        y0, y1, y2 = m, c, n
        d = y0 - 2 * y1 + y2
        return 0.0 if abs(d) < 1e-12 else 0.5 * (y0 - y2) / d

    dx = ix + sub(r[iy, ix], r[iy, (ix - 1) % w], r[iy, (ix + 1) % w])
    dy = iy + sub(r[iy, ix], r[(iy - 1) % h, ix], r[(iy + 1) % h, ix])
    if dx > w / 2:
        dx -= w
    if dy > h / 2:
        dy -= h
    conf = float(r[iy, ix] / (np.abs(r).mean() + 1e-9))
    return float(dx), float(dy), conf


def _strips(h: int, w: int) -> list[tuple[slice, slice]]:
    top = (slice(0, max(16, int(h * 0.16))), slice(0, w))
    side_rows = slice(int(h * 0.2), int(h * 0.8))
    sw = max(16, int(w * 0.2))
    return [top, (side_rows, slice(0, sw)), (side_rows, slice(w - sw, w))]


def _hist(frame: np.ndarray, luma: np.ndarray) -> np.ndarray:
    """A small joint signature: 16 luma bins and 8 bins of each chroma difference, normalised."""
    r, g, b = frame[..., 0], frame[..., 1], frame[..., 2]
    hl = np.histogram(luma, 16, (0, 1))[0]
    hc1 = np.histogram(r - g, 8, (-0.5, 0.5))[0]
    hc2 = np.histogram(b - g, 8, (-0.5, 0.5))[0]
    v = np.concatenate([hl, hc1, hc2]).astype(np.float32)
    return v / max(v.sum(), 1.0)


def camera_shift(est: list[tuple[float, float, float]]) -> tuple[float, float, float]:
    """The camera's move from the strips' estimates: the median of the largest group of confident strips that agree
    within STRIP_AGREE px, when that group has at least two strips; otherwise no readable move (confidence 0)."""
    good = [e for e in est if e[2] >= STRIP_CONF]
    best: list = []
    for a in good:
        grp = [b for b in good if abs(b[0] - a[0]) <= STRIP_AGREE and abs(b[1] - a[1]) <= STRIP_AGREE]
        if len(grp) > len(best):
            best = grp
    if len(best) < 2:
        return 0.0, 0.0, 0.0
    return (float(np.median([e[0] for e in best])), float(np.median([e[1] for e in best])),
            float(min(e[2] for e in best)))


def face_luma(frame: np.ndarray, box) -> float | None:
    """Mean luma of the inner part of a face box (cx, cy, w, h as shares), or None when the box is off the frame."""
    if not box:
        return None
    h, w = frame.shape[:2]
    cx, cy, bw, bh = box
    x0, x1 = int((cx - bw * FACE_INNER / 2) * w), int((cx + bw * FACE_INNER / 2) * w)
    y0, y1 = int((cy - bh * FACE_INNER / 2) * h), int((cy + bh * FACE_INNER / 2) * h)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
    if x1 - x0 < 4 or y1 - y0 < 4:
        return None
    return float((frame[y0:y1, x0:x1] @ np.array([0.2126, 0.7152, 0.0722], np.float32)).mean())


def colour_stats(frame: np.ndarray, face=None) -> dict:
    """Colour numbers of one frame (RGB floats 0-1); `face` (cx, cy, w, h shares) adds the face's own exposure."""
    px = frame.reshape(-1, 3)
    luma = px @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    mx, mn = px.max(1), px.min(1)
    sat = np.where(mx > 1e-4, (mx - mn) / np.maximum(mx, 1e-4), 0.0)
    p1, p50, p99 = (float(v) for v in np.percentile(luma, [1, 50, 99]))
    neutral = (sat < 0.15) & (luma > 0.2) & (luma < 0.88)
    # Skin by YCbCr (a wide, light-independent box): protects faces from a correction that fights the room.
    cb = 0.5 - 0.168736 * px[:, 0] - 0.331264 * px[:, 1] + 0.5 * px[:, 2]
    cr = 0.5 + 0.5 * px[:, 0] - 0.418688 * px[:, 1] - 0.081312 * px[:, 2]
    skin = (cb > 77 / 255) & (cb < 127 / 255) & (cr > 133 / 255) & (cr < 173 / 255) & (luma > 0.15)
    out = {"p1": p1, "p50": p50, "p99": p99, "std": float(luma.std()), "sat": float(sat.mean()),
           "rgb": [float(v) for v in px.mean(0)], "clip_hi": float((luma > 0.985).mean()),
           "clip_lo": float((luma < 0.015).mean()), "neutral_share": float(neutral.mean()),
           "neutral_rgb": [float(v) for v in px[neutral].mean(0)] if neutral.sum() > 50 else None,
           "skin_share": float(skin.mean()),
           "skin_rgb": [float(v) for v in px[skin].mean(0)] if skin.sum() > 50 else None,
           "face_luma": face_luma(frame, face)}
    return out


def _gauss_smooth(x: np.ndarray, sigma: float) -> np.ndarray:
    if len(x) < 3 or sigma <= 0:
        return x.copy()
    r = int(max(1, round(sigma * 3)))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    pad = np.pad(x, r, mode="reflect", reflect_type="odd") if len(x) > r else np.pad(x, r, mode="edge")  # odd: a pan stays a pan at the ends
    return np.convolve(pad, k, mode="valid")


def _sig_dist(a, b) -> float:
    return float(0.5 * np.abs(np.asarray(a) - np.asarray(b)).sum())


def clean_cuts(cands: list[int], d, lumas, thresh: float, fps: float = FPS, hists=None) -> list[int]:
    """Candidate cuts without flashes and without cuts too close together.

    A flash: a jump at i and a jump back at j (within FLASH_S) where the frame after the flash matches the frame
    before it (the histograms when given, else the mean luma within 0.02): both jumps are dropped. Of two cuts closer
    than SCENE_MIN_S the stronger stays (a cut is one frame; a second one 10 frames later is noise or a flash)."""
    cands = sorted(cands)
    flash = set()
    k = int(round(FLASH_S * fps))
    for a in cands:
        if a in flash:
            continue
        for b in cands:
            if a < b <= a + k and b not in flash:
                if hists is not None and a - 1 >= 0 and b < len(hists):
                    back = _sig_dist(hists[a - 1], hists[b]) < thresh * FLASH_MATCH
                else:
                    back = a - 1 >= 0 and b < len(lumas) and abs(float(lumas[b]) - float(lumas[a - 1])) < 0.02
                if back:
                    flash.update((a, b))
                    break
    kept: list[int] = []
    min_gap = int(round(SCENE_MIN_S * fps))
    for c in (c for c in cands if c not in flash):
        if kept and c - kept[-1] < min_gap:
            if float(d[c]) > float(d[kept[-1]]):
                kept[-1] = c
            continue
        kept.append(c)
    return kept


def scenes_from(diffs: list[float], lumas: list[float], fps: float = FPS, hists=None) -> list[dict]:
    """Cuts (a histogram jump, flashes left out) and lighting sections (a sustained luma change inside one shot), as
    [{start, end, kind}] in seconds; kind is "start", "cut" or "light" for what opened the section."""
    n = len(lumas)
    if n == 0:
        return []
    d = np.asarray(diffs, np.float32)
    med = float(np.median(d)) if len(d) else 0.0
    mad = float(np.median(np.abs(d - med))) if len(d) else 0.0
    thresh = max(SCENE_MIN_DIFF, med + SCENE_MAD_K * max(mad, 1e-3))
    cuts = clean_cuts([i for i in range(1, n) if d[i] > thresh], d, lumas, thresh, fps, hists)
    bounds = [0, *cuts, n]
    out = []
    lum = _gauss_smooth(np.asarray(lumas, np.float32), fps * 0.5)
    min_len = int(LIGHT_MIN_S * fps)
    for a, b in zip(bounds, bounds[1:]):
        starts = [a]
        ref = float(lum[a:a + max(1, min(min_len, b - a))].mean())
        for i in range(a + min_len, b - min_len):
            if abs(float(lum[i]) - ref) > LIGHT_SHIFT and i - starts[-1] >= min_len:
                starts.append(i)
                ref = float(lum[i:i + min_len].mean())
        for j, s in enumerate(starts):
            e = starts[j + 1] if j + 1 < len(starts) else b
            kind = ("start" if s == 0 else "cut") if j == 0 else "light"
            out.append({"start": round(s / fps, 3), "end": round(e / fps, 3), "kind": kind})
    return out


def shake_from(shifts: list[tuple[float, float, float]], cuts: list[int], width: int, height: int,
               fps: float = FPS) -> dict:
    """The shake left after the intended motion is removed, per frame, as shares of the frame; the trajectory restarts at
    each cut. Returns {"rms", "p95", "dx", "dy"} (dx/dy: the correction to apply, frame by frame)."""
    n = len(shifts)
    if n < 3:
        return {"rms": 0.0, "p95": 0.0, "dx": [], "dy": []}
    dx = np.array([s[0] for s in shifts], np.float64)
    dy = np.array([s[1] for s in shifts], np.float64)
    conf = np.array([s[2] for s in shifts], np.float64)
    dx[conf < STRIP_CONF] = 0.0   # a flat wall, or strips that disagree, read no motion: trust no shift there
    dy[conf < STRIP_CONF] = 0.0
    corr_x, corr_y = np.zeros(n), np.zeros(n)
    bounds = [0, *sorted(c for c in cuts if 0 < c < n), n]
    for a, b in zip(bounds, bounds[1:]):
        tx, ty = np.cumsum(dx[a:b]), np.cumsum(dy[a:b])
        sx, sy = _gauss_smooth(tx, SMOOTH_S * fps), _gauss_smooth(ty, SMOOTH_S * fps)
        corr_x[a:b], corr_y[a:b] = sx - tx, sy - ty
    jit = np.hypot(corr_x / width, corr_y / width)
    return {"rms": round(float(np.sqrt((jit ** 2).mean())), 5), "p95": round(float(np.percentile(jit, 95)), 5),
            "dx": [round(float(v / width), 5) for v in corr_x], "dy": [round(float(v / height), 5) for v in corr_y]}


def _summarise(stats: list[dict]) -> dict:
    """Median of the colour numbers over a stretch (vectors element-wise; missing evidence skipped)."""
    if not stats:
        return {}
    out = {}
    for k in ("p1", "p50", "p99", "std", "sat", "clip_hi", "clip_lo", "neutral_share", "skin_share"):
        out[k] = round(float(np.median([s[k] for s in stats])), 4)
    faces = [s["face_luma"] for s in stats if s.get("face_luma") is not None]
    out["face_luma"] = round(float(np.median(faces)), 4) if len(faces) >= max(2, len(stats) // 3) else None
    for k in ("rgb", "neutral_rgb", "skin_rgb"):
        vals = [s[k] for s in stats if s.get(k)]
        out[k] = [round(float(v), 4) for v in np.median(np.array(vals), axis=0)] if len(vals) >= max(2, len(stats) // 4) else None
    out["frames"] = len(stats)
    return out


def face_track(face_info: dict | None):
    """t -> (cx, cy, w, h) of the biggest face at the nearest sample within 0.5 s (analysis/faces.json, one take)."""
    pts = []
    for smp in (face_info or {}).get("samples") or []:
        fs = [f for f in smp.get("faces") or [] if all(k in f for k in ("cx", "cy", "w", "h"))]
        if fs:
            f = max(fs, key=lambda f: f["w"] * f["h"])
            pts.append((float(smp.get("t", 0.0)), (f["cx"], f["cy"], f["w"], f["h"])))
    if not pts:
        return lambda t: None
    ts = np.array([p[0] for p in pts])

    def at(t: float):
        i = int(np.argmin(np.abs(ts - t)))
        return pts[i][1] if abs(ts[i] - t) <= 0.5 else None

    return at


def measure_video(path: Path, width: int, height: int, ffmpeg: str = "ffmpeg", log=print, faces=None) -> dict:
    h = ANALYSIS_H
    w = max(32, int(round(h * width / max(height, 1) / 2)) * 2)
    cmd = [ffmpeg, "-v", "error", "-i", str(path), "-an", "-vf", f"fps={FPS},scale={w}:{h}:flags=area",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    size = w * h * 3
    strips = _strips(h, w)
    wins = [_hann2(sl[0].stop - sl[0].start, sl[1].stop - sl[1].start) for sl in strips]
    prev_l = prev_h = None
    diffs, lumas, shifts, colour, hists = [], [], [], [], []
    face_at = faces or (lambda t: None)
    i = 0
    try:
        while True:
            buf = proc.stdout.read(size) if proc.stdout else b""
            if len(buf) < size:
                break
            f = np.frombuffer(buf, np.uint8).reshape(h, w, 3).astype(np.float32) / 255.0
            luma = f @ np.array([0.2126, 0.7152, 0.0722], np.float32)
            hist = _hist(f, luma)
            lumas.append(float(luma.mean()))
            diffs.append(0.0 if prev_h is None else float(0.5 * np.abs(hist - prev_h).sum()))
            hists.append(hist)
            if prev_l is None:
                shifts.append((0.0, 0.0, 0.0))
            else:
                shifts.append(camera_shift([phase_shift(prev_l[sl], luma[sl], wn) for sl, wn in zip(strips, wins)]))
            if i % COLOUR_EVERY == 0:
                colour.append((i, colour_stats(f, face_at(i / FPS))))
            prev_l, prev_h = luma, hist
            i += 1
    finally:
        if proc.stdout:
            proc.stdout.close()
        proc.wait()
    if proc.returncode not in (0, None) and i == 0:
        raise RuntimeError(f"ffmpeg could not decode the picture of {path.name} (exit {proc.returncode})")
    scenes = scenes_from(diffs, lumas, hists=hists)
    cuts = [int(round(s["start"] * FPS)) for s in scenes if s["kind"] == "cut"]
    for s in scenes:
        a, b = int(s["start"] * FPS), int(s["end"] * FPS)
        s["colour"] = _summarise([c for k, c in colour if a <= k < b])
    shake = shake_from(shifts, cuts, w, h)
    return {"frames": i, "analysis_size": [w, h], "scenes": scenes, "shake": shake,
            "colour": _summarise([c for _, c in colour])}


# ---- sound -------------------------------------------------------------------------------------------------------

def _db(x: float) -> float:
    return 20 * math.log10(max(x, 1e-9))


def audio_stats(y: np.ndarray, rate: int, speech: list[tuple[float, float]] | None = None) -> dict:
    """Speech level, spread, floor, peaks, clipping and the speech spectrum in bands, from mono samples."""
    if len(y) < rate // 2:
        return {"seconds": round(len(y) / rate, 2), "empty": True}
    hop = int(rate * 0.02)
    n = len(y) // hop
    frames = y[: n * hop].reshape(n, hop)
    rms = np.sqrt((frames.astype(np.float64) ** 2).mean(1) + 1e-12)
    db = 20 * np.log10(rms + 1e-12)
    t = np.arange(n) * 0.02
    if speech:
        mask = np.zeros(n, bool)
        for a, b in speech:
            mask |= (t >= a) & (t < b)
    else:
        mask = db > np.percentile(db, 40)
    active = mask & (db > np.percentile(db, 5) + 6)
    sp = db[active] if active.sum() > 20 else db[mask] if mask.sum() > 20 else db
    quiet = db[~mask] if (~mask).sum() > 20 else db
    peak = float(np.abs(y).max())
    hard = np.abs(y) >= 0.989
    runs = 0
    if hard.any():
        edges = np.diff(np.concatenate([[0], hard.astype(np.int8), [0]]))
        starts, ends = np.where(edges == 1)[0], np.where(edges == -1)[0]
        runs = int(((ends - starts) >= 3).sum())
    # Speech spectrum: Welch-style average over up to 400 windows of 4096 samples inside speech.
    nfft = 4096
    idx = np.where(active)[0]
    if len(idx):
        picks = idx[np.linspace(0, len(idx) - 1, min(400, len(idx))).astype(int)]
        spec = np.zeros(nfft // 2 + 1)
        win = np.hanning(nfft)
        used = 0
        for k in picks:
            a = int(k * hop)
            seg = y[a:a + nfft]
            if len(seg) < nfft:
                continue
            spec += np.abs(np.fft.rfft(seg * win)) ** 2
            used += 1
        freqs = np.fft.rfftfreq(nfft, 1 / rate)
        bands = {}
        total = spec.sum() + 1e-12
        for name, (lo, hi) in BANDS.items():
            e = spec[(freqs >= lo) & (freqs < min(hi, rate / 2))].sum()
            bands[name] = round(10 * math.log10(e / total + 1e-12), 2)
        top = freqs[np.where(np.cumsum(spec) / total >= 0.995)[0][0]] if used else rate / 2
    else:
        bands, top = {}, rate / 2
    return {
        "seconds": round(len(y) / rate, 2),
        "speech_db": round(float(np.median(sp)), 2),
        "speech_p10_db": round(float(np.percentile(sp, 10)), 2),
        "speech_p90_db": round(float(np.percentile(sp, 90)), 2),
        "floor_db": round(float(np.percentile(quiet, 10)), 2),
        "peak_db": round(_db(peak), 2),
        "clipped_runs": runs,
        "clipped_per_min": round(runs / max(len(y) / rate / 60, 1e-6), 2),
        "dc": round(float(y.mean()), 5),
        "bands_db": bands,
        "bandwidth_hz": int(top),
    }


def measure_audio(path: Path, speech: list | None = None, ffmpeg: str = "ffmpeg") -> dict:
    cmd = [ffmpeg, "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(AUDIO_RATE), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    y = np.frombuffer(raw, np.float32)
    if not len(y):
        return {"empty": True, "seconds": 0.0}
    return audio_stats(y, AUDIO_RATE, [tuple(r) for r in speech] if speech else None)


# ---- the project -------------------------------------------------------------------------------------------------

def measure(project, force: bool = False, log=print) -> Path:
    """Measure every take of the project (cached per take) into analysis/enhance.json."""
    from reels.ff import tool

    out_path = project.analysis / "enhance.json"
    old = project.read_json(out_path) if out_path.exists() else {}
    probes = project.read_json(project.analysis / "probe.json")
    diag_p = project.analysis / "diagnostics.json"
    diag = (project.read_json(diag_p).get("sources") or {}) if diag_p.exists() else {}
    faces_p = project.analysis / "faces.json"
    faces = project.read_json(faces_p) if faces_p.exists() else {}
    ffmpeg = tool("ffmpeg")
    key = settings_key()
    same = old.get("version") == VERSION and old.get("settings") == key
    if old and not same and not force:
        log("enhance: the measuring changed since the last run: every take is measured again")
    takes = {}
    for name, p in probes.items():
        src = project.raw / name
        if not src.exists():
            continue
        stamp = content_stamp(src)
        prev = (old.get("takes") or {}).get(name)
        if prev and not force and same and prev.get("stamp") == stamp and not prev.get("error"):
            takes[name] = prev
            continue
        log(f"enhance: measuring {name} (picture, then sound)")
        try:
            video = measure_video(src, int(p["width"]), int(p["height"]), ffmpeg, log,
                                  face_track(faces.get(name) if isinstance(faces, dict) else None))
            audio = measure_audio(src, (diag.get(name) or {}).get("speech_regions"), ffmpeg) if p.get("audio_codec") else {"empty": True}
            audio["music_bed"] = bool((diag.get(name) or {}).get("music_bed"))
            takes[name] = {"stamp": stamp, "video": video, "audio": audio}
        except Exception as exc:                       # one bad take never stops the others
            log(f"enhance: could not measure {name}: {exc} (it gets no treatment; the others are measured)")
            takes[name] = {"stamp": stamp, "error": f"{type(exc).__name__}: {exc}"}
    doc = {"version": VERSION, "settings": key, "takes": takes}
    project.write_json(out_path, doc)
    return out_path


def load(project) -> dict | None:
    p = project.analysis / "enhance.json"
    return project.read_json(p) if p.exists() else None
