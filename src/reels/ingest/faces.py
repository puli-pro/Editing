"""Faces for reframing: where every face is, and who is talking (MediaPipe, CPU).

Frames are piped from FFmpeg at 3 fps. The Face Detector runs on square tiles (wide frames
make faces too small for its 128 px input), then the Face Landmarker reads the `jawOpen`
blendshape (0-1) from an enlarged crop around each face. Up to MAX_FACES faces per sample.

Why jawOpen: on real footage that cuts between two people, cropping on the largest face put the
9:16 window on the listener. The speaker is the face whose jaw moves most during a segment, so
the renderer picks the face track with the highest jawOpen variation (see `speaker_center`).
"""

from __future__ import annotations

import contextlib
import os
import statistics
import subprocess
import sys
import urllib.request
from pathlib import Path

from reels.ff import tool
from reels.paths import find_repo_root

SAMPLE_FPS = 3
SAMPLE_WIDTH = 960
MAX_FACES = 3
DETECTOR_URL = ("https://storage.googleapis.com/mediapipe-models/face_detector/"
                "blaze_face_short_range/float16/latest/blaze_face_short_range.tflite")
LANDMARKER_URL = ("https://storage.googleapis.com/mediapipe-models/face_landmarker/"
                  "face_landmarker/float16/latest/face_landmarker.task")
TRACK_GAP = 0.12          # faces whose centres are this close (fraction of width) are one person
MIN_JAW_SPREAD = 0.04     # below this, nobody is visibly talking: fall back to the largest face
CROP_SCALE = 2.2          # landmarker sees the face box enlarged by this much


def _model(name: str, url: str) -> Path:
    """MediaPipe models (Apache-2.0), fetched once into models/ (gitignored)."""
    path = find_repo_root() / "models" / "mediapipe" / name
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        urllib.request.urlretrieve(url, tmp)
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


def tiles(w: int, h: int) -> list[tuple[int, int, int, int]]:
    """Regions (x, y, width, height) to run the detector on.

    The short-range detector resizes its input to 128 px, so a face that is 8% of a wide frame is
    too small to find; in a frame-height square it is ~14%. Wide frames get overlapping squares;
    portrait and near-square frames (phone footage, faces already large) use the whole frame.
    """
    if w <= h * 1.2:
        return [(0, 0, w, h)]
    n = max(2, round(w / h) + 1)
    step = (w - h) / (n - 1)
    return [(int(i * step), 0, h, h) for i in range(n)]


def _iou(a: tuple, b: tuple) -> float:
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    ix, iy = max(0, min(ax1, bx1) - max(ax0, bx0)), max(0, min(ay1, by1) - max(ay0, by0))
    inter = ix * iy
    union = (ax1 - ax0) * (ay1 - ay0) + (bx1 - bx0) * (by1 - by0) - inter
    return inter / union if union else 0.0


