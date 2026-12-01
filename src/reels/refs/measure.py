"""`reels refs analyze <ref-id>`: measure a reference reel. No tokens: FFmpeg and arithmetic.

Writes refs/<id>/measured.json with what can be measured honestly; anything judged (transition style,
typography, grade) is left to the technique card, where it carries a confidence.

cuts        FFmpeg scene score > CUT_SCORE between consecutive frames (hard cuts; dissolves and cuts
            between equally bright shots are missed: found with yellow -> white in the unit test)
pacing      shot lengths, cuts in the first 3 s, cuts per 10 s
loudness    integrated LUFS (ebur128)
tempo       BPM from the onset envelope's autocorrelation, with a confidence; share of cuts on the beat
palette     5 colours (k-means on 12 sampled frames) with their shares
captions    the rows of the frame where text-like edges keep changing (caption region guess)
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import numpy as np

from reels.ff import ffprobe_json, run, tool
from reels.paths import find_repo_root

VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".mkv", ".webm"}
CUT_SCORE = 0.30          # scene change score; 0.3 catches hard cuts on phone footage without firing on fast motion
MIN_SHOT_S = 0.25         # two "cuts" closer than this are one (flash frames, transitions)
CAPTION_MIN_CONF = 0.5   # below this the caption band is reported as not found
BEAT_TOLERANCE_S = 0.08   # a cut within this of a beat counts as on the beat


class RefError(RuntimeError):
    pass


def ref_dir(ref_id: str) -> Path:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,60}", ref_id):
        raise RefError("reference ids are short lowercase names like `tips-guy-1`")
    d = find_repo_root() / "refs" / ref_id
    if not d.is_dir():
        raise RefError(f"No folder refs/{ref_id}/. Put the reel there with a note.md saying why you picked it.")
    return d


def ref_video(d: Path) -> Path:
    vids = sorted(p for p in d.iterdir() if p.suffix.lower() in VIDEO_EXTS)
    if not vids:
        raise RefError(f"No video in {d}")
    return vids[0]


# --- cuts ------------------------------------------------------------------------------


def detect_cuts(video: Path, score: float = CUT_SCORE) -> list[float]:
    log = run([tool("ffmpeg"), "-hide_banner", "-nostats", "-i", str(video), "-an", "-vf",
               f"scale=180:-2,select='gt(scene\\,{score})',showinfo", "-f", "null", "-"])
    times = [float(t) for t in re.findall(r"pts_time:([\d.]+)", log)]
    out: list[float] = []
    for t in times:
        if not out or t - out[-1] >= MIN_SHOT_S:
            out.append(round(t, 3))
    return out


def pacing(cuts: list[float], duration: float) -> dict:
    bounds = [0.0, *cuts, duration]
    shots = [b - a for a, b in zip(bounds, bounds[1:]) if b - a > 0]
    return {
        "cuts": len(cuts),
        "shot_mean_s": round(float(np.mean(shots)), 2) if shots else None,
        "shot_median_s": round(float(np.median(shots)), 2) if shots else None,
        "shot_min_s": round(min(shots), 2) if shots else None,
        "shot_max_s": round(max(shots), 2) if shots else None,
        "cuts_first_3s": sum(1 for c in cuts if c < 3.0),
        "cuts_per_10s": round(len(cuts) / duration * 10, 2) if duration else None,
    }


# --- audio -----------------------------------------------------------------------------


def loudness(video: Path) -> float | None:
    try:
        log = run([tool("ffmpeg"), "-hide_banner", "-nostats", "-i", str(video), "-vn", "-af", "ebur128", "-f", "null", "-"])
    except Exception:
        return None
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", log)
    return float(m[-1]) if m else None


def audio_samples(video: Path, rate: int = 11025) -> np.ndarray | None:
    out = subprocess.run([tool("ffmpeg"), "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", str(rate),
                          "-f", "s16le", "-"], capture_output=True)
    if out.returncode or not out.stdout:
        return None
    return np.frombuffer(out.stdout, dtype=np.int16).astype(np.float32) / 32768


def tempo(samples: np.ndarray | None, rate: int = 11025) -> dict:
    """BPM from the autocorrelation of the onset envelope (rises in short-time energy).

    Speech has no steady beat: the confidence (peak height over the mean) stays low, and the card
    should then say "no clear beat" rather than trust the number.
    """
    if samples is None or len(samples) < rate * 4:
        return {"bpm": None, "confidence": 0.0, "beats": []}
    hop = 256
    frames = len(samples) // hop
    energy = np.sqrt((samples[: frames * hop].reshape(frames, hop) ** 2).mean(axis=1))
    onset = np.maximum(np.diff(np.log(energy + 1e-4)), 0)
    onset -= onset.mean()
    fps = rate / hop
    ac = np.correlate(onset, onset, mode="full")[len(onset) - 1:]
    lo, hi = int(fps * 60 / 180), int(fps * 60 / 60)          # 60-180 BPM
    if hi >= len(ac) or lo < 1:
        return {"bpm": None, "confidence": 0.0, "beats": []}
    lag = lo + int(np.argmax(ac[lo:hi]))
    conf = float(ac[lag] / (np.mean(np.abs(ac[lo:hi])) + 1e-9))
    bpm = 60 * fps / lag
    period = lag / fps
    # Beat phase: the offset whose comb sums the most onset energy.
    phases = [(float(onset[int(p)::lag].sum()), p / fps) for p in range(lag)]
    phase = max(phases)[1] if phases else 0.0
    beats = list(np.arange(phase, len(samples) / rate, period).round(3))
    return {"bpm": round(bpm, 1), "confidence": round(conf, 2), "beats": beats}


def cuts_on_beat(cuts: list[float], beats: list[float]) -> float | None:
    if not cuts or not beats:
        return None
    b = np.array(beats)
    return round(sum(1 for c in cuts if np.min(np.abs(b - c)) <= BEAT_TOLERANCE_S) / len(cuts), 2)


# --- picture ---------------------------------------------------------------------------


def sample_frames(video: Path, duration: float, n: int, w: int, h: int) -> np.ndarray:
    """n RGB frames, evenly spread, as an array (n, h, w, 3)."""
    frames = []
    for k in range(n):
        t = duration * (k + 0.5) / n
        out = subprocess.run([tool("ffmpeg"), "-v", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1",
                              "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
        if out.returncode == 0 and len(out.stdout) >= w * h * 3:
            frames.append(np.frombuffer(out.stdout[: w * h * 3], dtype=np.uint8).reshape(h, w, 3))
    return np.array(frames)


def palette(frames: np.ndarray, k: int = 5, seed: int = 7) -> list[dict]:
    if not len(frames):
        return []
    px = frames.reshape(-1, 3).astype(np.float32)
    rng = np.random.default_rng(seed)
    centres = px[rng.choice(len(px), k, replace=False)]
    for _ in range(12):
        labels = np.argmin(((px[:, None, :] - centres[None]) ** 2).sum(-1), axis=1)
        centres = np.array([px[labels == i].mean(0) if np.any(labels == i) else centres[i] for i in range(k)])
    shares = np.bincount(labels, minlength=k) / len(px)
    order = np.argsort(-shares)
    return [{"hex": "#%02X%02X%02X" % tuple(int(v) for v in centres[i]), "share": round(float(shares[i]), 3)}
            for i in order]


def caption_rows(frames: np.ndarray) -> dict:
    """Where on-screen text most likely sits: rows whose fine edges are dense AND change between frames.

    Faces and backgrounds have edges too, but they persist; burned-in captions change every second or
    so. Reported as a band (top/bottom as shares of the frame height) with a rough confidence.
    """
    if len(frames) < 4:
        return {"band": None, "confidence": 0.0}
    gray = frames.mean(axis=3)
    edges = np.abs(np.diff(gray, axis=2)) > 40                     # (n, h, w-1) strong horizontal steps
    density = edges.mean(axis=2)                                    # (n, h) per row
    change = np.abs(np.diff(density, axis=0)).mean(axis=0)          # how much each row's text density varies
    score = change * density.mean(axis=0)
    if score.max() <= 0:
        return {"band": None, "confidence": 0.0}
    h = len(score)
    smooth = np.convolve(score, np.ones(5) / 5, mode="same")
    peak = int(np.argmax(smooth))
    keep = smooth >= smooth[peak] * 0.5
    top, bottom = peak, peak
    while top > 0 and keep[top - 1]:
        top -= 1
    while bottom < h - 1 and keep[bottom + 1]:
        bottom += 1
    conf = round(min(float(smooth[peak] / (smooth.mean() + 1e-9)) / 10, 1.0), 2)
    band = [round(top / h, 3), round((bottom + 1) / h, 3)]
    if conf < CAPTION_MIN_CONF:
        # The creator's caption-free clip scored 0.4 on moving hands and a lav mic: below this, say "none found".
        return {"band": None, "confidence": conf, "weak_guess": band}
    return {"band": band, "confidence": conf}


# --- soft changes and cutaways ---------------------------------------------------------

CHANGE_FPS = 6             # small grey frames, 6 a second: enough to see a 0.4 s blur-in or a 3-frame flash
CHANGE_LAG_S = 0.5         # compare each frame with the one half a second earlier: soft transitions add up
CHANGE_LEVEL = 16.0        # mean absolute difference (0-255) that counts as a visual change
CHANGE_GAP_S = 0.6         # two changes closer than this are one
CHANGE_SPREAD = 0.45       # share of the frame's cells that must change: an edit, not a gesture
CUTAWAY_DIST = 38.0        # mean colour distance from the reel's base look that marks a cutaway (card, board)


def visual_changes(video: Path, duration: float) -> dict:
    """Changes a viewer sees, hard or soft: cards blurring in, flashes, slides, screen swaps. The scene-score cut
    detector sees hard cuts only (the creator's own edit measured 1 cut and has about 20 visual changes).
    Also the cutaway share: the time spent on frames far from the reel's typical look (full cards, boards, demos)."""
    w, h = 54, 96
    out = subprocess.run([tool("ffmpeg"), "-v", "error", "-i", str(video), "-vf", f"fps={CHANGE_FPS},scale={w}:{h}",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
    n = len(out.stdout) // (w * h * 3)
    if out.returncode or n < CHANGE_FPS * 2:
        return {"changes": None, "changes_per_10s": None, "change_times": [], "cutaway_share": None}
    frames = np.frombuffer(out.stdout[: n * w * h * 3], np.uint8).reshape(n, h, w, 3).astype(np.float32)
    grey = frames.mean(axis=3)
    lag = max(1, int(CHANGE_LAG_S * CHANGE_FPS))
    # A gesture moves a part of the frame; an edit changes most of it. Count a change only when the difference is
    # spread over the frame (share of cells that changed), not when one hand sweeps through (the unedited take
    # measured 10 "changes" from gestures alone with the mean difference).
    cell = np.abs(grey[lag:] - grey[:-lag]).reshape(-1, h // 8, 8, w // 6, 6).mean(axis=(2, 4))
    spread = (cell > CHANGE_LEVEL).mean(axis=(1, 2))
    diff = np.abs(grey[lag:] - grey[:-lag]).mean(axis=(1, 2)) * (spread >= CHANGE_SPREAD)
    times = []
    for i in range(1, len(diff) - 1):
        if diff[i] >= CHANGE_LEVEL and diff[i] >= diff[i - 1] and diff[i] >= diff[i + 1]:
            t = round((i + lag) / CHANGE_FPS, 2)
            if not times or t - times[-1] >= CHANGE_GAP_S:
                times.append(t)
    # The base look is the largest cluster of frame colours (the speaker's footage); a median frame fails on reels
    # that alternate two looks (it lands between them and every frame looks "far").
    means = frames.reshape(n, -1, 3).mean(axis=1)
    rng = np.random.default_rng(5)
    centres = means[rng.choice(n, min(3, n), replace=False)]
    for _ in range(12):
        lab = np.argmin(((means[:, None] - centres[None]) ** 2).sum(-1), axis=1)
        centres = np.array([means[lab == k].mean(0) if np.any(lab == k) else centres[k] for k in range(len(centres))])
    base = centres[np.bincount(lab, minlength=len(centres)).argmax()]
    dist = np.sqrt(((means - base) ** 2).sum(axis=1))
    return {"changes": len(times), "changes_per_10s": round(len(times) / max(duration / 10, 0.1), 2),
            "change_times": times, "cutaway_share": round(float((dist > CUTAWAY_DIST).mean()), 3)}


# --- all -------------------------------------------------------------------------------


def analyze(ref_id: str) -> Path:
    d = ref_dir(ref_id)
    video = ref_video(d)
    probe = ffprobe_json(video)
    v = next(s for s in probe["streams"] if s.get("codec_type") == "video")
    duration = float(probe["format"]["duration"])
    cuts = detect_cuts(video)
    samples = audio_samples(video)
    beat = tempo(samples)
    frames = sample_frames(video, duration, 24, 108, 192)
    note = (d / "note.md").read_text(encoding="utf-8").strip() if (d / "note.md").exists() else ""
    measured = {
        "ref_id": ref_id,
        "file": video.name,
        "note": note,
        "duration_s": round(duration, 2),
        "size": [int(v["width"]), int(v["height"])],
        "cut_times": cuts,
        "pacing": pacing(cuts, duration),
        "loudness_lufs": loudness(video),
        "tempo": {"bpm": beat["bpm"], "confidence": beat["confidence"],
                  "cuts_on_beat": cuts_on_beat(cuts, beat["beats"]) if beat["confidence"] >= 3 else None},
        "palette": palette(frames),
        "visual": visual_changes(video, duration),
        "captions": caption_rows(frames),
        "method": {"cut_score": CUT_SCORE, "min_shot_s": MIN_SHOT_S,
                   "notes": "cut_times are hard cuts only; visual.changes also counts soft transitions "
                            "(blur-ins, flashes, slides); tempo confidence < 3 means no clear beat"},
    }
    out = d / "measured.json"
    out.write_text(json.dumps(measured, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out
