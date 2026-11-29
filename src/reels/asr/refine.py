"""Snap word edges to the audio at pauses.

Measured against ground truth (scripts/make_tts_truth.ps1): Whisper's word starts are accurate
mid-sentence (median 50 ms) but words right after a pause start ~360 ms early: the model folds
part of the silence into the word. Those are exactly where caption cards appear and cuts land.

Fix, engine-independent: where the waveform shows silence (FFmpeg silencedetect), a word cannot
start or end inside it. A start inside a silent stretch moves to where sound begins (minus a
small lead); an end inside one moves to where sound stops (plus a small tail).
"""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import replace
from pathlib import Path

from reels.asr.base import Word

LEAD_S = 0.03      # start a little before the onset so the first consonant is not clipped
TAIL_S = 0.05
MIN_WORD_S = 0.06
LATE_WINDOW_S = 0.4  # a word starting this soon after a pause ends is pulled back to the onset


def noise_floor_db(wav: Path, frame_s: float = 0.02) -> float | None:
    """10th-percentile frame level in dBFS: the room's quiet, not digital silence."""
    import wave

    import numpy as np

    try:
        with wave.open(str(wav)) as w:
            if w.getsampwidth() != 2:
                return None
            rate, ch = w.getframerate(), w.getnchannels()
            x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    except (wave.Error, OSError):
        return None
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    n = int(rate * frame_s)
    frames = x[: len(x) // n * n].reshape(-1, n)
    if not len(frames):
        return None
    rms = np.sqrt((frames ** 2).mean(axis=1))
    levels = 20 * np.log10(np.maximum(rms, 1e-6))
    return float(np.percentile(levels, 10))


def speech_threshold_db(wav: Path) -> int:
    """Silence threshold just above the room's noise floor, kept within -60..-35 dB.

    A fixed -40 dB moved soft word onsets ~190 ms late on FLEURS (quiet consonants sit below
    -40 dB), which would clip first syllables at cuts. Floor + 15 dB follows each recording.
    """
    floor = noise_floor_db(wav)
    if floor is None:
        return -45
    return int(min(-35, max(-60, round(floor + 15))))


def silent_spans(wav: Path, noise_db: int | None = None, min_s: float = 0.2) -> list[tuple[float, float]]:
    noise_db = speech_threshold_db(wav) if noise_db is None else noise_db
    log = subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-hide_banner", "-nostats", "-i", str(wav),
                          "-af", f"silencedetect=noise={noise_db}dB:d={min_s}", "-f", "null", "-"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", log)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
    spans = list(zip([max(s, 0.0) for s in starts], ends))
    if len(starts) > len(ends):           # file ends in silence
        spans.append((max(starts[-1], 0.0), float("inf")))
    return spans


def snap_words(words: list[Word], spans: list[tuple[float, float]], offset: float = 0.0) -> tuple[list[Word], int]:
    """Return refined words and how many edges moved. `offset` maps wav time to word time."""
    spans = [(s0 + offset, s1 + offset) for s0, s1 in spans]
    out, moved = [], 0
    prev_end = float("-inf")
    for w in words:
        start, end = w.start, w.end
        for s0, s1 in spans:
            if s0 - 0.05 <= start < s1 and end > s1 + LEAD_S:          # starts inside silence
                new = max(start, s1 - LEAD_S)
                if new != start:
                    start, moved = new, moved + 1
            elif s1 < start <= s1 + LATE_WINDOW_S and prev_end <= s1:   # starts late after a pause
                start, moved = s1 - LEAD_S, moved + 1
            if s0 < end <= s1 + 0.05 and start < s0 - TAIL_S:           # ends inside silence
                new = min(end, s0 + TAIL_S)
                if new != end:
                    end, moved = new, moved + 1
        if end - start < MIN_WORD_S:                                    # never collapse a word
            start, end = w.start, w.end
        out.append(replace(w, start=round(start, 3), end=round(end, 3)))
        prev_end = end
    return out, moved
