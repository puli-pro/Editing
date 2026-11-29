"""qa/sheet.jpg: the one image Claude looks at (via the frame-qa subagent).

12 frames in a 4x3 grid at 270x480 each (1080x1440 total, about 2,000 image tokens), taken at
caption midpoints spread across the reel. Each frame shows the platform safe zone as a thin
cyan outline, so caption and face placement can be judged at a glance.
"""

from __future__ import annotations

from pathlib import Path

from reels.ff import run, tool
from reels.project import Project
from reels.qa.checks import parse_ass_events

COLS, ROWS = 4, 3
TILE_W, TILE_H = 270, 480


def pick_times(info: dict | None, duration: float, n: int = COLS * ROWS) -> list[float]:
    mids: list[float] = []
    if info and info.get("captions_ass") and Path(info["captions_ass"]).exists():
        mids = [(s + e) / 2 for s, e in parse_ass_events(Path(info["captions_ass"])) if e - s > 0.1]
    if len(mids) < n:
        return [duration * (k + 0.5) / n for k in range(n)]
    step = len(mids) / n
    return [mids[int(k * step)] for k in range(n)]


def build_sheet(project: Project, render: Path, info: dict | None, platform: dict) -> Path | None:
    duration = float((info or {}).get("duration") or 0) or None
    if duration is None:
        from reels.ff import ffprobe_json

        duration = float(ffprobe_json(render)["format"]["duration"])
    times = pick_times(info, duration)
    frames = sorted({int(t * 30) for t in times})
    z = platform.get("safe_zone") or {"x": [65, 1015], "y": [270, 1250]}
    sx, sy = TILE_W / 1080, TILE_H / 1920
    box = (f"drawbox=x={int(z['x'][0] * sx)}:y={int(z['y'][0] * sy)}:w={int((z['x'][1] - z['x'][0]) * sx)}:"
           f"h={int((z['y'][1] - z['y'][0]) * sy)}:color=cyan@0.8:t=1")
    sel = "+".join(f"eq(n\\,{f})" for f in frames)
    out = project.root / "qa" / "sheet.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    run([tool("ffmpeg"), "-y", "-v", "error", "-i", str(render), "-vf",
         f"select='{sel}',scale={TILE_W}:{TILE_H},{box},tile={COLS}x{ROWS}:padding=6:color=0x1A1A1A",
         "-frames:v", "1", "-q:v", "3", str(out)])
    return out
