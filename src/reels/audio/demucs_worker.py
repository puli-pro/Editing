"""Demucs voice / music separation for one take, run as its own process in an isolated environment.

Never imported by reels: `reels.audio.separate` starts it with `uv run --isolated --no-project --with demucs==...
--with torch==...`, so PyTorch never enters the reels environment (faster-whisper, MediaPipe) and the editing pipeline
never depends on it. Standard library + numpy + torch + demucs only.

Input: the take's audio as 44.1 kHz stereo 16-bit WAV, starting at the take's time zero (the caller pads the start
so sample 0 is the video's t = 0). Output in --out: voice.wav and music.wav (32-bit float, 44.1 kHz stereo, exactly
as many samples as the input) and one JSON line on stdout: device, seconds, memory, quality and sync measurements.

Device: CUDA when torch sees a GPU with at least MIN_FREE_MIB free (6 GB card: Whisper or RVM may hold it), otherwise
the CPU; a CUDA out-of-memory error retries once on the CPU, so a busy GPU slows the step down instead of failing it.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import struct
import subprocess
import sys
import time
import wave

MIN_FREE_MIB = int(os.environ.get("REELS_MIN_FREE_MIB", "2500"))
SR = 44100


def read_wav(path: str):
    import numpy as np

    with wave.open(path, "rb") as w:
        if w.getsampwidth() != 2 or w.getframerate() != SR:
            raise ValueError(f"{path}: expected 16-bit {SR} Hz, got {8 * w.getsampwidth()}-bit {w.getframerate()} Hz")
        ch = w.getnchannels()
        data = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype("float32") / 32768.0
    data = data.reshape(-1, ch).T
    return data if ch == 2 else np.repeat(data[:1], 2, axis=0)


def write_wav_f32(path: str, data) -> None:
    """IEEE float WAV (format 3): no clipping of separation overshoot, exact sample count."""
    import numpy as np

    inter = np.ascontiguousarray(data.T.astype("<f4"))
    raw = inter.tobytes()
    ch = data.shape[0]
    fmt = struct.pack("<HHIIHH", 3, ch, SR, SR * ch * 4, ch * 4, 32)
    with open(path, "wb") as f:
        f.write(b"RIFF" + struct.pack("<I", 4 + 8 + len(fmt) + 8 + len(raw)) + b"WAVE")
        f.write(b"fmt " + struct.pack("<I", len(fmt)) + fmt)
        f.write(b"data" + struct.pack("<I", len(raw)) + raw)


def gpu_free_mib() -> int | None:
    smi = shutil.which("nvidia-smi")
    if not smi:
        return None
    try:
        out = subprocess.run([smi, "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=15).stdout.strip().splitlines()
        used, total = (int(x) for x in out[0].split(","))
        return total - used
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None


def choose_device(asked: str) -> tuple[str, str]:
    import torch

    if asked == "cpu":
        return "cpu", "asked for the CPU"
    if not torch.cuda.is_available():
        why = "this PyTorch build has no CUDA" if asked == "auto" else "CUDA was asked for but PyTorch sees no GPU"
        return "cpu", why
    free = gpu_free_mib()
    if free is not None and free < MIN_FREE_MIB and asked == "auto":
        return "cpu", f"the GPU has {free} MiB free, under {MIN_FREE_MIB} (another GPU step is running)"
    return "cuda", f"{torch.cuda.get_device_name(0)}, {free if free is not None else '?'} MiB free"


def separate(model, mix, device: str, segment: float | None):
    import torch
    from demucs.apply import apply_model

    ref = mix.mean(0)
    mean, std = ref.mean(), ref.std() + 1e-8
    with torch.no_grad():
        out = apply_model(model, ((mix - mean) / std)[None], device=device, split=True, overlap=0.25, shifts=0,
                          progress=False, segment=segment)[0]
    return out * std + mean


def db(x: float) -> float:
    import math

    return round(10 * math.log10(max(x, 1e-12)), 1)


def power(a, regions, sr=SR):
    import numpy as np

    if not regions:
        return float("nan")
    parts = [a[:, int(s * sr):int(e * sr)] for s, e in regions if e > s]
    parts = [p for p in parts if p.size]
    return float(np.mean(np.concatenate(parts, axis=1) ** 2)) if parts else float("nan")


def gaps_of(regions, total):
    out, t = [], 0.0
    for s, e in sorted(regions):
        if s - t > 0.25:
            out.append((t + 0.05, s - 0.05))
        t = max(t, e)
    if total - t > 0.25:
        out.append((t + 0.05, total))
    return out


def quality(mix, voice, music, speech) -> dict:
    """Measured without a reference track: how complete the split is, how much music stays in the voice, how much
    voice is left in the music, and the music-under-voice level before and after (what ducking can work with)."""
    import numpy as np

    total = mix.shape[1] / SR
    gaps = gaps_of(speech, total)
    resid = mix - (voice + music)
    q = {"reconstruction_snr_db": db(float(np.mean(mix ** 2)) / max(float(np.mean(resid ** 2)), 1e-12)),
         "speech_s": round(sum(e - s for s, e in speech), 2), "gap_s": round(sum(e - s for s, e in gaps), 2)}
    if speech:
        q["voice_db_in_speech"] = db(power(voice, speech))
        q["music_db_under_speech"] = db(power(music, speech))
        q["voice_over_music_db"] = round(q["voice_db_in_speech"] - q["music_db_under_speech"], 1)
    if gaps:
        # In the pauses only music should remain: voice-stem energy there is music (or breath) leaking into the voice.
        q["voice_db_in_pauses"] = db(power(voice, gaps))
        q["music_db_in_pauses"] = db(power(music, gaps))
        q["voice_leak_in_pauses_db"] = round(q["voice_db_in_pauses"] - q["music_db_in_pauses"], 1)
    return q


def sync_check(ffmpeg: str, source: str, mix_sum, windows=(0.25, 0.5, 0.75), span=3.0) -> list[dict]:
    """Decode a few windows of the original video's audio straight from the take and cross-correlate them with
    voice + music: the lag must be 0 samples, or the stems would drift against the picture."""
    import numpy as np

    total = mix_sum.shape[1] / SR
    out = []
    for frac in windows:
        t = max(0.0, min(total - span - 0.2, total * frac))
        if t <= 0:
            continue
        raw = subprocess.run([ffmpeg, "-v", "error", "-ss", f"{t:.3f}", "-t", f"{span:.3f}", "-i", source, "-vn",
                              "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
        ref = np.frombuffer(raw, dtype="<f4")
        a, b = int(t * SR), int((t + span) * SR)
        got = mix_sum[:, a:b].mean(0)
        n = min(len(ref), len(got))
        if n < SR:
            continue
        ref, got = ref[:n] - ref[:n].mean(), got[:n] - got[:n].mean()
        size = 1 << (2 * n - 1).bit_length()
        cc = np.fft.irfft(np.fft.rfft(ref, size) * np.conj(np.fft.rfft(got, size)), size)
        lim = int(0.2 * SR)
        lags = np.concatenate([cc[:lim], cc[-lim:]])
        k = int(np.argmax(lags))
        lag = k if k < lim else k - 2 * lim
        corr = float(np.max(lags) / (np.linalg.norm(ref) * np.linalg.norm(got) + 1e-9))
        out.append({"at_s": round(t, 2), "lag_samples": lag, "lag_ms": round(1000 * lag / SR, 2), "corr": round(corr, 3)})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="htdemucs")
    ap.add_argument("--device", default="auto", choices=("auto", "cpu", "cuda"))
    ap.add_argument("--segment", type=float, default=None)
    ap.add_argument("--speech", default=None, help="JSON file: [[start, end], ...] speech regions in seconds")
    ap.add_argument("--source", default=None, help="the original take, for the sync check")
    ap.add_argument("--ffmpeg", default="ffmpeg")
    a = ap.parse_args()
    report: dict = {"ok": False, "model": a.model}
    try:
        import numpy as np
        import torch

        import demucs
        from demucs.pretrained import get_model

        report["versions"] = {"demucs": getattr(demucs, "__version__", "?"), "torch": torch.__version__,
                              "cuda": torch.version.cuda}
        device, why = choose_device(a.device)
        report["device"], report["device_reason"] = device, why
        mix_np = read_wav(a.input)
        report["input_s"] = round(mix_np.shape[1] / SR, 3)
        t_load = time.perf_counter()
        model = get_model(a.model)
        model.eval()
        report["model_load_s"] = round(time.perf_counter() - t_load, 1)
        mix = torch.from_numpy(mix_np)
        if device == "cuda":
            torch.cuda.reset_peak_memory_stats()
        t0 = time.perf_counter()
        try:
            out = separate(model, mix, device, a.segment)
        except torch.cuda.OutOfMemoryError:
            torch.cuda.empty_cache()
            report["fallback"] = "CUDA ran out of memory: separated on the CPU instead"
            device = report["device"] = "cpu"
            t0 = time.perf_counter()
            out = separate(model, mix, "cpu", a.segment)
        report["seconds"] = round(time.perf_counter() - t0, 1)
        report["realtime_factor"] = round(report["seconds"] / max(report["input_s"], 1e-6), 3)
        if device == "cuda":
            report["vram_peak_mib"] = round(torch.cuda.max_memory_allocated() / 2 ** 20)
        sources = list(model.sources)
        vi = sources.index("vocals")
        voice = out[vi].cpu().numpy()
        music = (out.sum(0) - out[vi]).cpu().numpy()        # drums + bass + other: everything that is not the voice
        n = mix_np.shape[1]
        voice, music = voice[:, :n], music[:, :n]
        report["samples"] = {"input": n, "voice": voice.shape[1], "music": music.shape[1]}
        os.makedirs(a.out, exist_ok=True)
        write_wav_f32(os.path.join(a.out, "voice.wav"), voice)
        write_wav_f32(os.path.join(a.out, "music.wav"), music)
        speech = json.load(open(a.speech, encoding="utf-8")) if a.speech else []
        report["quality"] = quality(mix_np, voice, music, speech)
        if a.source:
            report["sync"] = sync_check(a.ffmpeg, a.source, voice + music)
        try:
            import psutil

            mi = psutil.Process().memory_info()
            report["ram_peak_mib"] = round(getattr(mi, "peak_wset", mi.rss) / 2 ** 20)
        except ImportError:
            pass
        report["ok"] = True
    except Exception as exc:  # noqa: BLE001 - the caller gets the reason and keeps the original audio
        report["error"] = f"{type(exc).__name__}: {exc}"[:600]
    print(json.dumps(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
