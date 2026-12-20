"""Windowed person mattes for text behind the head.

For one `behind` insert: build the window's a-roll exactly as the render frames it (same source, crop, scale and
push-in), with up to PREROLL_S of pre-roll before it; matte it with RVM on the GPU (isolated worker process) or
MediaPipe on the CPU; check frame parity; cache by content hash in the project's cutout/ folder.

Guardrails (docs/phases.md, Phase 7):
1. VRAM handoff: RVM runs in its own process and environment; nothing in a render loads Whisper, and the worker
   refuses to start without enough free VRAM, naming whoever holds it.
2. GPL isolation: RVM weights come only from `reels setup --cutout` into gitignored models/.
3. Pre-roll + parity: up to 1 s of pre-roll settles RVM's temporal state and is trimmed off; the matte must have
   exactly the window's frame count or the render stops.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from reels.ff import FFmpegError, ffprobe_json, run, tool
from reels.paths import find_repo_root

PREROLL_S = 1.0
FPS = 30
WINDOW_S = (1.0, 6.0)
MP_BLACK, MP_WHITE = 0.10, 0.90   # MediaPipe confidence levels mapped to clean 0 / 1        # RVM is worth it on short windows; longer behind-text overstays its welcome


class CutoutError(RuntimeError):
    pass


def window_frames(start: float, end: float) -> int:
    return max(1, round((end - start) * FPS))


def frame_count(path: Path) -> int:
    """Exact decoded frame count (parity is checked on real frames, not on duration arithmetic)."""
    out = subprocess.run([tool("ffprobe"), "-v", "error", "-count_frames", "-select_streams", "v:0",
                          "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True)
    try:
        return int(out.stdout.strip().split(",")[0])
    except ValueError:
        raise CutoutError(f"could not count frames in {path.name}") from None


def source_window(segment, crop, motion: str | None, win_start: float, win_end: float, seg_out_start: float,
                  preroll: float = PREROLL_S) -> dict:
    """Map an output-timeline window inside one segment back to the source, plus pre-roll."""
    offset = win_start - seg_out_start
    src_start = segment.start + offset
    pre = min(preroll, src_start)                        # cannot read before the file starts
    return {"src_start": round(src_start - pre, 4), "pre_frames": round(pre * FPS),
            "frames": window_frames(win_start, win_end), "seg_offset_frames": round(offset * FPS) - round(pre * FPS),
            "crop": crop.__dict__, "motion": motion, "seg_frames": segment.frames}


END_PAD = 6        # frames of the last picture a window clip may borrow at the end of a take


def build_clip(source: Path, win: dict, out: Path) -> Path:
    """The pre-roll + window, framed exactly like the render (fps, crop, scale, and the same push-in ramp)."""
    from reels.render.graph import Crop, _scale

    import re

    c = win["crop"]
    total = win["pre_frames"] + win["frames"]
    k0 = win.get("seg_offset_frames", 0)
    crop = f"crop={c['w']}:{c['h']}:{c['x']}:{c['y']}"
    if c.get("shake"):
        # A steadied take (enhance/stability.py): the same moving window as the render, on this clip's clock.
        from reels.render.graph import crop_filter

        crop = re.sub(r"\bt\b", f"(t+{k0 / FPS:.4f})", crop_filter(Crop(**{**c, "path": tuple(c.get("path") or ()),
                                                                             "shake": tuple(c["shake"])})))
    shape = Crop(c["w"], c["h"], c["x"], c["y"], fit=bool(c.get("fit")))
    vf = f"fps={FPS},{crop},{_scale(shape)}"   # framed clips stay letterboxed
    if win.get("motion"):
        # The render's own keyframed zoom (ramp, push, moments), shifted to this clip's first frame so the matte
        # lines up with the moving picture frame by frame. A dict also pans and turns (render/keyframes.py).
        from reels.render.graph import motion_chain

        m = win["motion"]
        if isinstance(m, dict):
            m = {k: (re.sub(r"\bon\b", f"(on+{k0})", v) if k in ("z", "x", "y") and isinstance(v, str) else v)
                 for k, v in m.items()}
            if m.get("rot"):
                m["rot"] = re.sub(r"\bt\b", f"(t+{k0 / FPS:.4f})", m["rot"])
            vf += motion_chain(m.get("z") or "1", pan=m)
        else:
            vf += motion_chain(re.sub(r"\bon\b", f"(on+{k0})", m))
    # A segment that ends on the take's last word can run a frame or two past the file's last frame (draft 8, "ask":
    # 104 of 106): hold the last frame for up to END_PAD frames, as the render's own trim does. A bigger gap still fails.
    vf += f",tpad=stop_mode=clone:stop={END_PAD}"
    run([tool("ffmpeg"), "-y", "-v", "error", "-ss", f"{win['src_start']:.4f}", "-i", str(source), "-an", "-vf", vf,
         "-frames:v", str(total), "-c:v", "libx264", "-crf", "12", "-preset", "veryfast", "-pix_fmt", "yuv420p",
         str(out)])
    got = frame_count(out)
    if got != total:
        raise CutoutError(f"window clip has {got} frames, expected {total} (pre-roll {win['pre_frames']} + "
                          f"window {win['frames']})")
    return out


def worker_command(model: Path, clip: Path, out: Path, win: dict) -> list[str]:
    from reels.cutout.setup import WORKER_DEPS

    uv = tool("uv")
    deps = [a for d in WORKER_DEPS for a in ("--with", d)]
    return [uv, "run", "--isolated", "--no-project", *deps, "python", str(Path(__file__).with_name("rvm_worker.py")),
            "--model", str(model), "--input", str(clip), "--out", str(out),
            "--preroll", str(win["pre_frames"]), "--frames", str(win["frames"])]


def matte_rvm(clip: Path, out: Path, win: dict) -> dict:
    from reels.cutout.setup import model_path

    model = model_path("rvm")
    if not model.exists():
        raise CutoutError("RVM is not installed: run `uv run reels setup --cutout`")
    proc = subprocess.run(worker_command(model, clip, out, win), capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    line = next((l for l in reversed(proc.stdout.strip().splitlines()) if l.startswith("{")), None)
    report = json.loads(line) if line else {"ok": False, "error": (proc.stderr or proc.stdout)[-400:]}
    if not report.get("ok"):
        raise CutoutError(f"RVM worker failed: {report.get('error')}")
    if report.get("provider") != "CUDAExecutionProvider":
        report["warning"] = f"RVM ran on {report.get('provider')}, not the GPU"
    return report


def matte_mediapipe(clip: Path, out: Path, win: dict) -> dict:
    """CPU fallback (Apache-2.0): multiclass selfie segmenter; person = everything but background (hair included)."""
    import time

    import mediapipe as mp
    import numpy as np

    from reels.cutout.setup import model_path
    from reels.render.graph import OUT_H, OUT_W

    model = model_path("mediapipe")
    if not model.exists():
        raise CutoutError("MediaPipe segmenter is not installed: run `uv run reels setup --cutout`")
    opts = mp.tasks.vision.ImageSegmenterOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(model)),
        running_mode=mp.tasks.vision.RunningMode.VIDEO, output_confidence_masks=True)
    w, h = OUT_W, OUT_H
    dec = subprocess.Popen([tool("ffmpeg"), "-v", "error", "-i", str(clip), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           stdout=subprocess.PIPE)
    enc = subprocess.Popen([tool("ffmpeg"), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}",
                            "-r", str(FPS), "-i", "-", "-c:v", "ffv1", "-pix_fmt", "gray", str(out)], stdin=subprocess.PIPE)
    t0, n_in, n_out = time.perf_counter(), 0, 0
    with mp.tasks.vision.ImageSegmenter.create_from_options(opts) as seg:
        while n_out < win["frames"]:
            buf = dec.stdout.read(w * h * 3)
            if len(buf) < w * h * 3:
                break
            img = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.frombuffer(buf, np.uint8).reshape(h, w, 3).copy())
            res = seg.segment_for_video(img, int(n_in * 1000 / FPS))
            n_in += 1
            if n_in <= win["pre_frames"]:
                continue
            person = 1.0 - res.confidence_masks[0].numpy_view()           # class 0 = background
            # Levels: the raw confidence never reaches 0 or 1 (background ~8%, person ~95% on the creator's clip),
            # which would ghost the text across the face and dim it behind; crush both ends, keep the soft edge.
            person = (person - MP_BLACK) / (MP_WHITE - MP_BLACK)
            enc.stdin.write((np.clip(person, 0, 1) * 255).astype(np.uint8).tobytes())
            n_out += 1
    dec.stdout.close()
    dec.wait()
    enc.stdin.close()
    enc.wait()
    secs = time.perf_counter() - t0
    return {"ok": n_out == win["frames"], "frames": n_out, "expected": win["frames"], "provider": "mediapipe-cpu",
            "seconds": round(secs, 2), "fps": round(n_in / secs, 1) if secs else None}


def make_matte(project_root: Path, insert_id: str, source: Path, win: dict, engine: str = "rvm", log=print) -> tuple[Path, dict]:
    """Matte for one window (cached). Falls back to MediaPipe if RVM is missing or fails, and says so."""
    key = hashlib.sha256(json.dumps({"src": str(source), "size": source.stat().st_size, "win": win,
                                     "engine": engine}, sort_keys=True).encode()).hexdigest()[:16]
    folder = project_root / "cutout"
    folder.mkdir(exist_ok=True)
    out = folder / f"{insert_id}-{engine}-{key}.mkv"
    meta = out.with_suffix(".json")
    if out.exists() and meta.exists():
        report = json.loads(meta.read_text(encoding="utf-8"))
        if frame_count(out) == win["frames"]:
            return out, {**report, "cached": True}
    clip = build_clip(source, win, folder / f"{insert_id}-{key}-clip.mp4")
    try:
        report = matte_rvm(clip, out, win) if engine == "rvm" else matte_mediapipe(clip, out, win)
    except CutoutError as exc:
        if engine != "rvm":
            raise
        log(f"warning: {exc}; using the MediaPipe fallback (coarser hair edges)")
        report = {**matte_mediapipe(clip, out, win), "fallback_from": "rvm", "fallback_reason": str(exc)}
    got = frame_count(out)
    if got != win["frames"]:
        raise CutoutError(f"matte for {insert_id} has {got} frames, the window has {win['frames']}: not compositing")
    report["parity"] = f"{got} == {win['frames']}"
    meta.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    clip.unlink(missing_ok=True)
    return out, report


def visible_share(text_alpha, matte) -> float:
    """Share of the behind-text's ink the viewer still sees (not covered by the person). numpy arrays 0-255."""
    import numpy as np

    a = text_alpha.astype(np.float32) / 255
    m = matte.astype(np.float32) / 255
    ink = a.sum()
    return float((a * (1 - m)).sum() / ink) if ink else 0.0
