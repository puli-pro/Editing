"""Hands for composition: where the speaker's hands are and which ones are gesturing (MediaPipe Hand Landmarker, CPU).

Why: captions and graphics already avoid the face; a hand that waves into a pop-up or sits under a caption is the next
thing a human editor would not allow. Hands are measured once per source, only over the moments the reel keeps, and cached
in `analysis/hands.json` (a file of its own, so `faces.json` and every existing project stay exactly as they were).

Model: `hand_landmarker.task` from Hugging Face `litert-community/MediaPipe-HandLandmarker-Full`, pinned to one revision,
Apache-2.0, 7,819,105 bytes, sha256 checked on every setup. It is byte-identical to Google's official MediaPipe file
(same size and md5), and it runs on the MediaPipe runtime the face pipeline already uses: no new dependency.

Cost: CPU only (never the GPU, so it cannot collide with Whisper or the RVM matte), 3 samples a second, only inside the
kept ranges (padded 0.5 s), the same sampled frames the face pass uses, VIDEO mode (the palm detector runs only when the
hand is lost), and a cache keyed on the model hash, the source file and the ranges, so a re-run does nothing.
"""

from __future__ import annotations

import hashlib
import json
import os
import statistics
import subprocess
import urllib.request
from pathlib import Path

from reels.ff import tool
from reels.ingest.faces import SAMPLE_FPS, SAMPLE_WIDTH, _quiet_native_stderr, tiles
from reels.paths import find_repo_root

MODEL = {
    "repo": "litert-community/MediaPipe-HandLandmarker-Full",
    "revision": "74806d5014cdd5bd6ce94a80a0e4e93ae4cf2f9b",
    "file": "hand_landmarker.task",
    "bytes": 7819105,
    "sha256": "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1",
    "licence": "Apache-2.0",
}
MAX_HANDS = 4              # two speakers' hands
PAD_RANGE_S = 0.5          # sample this much around every kept stretch
BOX_PAD = 0.18             # the landmark box grows by this share: fingers blur, hands move between samples
MOVING = 0.03              # a wrist that travels this share of the frame width between samples is gesturing
LINK_S = 0.7               # samples further apart than this are not the same hand
MIN_SCORE = 0.5


def model_path() -> Path:
    return find_repo_root() / "models" / "mediapipe" / MODEL["file"]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ensure_model(log=print) -> Path:
    """The verified model file: downloaded once from the pinned Hugging Face revision, never again. An `HF_TOKEN` in the
    environment is used only if the host asks for one (this repo is public: it does not)."""
    path = model_path()
    if path.exists() and path.stat().st_size == MODEL["bytes"] and _sha(path) == MODEL["sha256"]:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://huggingface.co/{MODEL['repo']}/resolve/{MODEL['revision']}/{MODEL['file']}"
    log(f"downloading {MODEL['file']} from {MODEL['repo']}@{MODEL['revision'][:8]} ({MODEL['bytes'] / 1e6:.1f} MB, {MODEL['licence']})")
    tmp = path.with_suffix(".part")
    req = urllib.request.Request(url)
    if os.environ.get("HF_TOKEN"):
        req.add_header("Authorization", f"Bearer {os.environ['HF_TOKEN']}")
    with urllib.request.urlopen(req) as resp, open(tmp, "wb") as fh:
        fh.write(resp.read())
    if tmp.stat().st_size != MODEL["bytes"] or _sha(tmp) != MODEL["sha256"]:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"{MODEL['file']}: size or sha256 does not match the pinned revision; not installed")
    tmp.replace(path)
    return path


def merge_ranges(ranges: list[tuple[float, float]], pad: float = PAD_RANGE_S) -> list[tuple[float, float]]:
    out: list[list[float]] = []
    for a, b in sorted((max(a - pad, 0.0), b + pad) for a, b in ranges):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(round(a, 3), round(b, 3)) for a, b in out]


def covers(done: list, want: list[tuple[float, float]]) -> bool:
    """Every wanted stretch already lies inside a stretch that was sampled."""
    return all(any(d0 - 1e-6 <= a and b <= d1 + 1e-6 for d0, d1 in done) for a, b in want)


def detect_hands(src: Path, width: int, height: int, ranges: list[tuple[float, float]], video_offset: float = 0.0) -> dict:
    with _quiet_native_stderr():
        return _detect(src, width, height, ranges, video_offset)


