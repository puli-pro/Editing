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

## 3. uv, the environment and the CLI

The project uses [uv](https://docs.astral.sh/uv/). `uv.lock` pins every package version,
so every machine gets the same environment.

```powershell
winget install --id astral-sh.uv -e --source winget
```

```powershell
uv sync --extra asr
```

```powershell
uv run reels doctor
```

`uv sync --extra asr` creates `.venv` and installs faster-whisper plus the NVIDIA cuBLAS and
cuDNN 9 libraries as pip packages (about 15 minutes the first time, mostly downloads).
`reels` adds their DLL folders at startup, so no CUDA Toolkit install is needed. If you see
`cublas64_12.dll not found`, run `uv run reels doctor`: it reports which DLL folder is missing.

`pyproject.toml` sets `tool.uv.required-environments` to Windows, because the newest
`nvidia-cublas-cu12` ships Linux wheels only. Keep that line.

## 4. NVIDIA driver for NVENC

FFmpeg 9.1 needs NVIDIA driver **610 or newer** for GPU encoding (NVENC API 13.1).
Driver 581.95 gives "Driver does not support the required nvenc API version", and renders
fall back to the CPU. Update through the NVIDIA app or nvidia.com/drivers, then run
`uv run reels doctor` again.

## 5. Node packages (Phase 5, HyperFrames)

Node 22 or newer is already installed. If Windows **Smart App Control** blocks the `sharp`
library, `reels doctor` records it and inserts are turned off until you allow it.

## 6. GPU matting (Phase 7 only)

Install `onnxruntime-gpu` only. Never install it next to `onnxruntime` or
`onnxruntime-directml`, since they overwrite each other.

## Disk

Keep at least 10 GB free for models, caches and renders.
