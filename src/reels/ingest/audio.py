"""Extract 16 kHz mono speech audio and find silences."""

from __future__ import annotations

import re
from pathlib import Path

from reels.ff import run, tool

SILENCE_NOISE_DB = -35
SILENCE_MIN_S = 0.35


def extract_speech_wav(src: Path, out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    run([tool("ffmpeg"), "-y", "-v", "error", "-i", str(src), "-map", "0:a:0", "-vn",
         "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(out)])
    return out


def detect_silences(wav: Path, offset: float = 0.0) -> list[dict]:
    """ffmpeg silencedetect, returned in the source timeline (wav time + audio offset)."""
    log = run([tool("ffmpeg"), "-hide_banner", "-nostats", "-i", str(wav), "-af",
               f"silencedetect=noise={SILENCE_NOISE_DB}dB:d={SILENCE_MIN_S}", "-f", "null", "-"])
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", log)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
    out = []
    for i, s in enumerate(starts):
        e = ends[i] if i < len(ends) else None
        out.append({"start": round(max(s, 0) + offset, 3), "end": round(e + offset, 3) if e is not None else None})
    return out
