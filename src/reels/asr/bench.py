"""`reels asr bench`: measure an engine on this machine (Phase 0).

Records model load time, transcription time, real-time factor and peak GPU memory, then
writes the result and the transcript to .cache/bench/ so engines can be compared side by side.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path

from reels.asr import registry
from reels.paths import find_repo_root


class VramSampler:
    """Polls nvidia-smi for used memory; reports the peak above the starting level."""

    def __init__(self, interval: float = 0.25):
        self.interval = interval
        self.smi = shutil.which("nvidia-smi")
        self.baseline: int | None = None
        self.peak: int | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def _read(self) -> int | None:
        if not self.smi:
            return None
        try:
            out = subprocess.run([self.smi, "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                                 capture_output=True, text=True, timeout=5).stdout
            return int(out.strip().splitlines()[0])
        except (subprocess.SubprocessError, ValueError, IndexError):
            return None

    def _loop(self) -> None:
        while not self._stop.is_set():
            used = self._read()
            if used is not None:
                self.peak = used if self.peak is None else max(self.peak, used)
            self._stop.wait(self.interval)

    def __enter__(self) -> "VramSampler":
        self.baseline = self._read()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join()

    @property
    def peak_above_baseline_mib(self) -> int | None:
        if self.baseline is None or self.peak is None:
            return None
        return self.peak - self.baseline


def audio_duration(path: Path) -> float | None:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return None
    out = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True).stdout.strip()
    try:
        return float(out)
    except ValueError:
        return None


def run_bench(audio: Path, engine_name: str, language: str | None, **engine_kwargs) -> dict:
    engine = registry.create(engine_name, **engine_kwargs)
    duration = audio_duration(audio)

    with VramSampler() as vram:
        t0 = time.perf_counter()
        engine.load()
        t1 = time.perf_counter()
        transcript = engine.transcribe(audio, language)
        t2 = time.perf_counter()
    engine.unload()

    load_s, transcribe_s = t1 - t0, t2 - t1
    duration = duration or transcript.duration
    result = {
        "when": datetime.now().isoformat(timespec="seconds"),
        "audio": str(audio),
        "audio_seconds": round(duration, 2),
        "engine": transcript.engine,
        "model": transcript.model,
        "settings": transcript.meta,
        "language_detected": transcript.language,
        "load_seconds": round(load_s, 2),
        "transcribe_seconds": round(transcribe_s, 2),
        "real_time_factor": round(transcribe_s / duration, 3) if duration else None,
        "peak_vram_mib_above_baseline": vram.peak_above_baseline_mib,
        "words": len(transcript.words),
        "word_timestamps": transcript.word_timestamps,
    }

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    device = transcript.meta.get("device", "na")
    if transcript.meta.get("mode", "").startswith("batched"):
        device += "-batched"
    out_dir = find_repo_root() / ".cache" / "bench" / f"{stamp}-{engine_name}-{transcript.model.replace('/', '_')}-{device}"
    out_dir.mkdir(parents=True, exist_ok=True)
    transcript.write(out_dir / "words.json")
    (out_dir / "transcript.txt").write_text(transcript.text + "\n", encoding="utf-8")
    (out_dir / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    result["output_dir"] = str(out_dir)
    return result
