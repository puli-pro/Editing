"""Thin FFmpeg / ffprobe helpers. Always argument lists, never shell strings."""

from __future__ import annotations

import json
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path


class FFmpegError(RuntimeError):
    pass


def tool(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise FFmpegError(f"{name} not found on PATH. Run `uv run reels doctor`.")
    return path


# Windows CreateProcess limit is 32,767 characters; stop early with a clear message instead.
MAX_COMMAND_CHARS = 30000


def run(argv: list[str], cwd: Path | None = None) -> str:
    """Run a program; return stderr+stdout text; raise with the useful tail on failure."""
    length = len(subprocess.list2cmdline(argv))
    if length > MAX_COMMAND_CHARS:
        raise FFmpegError(f"{Path(argv[0]).name} command is {length} characters, over the Windows limit; "
                          "merge some segments in the plan")
    done = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = (done.stdout or "") + (done.stderr or "")
    if done.returncode != 0:
        tail = "\n".join(out.strip().splitlines()[-12:])
        raise FFmpegError(f"{Path(argv[0]).name} failed (exit {done.returncode}):\n{tail}")
    return out


def ffprobe_json(path: Path) -> dict:
    out = subprocess.run(
        [tool("ffprobe"), "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if out.returncode != 0:
        raise FFmpegError(f"ffprobe could not read {path.name}: {out.stderr.strip()[-300:]}")
    return json.loads(out.stdout)


def _rate(text: str | None) -> float:
    try:
        return float(Fraction(text)) if text and text != "0/0" else 0.0
    except (ValueError, ZeroDivisionError):
        return 0.0


def _rotation(stream: dict) -> int:
    for item in stream.get("side_data_list", []) or []:
        if "rotation" in item:
            return int(float(item["rotation"])) % 360
    rotate = (stream.get("tags") or {}).get("rotate")
    return int(rotate) % 360 if rotate else 0


def probe_media(path: Path) -> dict:
    """Facts the pipeline needs about one raw file, in display orientation."""
    data = ffprobe_json(path)
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if video is None:
        raise FFmpegError(f"{path.name} has no video stream")
    if audio is None:
        raise FFmpegError(f"{path.name} has no audio stream; talking-head takes need sound")

    rotation = _rotation(video)
    w, h = int(video["width"]), int(video["height"])
    if rotation in (90, 270):
        w, h = h, w
    fmt_start = float(data.get("format", {}).get("start_time", 0) or 0)
    r_fps, avg_fps = _rate(video.get("r_frame_rate")), _rate(video.get("avg_frame_rate"))
    return {
        "file": path.name,
        "width": w,
        "height": h,
        "rotation": rotation,
        "fps": round(avg_fps or r_fps, 3),
        "vfr": bool(r_fps and avg_fps and abs(r_fps - avg_fps) > 0.01 * r_fps),
        "duration": round(float(data["format"]["duration"]), 3),
        "video_codec": video.get("codec_name"),
        "audio_codec": audio.get("codec_name"),
        "audio_rate": int(audio.get("sample_rate", 0) or 0),
        # FFmpeg shifts filter timestamps so the file starts at 0; the audio stream may
        # start slightly later. Word times are moved by this offset into that timeline.
        "audio_offset": round(float(audio.get("start_time", fmt_start) or fmt_start) - fmt_start, 4),
        "video_offset": round(float(video.get("start_time", fmt_start) or fmt_start) - fmt_start, 4),
    }
