# Windows 11 setup

Target machine: RTX 3050 6 GB laptop GPU, i5-13450HX, 16 GB RAM, Python 3.11, Node 22.
Run every command in **PowerShell**, not Git Bash. Git Bash rewrites `/`-style arguments
and breaks some FFmpeg filters.

## 1. FFmpeg (full build, includes libass and NVENC)

```powershell
winget install --id Gyan.FFmpeg -e
```

Open a new terminal, then check:

```powershell
ffmpeg -hide_banner -encoders | findstr nvenc
```

```powershell
ffmpeg -hide_banner -filters | findstr ass
```

## 2. UTF-8 for Python

Windows defaults Python to cp1252, which breaks Telugu text and some file reads.

```powershell
[Environment]::SetEnvironmentVariable("PYTHONUTF8", "1", "User")
```

## 3. Virtual environment and the CLI

```powershell
python -m venv .venv
```

```powershell
.\.venv\Scripts\Activate.ps1
```

```powershell
python -m pip install -e .
```

```powershell
reels doctor
```

## 4. Speech-to-text on the GPU (Phase 0 measurement)

```powershell
python -m pip install -e ".[asr]"
```

This installs faster-whisper plus the NVIDIA cuBLAS and cuDNN 9 libraries as pip
packages. `reels` adds their DLL folders at startup, so no CUDA Toolkit install is needed.
If you see `cublas64_12.dll not found`, run `reels doctor`: it reports which DLL folder is missing.

## 5. Node packages (Phase 5, HyperFrames)

Node 22 or newer is already installed. If Windows **Smart App Control** blocks the `sharp`
library, `reels doctor` records it and inserts are turned off until you allow it.

## 6. GPU matting (Phase 7 only)

Install `onnxruntime-gpu` only. Never install it next to `onnxruntime` or
`onnxruntime-directml`, since they overwrite each other.

## Disk

Keep at least 10 GB free for models, caches and renders.