def _detect(src: Path, width: int, height: int, ranges: list[tuple[float, float]], video_offset: float) -> dict:
    try:
        import mediapipe as mp
        import numpy as np
        from mediapipe.tasks.python import BaseOptions, vision
    except ImportError:
        return {"available": False, "reason": "mediapipe not installed (uv sync --all-extras)", "samples": []}
    model = ensure_model()
    sw = SAMPLE_WIDTH if width >= height else int(round(SAMPLE_WIDTH * width / height / 2)) * 2
    sh = int(round(sw * height / width / 2)) * 2
    boxes = tiles(sw, sh)
    marks = [vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(model)), running_mode=vision.RunningMode.VIDEO, num_hands=MAX_HANDS,
        min_hand_detection_confidence=MIN_SCORE, min_tracking_confidence=MIN_SCORE)) for _ in boxes]
    frame_bytes = sw * sh * 3
    samples, last_ms = [], -1
    try:
        for a, b in ranges:
            proc = subprocess.Popen(
                [tool("ffmpeg"), "-v", "error", "-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", str(src), "-an",
                 "-vf", f"fps={SAMPLE_FPS},scale={sw}:{sh}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                stdout=subprocess.PIPE)
            n = 0
            while True:
                buf = proc.stdout.read(frame_bytes)
                if len(buf) < frame_bytes:
                    break
                frame = np.frombuffer(buf, dtype=np.uint8).reshape(sh, sw, 3)
                t = a + n / SAMPLE_FPS
                n += 1
                ms = max(int(t * 1000), last_ms + 1)          # VIDEO mode needs strictly rising timestamps
                last_ms = ms
                found = []
                for (tx, ty, tw, th), mark in zip(boxes, marks):
                    tile = np.ascontiguousarray(frame[ty:ty + th, tx:tx + tw])
                    res = mark.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=tile), ms)
                    for lm, side in zip(res.hand_landmarks, res.handedness):
                        xs, ys = [(tx + p.x * tw) / sw for p in lm], [(ty + p.y * th) / sh for p in lm]
                        found.append({"x0": min(xs), "y0": min(ys), "x1": max(xs), "y1": max(ys),
                                      "wrist": {"x": xs[0], "y": ys[0]}, "side": side[0].category_name,
                                      "score": round(float(side[0].score), 3)})
                found = _dedupe(found)[:MAX_HANDS]
                if found:
                    samples.append({"t": round(t + video_offset, 3), "hands": [_pad(h) for h in found]})
            proc.wait()
    finally:
        for m in marks:
            m.close()
    return {"available": True, "model": MODEL["sha256"], "sample_fps": SAMPLE_FPS, "ranges": [list(r) for r in ranges],
            "samples": samples}


def _pad(h: dict) -> dict:
    w, hh = h["x1"] - h["x0"], h["y1"] - h["y0"]
    out = dict(h)
    out.update(x0=round(max(h["x0"] - BOX_PAD * w, 0.0), 4), y0=round(max(h["y0"] - BOX_PAD * hh, 0.0), 4),
               x1=round(min(h["x1"] + BOX_PAD * w, 1.0), 4), y1=round(min(h["y1"] + BOX_PAD * hh, 1.0), 4),
               wrist={k: round(v, 4) for k, v in h["wrist"].items()})
    return out


def _iou(a: dict, b: dict) -> float:
    ix, iy = min(a["x1"], b["x1"]) - max(a["x0"], b["x0"]), min(a["y1"], b["y1"]) - max(a["y0"], b["y0"])
    if ix <= 0 or iy <= 0:
        return 0.0
    inter = ix * iy
    return inter / ((a["x1"] - a["x0"]) * (a["y1"] - a["y0"]) + (b["x1"] - b["x0"]) * (b["y1"] - b["y0"]) - inter)


def _dedupe(found: list[dict]) -> list[dict]:
    kept: list[dict] = []
    for h in sorted(found, key=lambda h: -h["score"]):
        if all(_iou(h, k) < 0.3 for k in kept):          # overlapping tiles see the same hand twice
            kept.append(h)
    return kept


# --- cache ------------------------------------------------------------------------------------------------------

def path_for(project_root: Path) -> Path:
    return project_root / "analysis" / "hands.json"


def load(project_root: Path) -> dict:
    p = path_for(project_root)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def fresh(entry: dict | None, src: Path, want: list[tuple[float, float]]) -> bool:
    """The cached stretch of this source is still valid: same model, same file, and it covers what is wanted."""
    return bool(entry and entry.get("available") and entry.get("model") == MODEL["sha256"]
                and entry.get("size") == src.stat().st_size and covers(entry.get("ranges") or [], want))


# --- use --------------------------------------------------------------------------------------------------------

def annotate(samples: list[dict]) -> list[dict]:
    """Mark each hand `moving` when its wrist travelled MOVING of the width since, or until, the nearest sample of the same
    side within LINK_S: a gesture, as against a hand resting on the table. Returns new dicts; the cache is untouched."""
    out = []
    for i, s in enumerate(samples):
        hands = []
        for h in s["hands"]:
            best = 0.0
            for j in (i - 1, i + 1):
                if 0 <= j < len(samples) and abs(samples[j]["t"] - s["t"]) <= LINK_S:
                    mates = [m for m in samples[j]["hands"] if m["side"] == h["side"]] or samples[j]["hands"]
                    near = min(((m["wrist"]["x"] - h["wrist"]["x"]) ** 2 + (m["wrist"]["y"] - h["wrist"]["y"]) ** 2) ** 0.5
                               for m in mates)
                    best = max(best, near)
            hands.append({**h, "moving": best >= MOVING})
        out.append({"t": s["t"], "hands": hands})
    return out


def activity(samples: list[dict]) -> float:
    """Share of hand sightings that are gesturing (0 = hands at rest, 1 = always moving)."""
    seen = [h for s in annotate(samples) for h in s["hands"]]
    return round(statistics.fmean(1.0 if h["moving"] else 0.0 for h in seen), 3) if seen else 0.0
