"""tools.lock.yaml: the exact tools, packages, models and assets a reel was made with (Phase 8, "SHA pins").

`reels lock` writes it from this machine; `reels doctor` compares the machine to it and warns on any drift, so a
changed FFmpeg, model or font never alters output silently. Python packages are pinned by uv.lock itself; this file
pins what uv.lock cannot see: the FFmpeg build, Node, the HyperFrames and Earshot versions, the isolated GPU worker,
and the sha256 of every model, font and SFX recipe.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

import yaml

from reels.paths import find_repo_root

BIG = 200 * 1024 * 1024          # files larger than this are checked by size (hashing them on every doctor is slow)
ASSET_GLOBS = ("models/rvm/*.onnx", "models/mediapipe/*.tflite", "models/mediapipe/*.task",
               "models/ct2/*/model.bin", "fonts/*.ttf", "sfx/kit.json", "sfx/*/kit.lock.json", "sfx/*/sounds.json")
PY_PACKAGES = ("faster-whisper", "ctranslate2", "mediapipe", "onnxruntime", "numpy", "pyyaml", "indic-transliteration")


def _cmd(argv: list[str]) -> str:
    exe = shutil.which(argv[0])
    if not exe:
        return ""
    try:
        return subprocess.run([exe, *argv[1:]], capture_output=True, text=True, timeout=30).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


TEXT_SUFFIXES = {".json", ".csv", ".yaml", ".yml", ".md", ".txt", ".html", ".css", ".py"}


def _read_stable(path: Path) -> bytes:
    """File bytes with CRLF folded to LF for text files: git (autocrlf) rewrites line endings per checkout, which
    must not look like a changed asset."""
    data = path.read_bytes()
    return data.replace(b"\r\n", b"\n") if path.suffix.lower() in TEXT_SUFFIXES else data


def _sha(path: Path) -> str:
    if path.suffix.lower() in TEXT_SUFFIXES:
        return hashlib.sha256(_read_stable(path)).hexdigest()
    h = hashlib.sha256()
    with path.open("rb") as f:
        while block := f.read(1 << 22):
            h.update(block)
    return h.hexdigest()


def _uv_lock_versions(repo: Path) -> dict:
    import tomllib

    lock = repo / "uv.lock"
    if not lock.exists():
        return {}
    data = tomllib.loads(lock.read_text(encoding="utf-8"))
    return {p["name"]: p.get("version") for p in data.get("package", []) if p["name"] in PY_PACKAGES}


def current(repo: Path | None = None, hash_big: bool = True) -> dict:
    repo = repo or find_repo_root()
    ff = _cmd(["ffmpeg", "-version"]).splitlines()
    node = _cmd(["node", "--version"])
    hf_lock = repo / "hyperframes" / "package-lock.json"
    hf = (json.loads(hf_lock.read_text(encoding="utf-8")).get("packages", {}).get("node_modules/hyperframes", {})
          if hf_lock.exists() else {})
    earshot = {}
    receipt = Path.home() / "AppData" / "Roaming" / "uv" / "tools" / "earshot" / "Lib" / "site-packages"
    for d in receipt.glob("earshot-*.dist-info"):
        du = d / "direct_url.json"
        if du.exists():
            earshot = {"version": d.name[len("earshot-"):-len(".dist-info")], "commit": json.loads(du.read_text())["vcs_info"]["commit_id"]}
    from reels.cutout.setup import WORKER_DEPS

    assets = {}
    for pattern in ASSET_GLOBS:
        for p in sorted(repo.glob(pattern)):
            rel = p.relative_to(repo).as_posix()
            size = len(_read_stable(p)) if p.suffix.lower() in TEXT_SUFFIXES else p.stat().st_size
            assets[rel] = {"bytes": size, "sha256": _sha(p) if hash_big or size < BIG else None}
    return {
        "tools": {
            "ffmpeg": re.sub(r"^ffmpeg version (\S+).*", r"\1", ff[0]) if ff else None,
            "node": node or None,
            "hyperframes": {"version": hf.get("version"), "integrity": hf.get("integrity")},
            "earshot": earshot or None,
            "cutout_worker": list(WORKER_DEPS),
        },
        "python": _uv_lock_versions(repo),
        "assets": assets,
    }


def write(repo: Path | None = None) -> Path:
    repo = repo or find_repo_root()
    out = repo / "tools.lock.yaml"
    out.write_text("# Exact tools, packages and assets. Written by `reels lock`; `reels doctor` warns on drift.\n"
                   + yaml.safe_dump(current(repo), sort_keys=False, allow_unicode=True), encoding="utf-8")
    return out


def drift(repo: Path | None = None) -> list[str] | None:
    """Differences between this machine and tools.lock.yaml, or None when there is no lock file."""
    repo = repo or find_repo_root()
    path = repo / "tools.lock.yaml"
    if not path.exists():
        return None
    want = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    have = current(repo, hash_big=False)
    out = []
    for k, v in (want.get("tools") or {}).items():
        if have["tools"].get(k) != v:
            out.append(f"{k}: locked {v!r}, found {have['tools'].get(k)!r}")
    for k, v in (want.get("python") or {}).items():
        if have["python"].get(k) != v:
            out.append(f"python {k}: locked {v}, uv.lock has {have['python'].get(k)}")
    for rel, v in (want.get("assets") or {}).items():
        h = have["assets"].get(rel)
        if h is None:
            out.append(f"{rel}: missing")
        elif h["bytes"] != v["bytes"] or (h["sha256"] and v.get("sha256") and h["sha256"] != v["sha256"]):
            out.append(f"{rel}: changed")
    for rel in have["assets"].keys() - (want.get("assets") or {}).keys():
        out.append(f"{rel}: not in the lock (run `reels lock` if it is intended)")
    return out
