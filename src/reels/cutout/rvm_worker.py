"""RVM matte for one window, run as its own process in an isolated environment (onnxruntime-gpu + numpy only).

Never imported by reels: `reels.cutout.run` starts it with `uv run --isolated --with onnxruntime-gpu ...`, so
onnxruntime-gpu never meets faster-whisper's CPU onnxruntime and Whisper can never be loaded beside RVM.

Guardrails (docs/phases.md, Phase 7):
1. VRAM: refuse to start unless the GPU has enough free memory, and list any process holding it (e.g. Whisper).
3. Pre-roll + parity: the first `--preroll` frames only warm RVM's recurrent state and are not written; the
   worker writes exactly `--frames` matte frames or fails.

Input: a 1080x1920 clip (pre-roll + window) already cropped like the render. Output: grey matte video (FFV1, lossless).
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time

import os

# Free VRAM required before RVM loads. Override (REELS_MIN_FREE_MIB) only to test the refusal path.
MIN_FREE_MIB = int(os.environ.get("REELS_MIN_FREE_MIB", "1500"))


def gpu_free_mib() -> tuple[int | None, str]:
    smi = shutil.which("nvidia-smi")
    if not smi:
        return None, "nvidia-smi not found"
    out = subprocess.run([smi, "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                         capture_output=True, text=True).stdout.strip().splitlines()
    used, total = (int(x) for x in out[0].split(","))
    apps = subprocess.run([smi, "--query-compute-apps=pid,process_name,used_memory", "--format=csv,noheader"],
                          capture_output=True, text=True).stdout.strip()
    return total - used, apps


def add_nvidia_paths() -> None:
    """cuDNN 9 loads its engine sub-libraries lazily through PATH (e.g. cudnn_engines_tensor_ir64_9.dll);
    preload_dlls() loads only the main DLL, so without this the CUDA provider fails on the first Conv and
    onnxruntime silently retries on the CPU (found while profiling Phase 7)."""
    try:
        import nvidia
    except ImportError:
        return
    from pathlib import Path

    dirs = [str(b) for root in nvidia.__path__ for b in Path(root).glob("*/bin") if b.is_dir()]
    os.environ["PATH"] = os.pathsep.join([*dirs, os.environ.get("PATH", "")])
    if hasattr(os, "add_dll_directory"):
        for d in dirs:
            os.add_dll_directory(d)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--preroll", type=int, required=True, help="frames to warm the recurrent state, not written")
    ap.add_argument("--frames", type=int, required=True, help="matte frames to write (the window)")
    ap.add_argument("--width", type=int, default=1080)
    ap.add_argument("--height", type=int, default=1920)
    # Matte at 720x1280 and upscale the matte: RVM still refines edges at this size, and CPU-side conversion (the
    # bottleneck: ~80 ms/frame at 1080x1920) drops 2.25x. Coarse pass at 0.375 = ~270 px wide, as RVM recommends.
    ap.add_argument("--proc-width", type=int, default=720)
    ap.add_argument("--proc-height", type=int, default=1280)
    ap.add_argument("--downsample", type=float, default=0.375)
    args = ap.parse_args()

    free, apps = gpu_free_mib()
    if free is not None and free < MIN_FREE_MIB:
        print(json.dumps({"ok": False, "error": f"only {free} MiB free on the GPU (need {MIN_FREE_MIB}); "
                                                f"holding it: {apps or 'unknown'}"}))
        return 3

    add_nvidia_paths()
    import numpy as np
    import onnxruntime as ort

    # The CUDA/cuDNN DLLs come as pip packages (onnxruntime-gpu[cuda,cudnn]); Windows does not search there, and
    # without this the CUDA provider silently fails to load and RVM runs on the CPU (caught by test_cutout).
    if hasattr(ort, "preload_dlls"):
        ort.preload_dlls()
    opts = ort.SessionOptions()
    opts.log_severity_level = 3                       # ORT's memcpy notices are noise; errors still raise
    sess = ort.InferenceSession(args.model, sess_options=opts,
                                providers=["CUDAExecutionProvider", "CPUExecutionProvider"])
    provider = sess.get_providers()[0]
    fp16 = "float16" in sess.get_inputs()[0].type
    dt = np.float16 if fp16 else np.float32
    rec = [np.zeros([1, 1, 1, 1], dtype=dt)] * 4
    ratio = np.array([args.downsample], dtype=np.float32)

    w, h = args.proc_width, args.proc_height
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", args.input, "-vf", f"scale={w}:{h}:flags=area",
                            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}",
                            "-r", "30", "-i", "-", "-vf", f"scale={args.width}:{args.height}:flags=lanczos",
                            "-c:v", "ffv1", "-pix_fmt", "gray", args.out], stdin=subprocess.PIPE)
    n_in = n_out = 0
    t0 = time.perf_counter()
    min_free = free
    frame_bytes = w * h * 3
    scale = dt(1 / 255)

    # Decode + convert the next frames on a thread while the GPU runs the current one (profiled: conversion
    # ~17 ms, RVM ~15 ms, write-out ~11 ms per 720x1280 frame; done in series they starved each other).
    import queue
    import threading

    frames_q: queue.Queue = queue.Queue(maxsize=4)

    def reader():
        while True:
            buf = dec.stdout.read(frame_bytes)
            if len(buf) < frame_bytes:
                frames_q.put(None)
                return
            x = np.ascontiguousarray(np.frombuffer(buf, dtype=np.uint8).reshape(h, w, 3).transpose(2, 0, 1))
            x = x[None].astype(dt)
            x *= scale
            frames_q.put(x)

    threading.Thread(target=reader, daemon=True).start()
    # Only the matte and the recurrent state come back from the GPU; the colour foreground (fgr) is never used.
    wanted = ["pha", "r1o", "r2o", "r3o", "r4o"]
    while n_out < args.frames:
        src = frames_q.get()
        if src is None:
            break
        pha, *rec = sess.run(wanted, {"src": src, "r1i": rec[0], "r2i": rec[1], "r3i": rec[2], "r4i": rec[3],
                                      "downsample_ratio": ratio})
        n_in += 1
        if n_in <= args.preroll:
            continue                       # pre-roll: settles the recurrent state, trimmed off
        enc.stdin.write((np.clip(pha[0, 0], 0, 1) * 255).astype(np.uint8).tobytes())
        n_out += 1
        if n_out % 30 == 1:
            f, _ = gpu_free_mib()
            if f is not None and (min_free is None or f < min_free):
                min_free = f
    dec.stdout.close()
    dec.wait()
    enc.stdin.close()
    enc.wait()
    secs = time.perf_counter() - t0
    ok = n_out == args.frames
    print(json.dumps({"ok": ok, "frames": n_out, "expected": args.frames, "preroll": min(n_in, args.preroll),
                      "provider": provider, "seconds": round(secs, 2), "fps": round(n_in / secs, 1) if secs else None,
                      "gpu_free_mib_before": free, "gpu_free_mib_min": min_free,
                      "error": None if ok else f"wrote {n_out} matte frames, expected {args.frames}"}))
    return 0 if ok else 4


if __name__ == "__main__":
    sys.exit(main())
