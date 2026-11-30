"""`reels refs sheet <ref-id>`: the one image the ref-analyst subagent sees.

Row 1: the hook, 12 frames at 0.25 s spacing (0.0-2.75 s): how the reel opens.
Rows 2-3: up to 4 cuts as triplets (0.25 s before / just after / 0.4 s after): how it cuts and what
changes across a cut (framing, zoom, text). Every frame is labelled with its time.
1080 px wide, about 800 px tall: under the ~4.8k-token image cap.
"""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

from reels.ff import run, tool
from reels.paths import find_repo_root
from reels.refs.measure import ref_dir, ref_video

HOOK_W, HOOK_H = 90, 160
TRIP_W, TRIP_H = 180, 320


def key_cuts(cuts: list[float], duration: float, n: int = 4) -> list[float]:
    """The first cut (it shapes the hook) plus cuts spread across the rest of the reel."""
    usable = [c for c in cuts if 0.3 <= c <= duration - 0.5]
    if len(usable) <= n:
        return usable
    picks = [usable[0]]
    rest = usable[1:]
    step = len(rest) / (n - 1)
    picks += [rest[int(step * k + step / 2)] for k in range(n - 1)]
    return sorted(set(picks))


def build_sheet(ref_id: str) -> Path:
    d = ref_dir(ref_id)
    video = ref_video(d)
    measured_path = d / "measured.json"
    if not measured_path.exists():
        raise FileNotFoundError(f"Run `uv run reels refs analyze {ref_id}` first.")
    m = json.loads(measured_path.read_text(encoding="utf-8"))
    duration = m["duration_s"]
    hook = [round(0.25 * k, 2) for k in range(12) if 0.25 * k < duration]
    cuts = key_cuts(m["cut_times"], duration)
    trips = [(max(c - 0.25, 0.0), c + 0.04, min(c + 0.4, duration - 0.05)) for c in cuts]

    tmp = Path(tempfile.mkdtemp(prefix="refsheet-"))
    try:
        shutil.copy2(find_repo_root() / "fonts" / "Montserrat-ExtraBold.ttf", tmp / "f.ttf")
        files: list[str] = []

        def grab(t: float, w: int, h: int, label: str) -> None:
            name = f"{len(files):02d}.png"
            run([tool("ffmpeg"), "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1", "-vf",
                 f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=0x1A1A1A,"
                 f"drawbox=x=0:y=ih-22:w=iw:h=22:color=black@0.6:t=fill,"
                 f"drawtext=fontfile=f.ttf:text='{label}':fontsize=14:fontcolor=white:x=6:y=h-18", name], cwd=tmp)
            files.append(name)

        for t in hook:
            grab(t, HOOK_W, HOOK_H, f"{t:.2f}s")
        for a, b, c in trips:
            grab(a, TRIP_W, TRIP_H, f"{a:.2f}s before")
            grab(b, TRIP_W, TRIP_H, f"{b:.2f}s CUT")
            grab(c, TRIP_W, TRIP_H, f"{c:.2f}s after")

        inputs = [arg for f in files for arg in ("-i", f)]
        chains, rows = [], []
        n_hook = len(hook)
        pad_hook = 1080 - n_hook * HOOK_W
        chains.append("".join(f"[{i}:v]" for i in range(n_hook)) + f"hstack=inputs={n_hook}"
                      + (f",pad=1080:{HOOK_H}:0:0:color=0x1A1A1A" if pad_hook else "") + "[r0]"
                      if n_hook > 1 else f"[0:v]pad=1080:{HOOK_H}:0:0:color=0x1A1A1A[r0]")
        rows.append("[r0]")
        idx = n_hook
        for r in range(0, len(trips), 2):
            group = list(range(idx, idx + 3 * len(trips[r:r + 2])))
            idx = group[-1] + 1
            label = f"r{len(rows)}"
            stack = "".join(f"[{i}:v]" for i in group) + f"hstack=inputs={len(group)}"
            if len(group) * TRIP_W < 1080:
                stack += f",pad=1080:{TRIP_H}:0:0:color=0x1A1A1A"
            chains.append(stack + f"[{label}]")
            rows.append(f"[{label}]")
        if len(rows) > 1:
            chains.append("".join(rows) + f"vstack=inputs={len(rows)}[out]")
        else:
            chains.append("[r0]null[out]")
        out = d / "sheet.jpg"
        run([tool("ffmpeg"), "-y", "-v", "error", *inputs, "-filter_complex", ";".join(chains), "-map", "[out]",
             "-frames:v", "1", "-q:v", "3", str(out.resolve())], cwd=tmp)
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