def _detect_faces(src: Path, width: int, height: int, video_offset: float) -> dict:
    try:
        import mediapipe as mp
        import numpy as np
        from mediapipe.tasks.python import BaseOptions, vision
    except ImportError:
        return {"available": False, "reason": "mediapipe not installed (uv sync --all-extras)",
                "samples": [], "center": None, "coverage": 0.0}

    sw = SAMPLE_WIDTH if width >= height else int(round(SAMPLE_WIDTH * width / height / 2)) * 2
    sh = int(round(sw * height / width / 2)) * 2
    proc = subprocess.Popen(
        [tool("ffmpeg"), "-v", "error", "-i", str(src), "-an", "-vf", f"fps={SAMPLE_FPS},scale={sw}:{sh}",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        stdout=subprocess.PIPE,
    )
    detector = vision.FaceDetector.create_from_options(vision.FaceDetectorOptions(
        base_options=BaseOptions(model_asset_path=str(_model("blaze_face_short_range.tflite", DETECTOR_URL))),
        running_mode=vision.RunningMode.IMAGE, min_detection_confidence=0.5))
    landmarker = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(_model("face_landmarker.task", LANDMARKER_URL))),
        running_mode=vision.RunningMode.IMAGE, num_faces=1, output_face_blendshapes=True))

    frame_bytes = sw * sh * 3
    samples, n = [], 0
    try:
        while True:
            buf = proc.stdout.read(frame_bytes)
            if len(buf) < frame_bytes:
                break
            frame = np.frombuffer(buf, dtype=np.uint8).reshape(sh, sw, 3)
            t = n / SAMPLE_FPS
            n += 1
            boxes = []  # (x0, y0, x1, y1, score) in sample pixels
            for tx, ty, tw, th in tiles(sw, sh):
                tile = np.ascontiguousarray(frame[ty:ty + th, tx:tx + tw])
                for d in detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=tile)).detections:
                    b = d.bounding_box
                    boxes.append((tx + b.origin_x, ty + b.origin_y, tx + b.origin_x + b.width,
                                  ty + b.origin_y + b.height, d.categories[0].score if d.categories else 0.0))
            kept = []
            for bx in sorted(boxes, key=lambda x: -x[4]):            # tiles overlap: drop duplicates
                if all(_iou(bx[:4], k[:4]) < 0.3 for k in kept):
                    kept.append(bx)
            faces = []
            for x0, y0, x1, y1, _ in kept[:MAX_FACES]:
                side = max(x1 - x0, y1 - y0) * CROP_SCALE
                cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
                cx0, cy0 = int(max(cx - side / 2, 0)), int(max(cy - side / 2, 0))
                crop = np.ascontiguousarray(frame[cy0:int(min(cy + side / 2, sh)), cx0:int(min(cx + side / 2, sw))])
                jaw, eyes = None, None
                if crop.size:
                    res = landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=crop))
                    if res.face_blendshapes:
                        jaw = next((b.score for b in res.face_blendshapes[0] if b.category_name == "jawOpen"), None)
                    eyes = _eye_point(res, crop.shape[1] / sw, crop.shape[0] / sh, cx0 / sw, cy0 / sh)
                faces.append({"cx": round(cx / sw, 4), "cy": round(cy / sh, 4), "w": round((x1 - x0) / sw, 4),
                              "h": round((y1 - y0) / sh, 4), "jaw": round(float(jaw), 3) if jaw is not None else None,
                              "eye": eyes})
            if faces:
                faces.sort(key=lambda f: -f["w"] * f["h"])      # largest first
                samples.append({"t": round(t + video_offset, 3), "faces": faces})
    finally:
        detector.close()
        landmarker.close()
        proc.wait()

    center = None
    if samples:
        largest = [s["faces"][0] for s in samples]
        center = {k: round(statistics.median(f[k] for f in largest), 4) for k in ("cx", "cy", "w", "h")}
    return {"available": True, "frames": n, "sample_fps": SAMPLE_FPS, "samples": samples,
            "center": center, "coverage": round(len(samples) / n, 3) if n else 0.0}


IRIS_LEFT, IRIS_RIGHT = 468, 473      # face_landmarker iris centres (478-point model)


def _eye_point(res, crop_w: float, crop_h: float, x0: float, y0: float) -> dict | None:
    """Midpoint between the irises as fractions of the frame (the eye-line the camera is aimed at), or None."""
    if not getattr(res, "face_landmarks", None) or len(res.face_landmarks[0]) <= IRIS_RIGHT:
        return None
    lm = res.face_landmarks[0]
    mx, my = (lm[IRIS_LEFT].x + lm[IRIS_RIGHT].x) / 2, (lm[IRIS_LEFT].y + lm[IRIS_RIGHT].y) / 2
    return {"x": round(x0 + mx * crop_w, 4), "y": round(y0 + my * crop_h, 4)}


