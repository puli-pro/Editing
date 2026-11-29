"""Download the Telugu bake-off candidates and public test audio into models/ and .cache/.

Everything lands in gitignored folders. Run: uv run python scripts/fetch_bakeoff_assets.py [names...]
Names: fleurs, indicwhisper, vasista22 (default: all, in that order, smallest first).

Licences: FLEURS CC BY 4.0, IndicWhisper MIT, vasista22/whisper-telugu-large-v2 Apache-2.0.
"""
from __future__ import annotations

import shutil
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "models" / "hf"
SAMPLES = ROOT / ".cache" / "samples" / "fleurs_te"


def fleurs() -> None:
    from huggingface_hub import hf_hub_download

    SAMPLES.mkdir(parents=True, exist_ok=True)
    for name in ("data/te_in/test.tsv", "data/te_in/audio/test.tar.gz"):
        path = hf_hub_download("google/fleurs", name, repo_type="dataset", local_dir=SAMPLES)
        print("got", path)
    tar = SAMPLES / "data/te_in/audio/test.tar.gz"
    with tarfile.open(tar) as t:
        t.extractall(SAMPLES / "audio", filter="data")
    print("extracted to", SAMPLES / "audio")


def indicwhisper() -> None:
    url = "https://indicwhisper.objectstore.e2enetworks.net/telugu_models.zip"
    dest = MODELS / "indicwhisper-te"
    dest.mkdir(parents=True, exist_ok=True)
    zpath = dest / "telugu_models.zip"
    if not zpath.exists():
        print("downloading", url)
        with urllib.request.urlopen(url, timeout=60) as r, open(zpath.with_suffix(".part"), "wb") as f:
            shutil.copyfileobj(r, f, length=1 << 20)
        zpath.with_suffix(".part").rename(zpath)
    with zipfile.ZipFile(zpath) as z:
        for member in z.namelist():  # refuse paths that escape the folder
            if member.startswith(("/", "\\")) or ".." in Path(member).parts:
                raise SystemExit(f"unsafe path in zip: {member}")
        z.extractall(dest)
    print("extracted to", dest)
    for p in sorted(dest.rglob("config.json")):
        print("  model folder:", p.parent)


def vasista22() -> None:
    from huggingface_hub import snapshot_download

    path = snapshot_download(
        "vasista22/whisper-telugu-large-v2",
        local_dir=MODELS / "vasista22-whisper-telugu-large-v2",
        # PyTorch weights + tokenizer only; skip the duplicate 6 GB Flax file.
        allow_patterns=["*.json", "*.txt", "pytorch_model.bin"],
    )
    print("got", path)


TASKS = {"fleurs": fleurs, "indicwhisper": indicwhisper, "vasista22": vasista22}

if __name__ == "__main__":
    for name in sys.argv[1:] or list(TASKS):
        print(f"== {name}")
        TASKS[name]()
