"""Face boxes for reframing and punch-in centres (MediaPipe on CPU).

Frames are piped from FFmpeg at 3 fps and 360 px wide: enough to place a crop, cheap on CPU.
Boxes are normalised 0-1 in display orientation. A take with no face falls back to centre.
"""

from __future__ import annotations

import contextlib
import os
import statistics
import sys
import subprocess
import urllib.request
from pathlib import Path

from reels.ff import tool
from reels.paths import find_repo_root

SAMPLE_FPS = 3
SAMPLE_WIDTH = 360
MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/face_detector/"
             "blaze_face_short_range/float16/latest/blaze_face_short_range.tflite")


def model_path() -> Path:
    """BlazeFace short-range model (Apache-2.0), fetched once into models/ (gitignored)."""
    path = find_repo_root() / "models" / "mediapipe" / "blaze_face_short_range.tflite"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        urllib.request.urlretrieve(MODEL_URL, tmp)
        tmp.replace(path)
    return path


@contextlib.contextmanager
def _quiet_native_stderr():
    """MediaPipe's LiteRT runtime writes INFO lines straight to file descriptor 2, ignoring
    GLOG/TF settings. Point fd 2 at the null device while it runs; Python errors still raise."""
    sys.stderr.flush()
    saved = os.dup(2)
    devnull = os.open(os.devnull, os.O_WRONLY)
    try:
        os.dup2(devnull, 2)
        yield
    finally:
        os.dup2(saved, 2)
        os.close(devnull)
        os.close(saved)


def detect_faces(src: Path, width: int, height: int, video_offset: float = 0.0) -> dict:
    with _quiet_native_stderr():
        return _detect_faces(src, width, height, video_offset)


def _detect_faces(src: Path, width: int, height: int, video_offset: float = 0.0) -> dict:
    # MediaPipe's C++ runtime logs INFO lines to stderr; keep only errors.
    os.environ.setdefault("GLOG_minloglevel", "2")
    os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
    try:
        import mediapipe as mp
        import numpy as np
        from mediapipe.tasks.python import BaseOptions, vision
    except ImportError:
        return {"available": False, "reason": "mediapipe not installed (uv sync --all-extras)",
                "samples": [], "center": None, "coverage": 0.0}

    sw = SAMPLE_WIDTH
    sh = int(round(SAMPLE_WIDTH * height / width / 2)) * 2
    proc = subprocess.Popen(
        [tool("ffmpeg"), "-v", "error", "-i", str(src), "-an", "-vf", f"fps={SAMPLE_FPS},scale={sw}:{sh}",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        stdout=subprocess.PIPE,
    )
    options = vision.FaceDetectorOptions(
        base_options=BaseOptions(model_asset_path=str(model_path())),
        running_mode=vision.RunningMode.VIDEO,
        min_detection_confidence=0.5,
    )
    frame_bytes = sw * sh * 3
    samples, n = [], 0
    with vision.FaceDetector.create_from_options(options) as detector:
        while True:
            buf = proc.stdout.read(frame_bytes)
            if len(buf) < frame_bytes:
                break
            frame = np.frombuffer(buf, dtype=np.uint8).reshape(sh, sw, 3)
            t = n / SAMPLE_FPS
            result = detector.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=frame),
                                               int(t * 1000))
            n += 1
            if not result.detections:
                continue
            best = max(result.detections, key=lambda d: d.bounding_box.width * d.bounding_box.height)
            b = best.bounding_box
            samples.append({
                "t": round(t + video_offset, 3),
                "cx": round((b.origin_x + b.width / 2) / sw, 4),
                "cy": round((b.origin_y + b.height / 2) / sh, 4),
                "w": round(b.width / sw, 4),
                "h": round(b.height / sh, 4),
                "score": round(best.categories[0].score, 3) if best.categories else None,
            })
    proc.wait()

    center = None
    if samples:
        center = {"cx": round(statistics.median(s["cx"] for s in samples), 4),
                  "cy": round(statistics.median(s["cy"] for s in samples), 4),
                  "w": round(statistics.median(s["w"] for s in samples), 4),
                  "h": round(statistics.median(s["h"] for s in samples), 4)}
    return {"available": True, "frames": n, "sample_fps": SAMPLE_FPS, "samples": samples,
            "center": center, "coverage": round(len(samples) / n, 3) if n else 0.0}