def eye_point(face_info: dict, start: float, end: float) -> dict | None:
    """Median eye-line of the speaker over [start, end] (None for footage ingested before eye points existed).
    Phase 17 anchors a punch-in on it so the eyes keep their place in the frame."""
    pts = [f["eye"] for s in face_info.get("samples", []) if start <= s["t"] <= end for f in _faces_of(s)[:1]
           if f.get("eye")]
    if not pts:
        return None
    return {"x": statistics.median(p["x"] for p in pts), "y": statistics.median(p["y"] for p in pts)}


HAIR_H = 0.8          # the head reaches this many face heights above the detector's box (same as plan/inserts.face_zone)


def eye_track(face_info: dict, start: float, end: float, center: dict | None) -> list[dict]:
    """The speaker's eyes over [start, end]: one {t, x, y, top} per sample that has eye landmarks, where `top` is the top
    of the hair (0-1 down the source). The speaker is the face nearest `center` (the crop's aim); samples where that face
    is absent or has no landmarks are skipped, so a face that disappears or an occluded eye leaves a gap, never a guess."""
    cx0 = (center or {}).get("cx", (center or {}).get("x"))
    out = []
    for s in face_info.get("samples", []):
        if not start <= s["t"] <= end:
            continue
        fs = [f for f in _faces_of(s) if f.get("eye")]
        if not fs:
            continue
        f = min(fs, key=lambda f: abs(f["cx"] - (cx0 if cx0 is not None else f["cx"])))
        if cx0 is not None and abs(f["cx"] - cx0) >= TRACK_GAP:
            continue
        out.append({"t": s["t"], "x": f["eye"]["x"], "y": f["eye"]["y"], "top": f["cy"] - f["h"] / 2 - HAIR_H * f["h"]})
    return out


def eye_for(face_info: dict, start: float, end: float, center: dict | None) -> dict | None:
    """Median eye-line of the face the crop is aimed at over [start, end], else None (no landmarks)."""
    pts = eye_track(face_info, start, end, center)
    if not pts:
        return None
    return {"x": statistics.median(p["x"] for p in pts), "y": statistics.median(p["y"] for p in pts),
            "top": statistics.median(p["top"] for p in pts)}


def _faces_of(sample: dict) -> list[dict]:
    """Samples from before the landmarker switch hold one face at the top level."""
    return sample.get("faces") or ([{k: sample[k] for k in ("cx", "cy", "w", "h")} | {"jaw": None}]
                                   if "cx" in sample else [])


def speaker_center(face_info: dict, start: float, end: float) -> tuple[dict | None, str]:
    """Crop target for [start, end]: the talking face if one stands out, else the largest face.

    Faces are grouped into tracks by horizontal position. The track whose jawOpen varies most
    is the speaker. Returns (center, how it was chosen) so the render report can explain itself.
    """
    samples = [s for s in face_info.get("samples", []) if start <= s["t"] <= end]
    if len(samples) < 2:
        return face_info.get("center"), "take median"
    tracks: list[list[dict]] = []
    for s in samples:
        for f in _faces_of(s):
            track = next((tr for tr in tracks if abs(statistics.median(x["cx"] for x in tr) - f["cx"]) < TRACK_GAP), None)
            (track.append(f) if track is not None else tracks.append([f]))
    tracks = [tr for tr in tracks if len(tr) >= 2]
    if not tracks:
        return face_info.get("center"), "take median"

    def spread(tr):
        jaws = [f["jaw"] for f in tr if f.get("jaw") is not None]
        return statistics.pstdev(jaws) if len(jaws) >= 3 else 0.0

    talking = max(tracks, key=spread)
    if spread(talking) >= MIN_JAW_SPREAD:
        chosen, how = talking, "speaker (jaw movement)"
    else:
        chosen, how = max(tracks, key=lambda tr: len(tr) * statistics.median(f["w"] * f["h"] for f in tr)), "largest face"
    return {"cx": statistics.median(f["cx"] for f in chosen), "cy": statistics.median(f["cy"] for f in chosen)}, how
