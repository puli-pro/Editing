"""`reels setup --cutout`: fetch the matting models into gitignored models/ (never committed).

RVM (Robust Video Matting, MobileNetV3, fp16 ONNX) is GPL-3.0: downloading it to this machine to make your own
videos is fine; vendoring it would make the repo GPL, so it lives only in models/ (guardrail 2, docs/phases.md).
MediaPipe's multiclass selfie segmenter is Apache-2.0: the CPU fallback, with a hair class for edges.
"""

from __future__ import annotations

import hashlib
import json
import urllib.request
from pathlib import Path

from reels.paths import find_repo_root

MODELS = {
    "rvm": {
        "url": "https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp16.onnx",
        "path": "models/rvm/rvm_mobilenetv3_fp16.onnx", "licence": "GPL-3.0 (weights stay in models/, never committed)",
        "bytes": 7503483,
    },
    "mediapipe": {
        "url": "https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_multiclass_256x256/float32/latest/"
               "selfie_multiclass_256x256.tflite",
        "path": "models/mediapipe/selfie_multiclass_256x256.tflite", "licence": "Apache-2.0", "bytes": 16371837,
    },
}
# The GPU worker runs in its own throwaway environment (uv --isolated), so onnxruntime-gpu never meets the CPU
# onnxruntime that faster-whisper needs, and Whisper and RVM can never share a process (guardrail 1).
WORKER_DEPS = ["onnxruntime-gpu[cuda,cudnn]==1.23.2", "numpy"]


def model_path(name: str, repo: Path | None = None) -> Path:
    return (repo or find_repo_root()) / MODELS[name]["path"]


def setup_cutout(log=print) -> dict:
    repo = find_repo_root()
    record = {}
    for name, m in MODELS.items():
        path = model_path(name, repo)
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".part")
            log(f"downloading {name}: {m['url']} ({m['bytes'] / 1e6:.1f} MB, {m['licence']})")
            urllib.request.urlretrieve(m["url"], tmp)
            tmp.replace(path)
        data = path.read_bytes()
        if len(data) != m["bytes"]:
            raise RuntimeError(f"{path.name}: {len(data)} bytes, expected {m['bytes']}; delete it and run again")
        record[name] = {"path": m["path"], "sha256": hashlib.sha256(data).hexdigest(), "licence": m["licence"]}
        log(f"ok  {name}: {m['path']}")
    (repo / "models" / "cutout.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return record
