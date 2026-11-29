"""Windows runtime fixes shared by every GPU step.

CTranslate2 (faster-whisper) and onnxruntime-gpu look for cuBLAS / cuDNN DLLs on PATH.
The `[asr]` extra installs them as pip packages under site-packages/nvidia/*/bin, which
Windows does not search, hence the common "cublas64_12.dll not found" crash.
Call `add_nvidia_dll_dirs()` before importing those libraries.
"""

from __future__ import annotations

import os
import site
import sys
from pathlib import Path


def nvidia_dll_dirs() -> list[Path]:
    """Every site-packages/nvidia/<lib>/bin folder that exists."""
    roots = [Path(p) for p in site.getsitepackages()]
    user_site = site.getusersitepackages()
    if user_site:
        roots.append(Path(user_site))
    found: list[Path] = []
    for root in roots:
        nvidia = root / "nvidia"
        if nvidia.is_dir():
            found.extend(sorted(p for p in nvidia.glob("*/bin") if p.is_dir()))
    return found


def add_nvidia_dll_dirs() -> list[Path]:
    """Register the NVIDIA DLL folders for this process. Returns what was added."""
    dirs = nvidia_dll_dirs()
    if sys.platform == "win32":
        for d in dirs:
            os.add_dll_directory(str(d))
        # Some libraries load DLLs through PATH rather than the DLL search list.
        os.environ["PATH"] = os.pathsep.join([*map(str, dirs), os.environ.get("PATH", "")])
    return dirs
