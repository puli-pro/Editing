"""How accurate are an engine's word start times? Check them against speech onsets.

After every pause of at least `--gap` seconds, the next word must start where the audio
starts again. FFmpeg's silencedetect gives that onset (silence_end) from the waveform alone,
independent of any model. We report |first word start - onset| for every such restart.

Usage: uv run python scripts/timing_check.py <audio.wav> <run-folder> [<run-folder> ...]
"""
from __future__ import annotations

import json
import re
import shutil
import statistics
import subprocess
import sys
from pathlib import Path


def onsets(wav: Path, noise_db: int = -35, min_s: float = 0.35) -> list[float]:
    log = subprocess.run([shutil.which("ffmpeg"), "-hide_banner", "-nostats", "-i", str(wav), "-af",
                          f"silencedetect=noise={noise_db}dB:d={min_s}", "-f", "null", "-"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    return [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]


def check(wav: Path, run: Path, gap: float = 0.6, window: float = 1.0) -> dict:
    words = json.loads((run / "words.json").read_text(encoding="utf-8"))["words"]
    starts = [w["start"] for i, w in enumerate(words) if i == 0 or w["start"] - words[i - 1]["end"] >= gap]
    marks = onsets(wav)
    errors = []
    for s in starts:
        near = min(marks, key=lambda m: abs(m - s), default=None)
        if near is not None and abs(near - s) <= window:
            errors.append((s - near) * 1000)
    if not errors:
        return {"run": run.name, "restarts": 0}
    abs_err = sorted(abs(e) for e in errors)
    return {
        "run": run.name,
        "restarts": len(errors),
        "median_abs_ms": round(statistics.median(abs_err)),
        "p90_abs_ms": round(abs_err[int(0.9 * (len(abs_err) - 1))]),
        "within_100ms": f"{sum(e <= 100 for e in abs_err) / len(abs_err):.0%}",
        "mean_signed_ms": round(statistics.mean(errors)),   # + = word starts late
    }


if __name__ == "__main__":
    wav = Path(sys.argv[1])
    for run in sys.argv[2:]:
        print(json.dumps(check(wav, Path(run)), ensure_ascii=False))
