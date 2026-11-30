"""Deterministic checks on a finished render. No tokens: FFmpeg, ffprobe and arithmetic.

Each check returns a Finding list. `level` is "fail" (must fix before posting) or "warn".
`fix` names a whitelisted qa_patch change that can repair it automatically, if any.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

from reels.ff import ffprobe_json, run, tool


@dataclass
class Finding:
    check: str
    level: str            # "fail" | "warn" | "pass"
    message: str
    data: dict = field(default_factory=dict)
    fix: dict | None = None


def _rate(text: str | None) -> float:
    try:
        return float(Fraction(text)) if text and text != "0/0" else 0.0
    except (ValueError, ZeroDivisionError):
        return 0.0


# --- spec --------------------------------------------------------------------------


def check_spec(render: Path, platform: dict) -> list[Finding]:
    data = ffprobe_json(render)
    out = platform.get("output") or {}
    v = next((s for s in data["streams"] if s["codec_type"] == "video"), {})
    a = next((s for s in data["streams"] if s["codec_type"] == "audio"), {})
    found: list[Finding] = []

    def need(ok: bool, name: str, msg: str, **d):
        found.append(Finding("spec", "pass" if ok else "fail", msg if not ok else f"{name} ok", d))

    w, h = int(v.get("width", 0)), int(v.get("height", 0))
    need((w, h) == (out.get("width", 1080), out.get("height", 1920)), "size",
         f"size is {w}x{h}, platform needs {out.get('width', 1080)}x{out.get('height', 1920)}", width=w, height=h)
    r, avg = _rate(v.get("r_frame_rate")), _rate(v.get("avg_frame_rate"))
    fps = out.get("fps", 30)
    need(abs(r - fps) < 0.01 and abs(avg - fps) < 0.05, "frame rate",
         f"frame rate is {avg:.3f} (stream {r:.3f}); platform needs constant {fps}", r=r, avg=avg)
    need(v.get("codec_name") == out.get("video_codec", "h264"), "video codec",
         f"video codec is {v.get('codec_name')}, needs {out.get('video_codec', 'h264')}")
    need(v.get("pix_fmt") == out.get("pix_fmt", "yuv420p"), "pixel format",
         f"pixel format is {v.get('pix_fmt')}, needs {out.get('pix_fmt', 'yuv420p')}")
    need(a.get("codec_name") == out.get("audio_codec", "aac"), "audio codec",
         f"audio codec is {a.get('codec_name')}, needs {out.get('audio_codec', 'aac')}")
    need(int(a.get("sample_rate", 0) or 0) == out.get("audio_rate", 48000), "audio rate",
         f"audio sample rate is {a.get('sample_rate')}, needs {out.get('audio_rate', 48000)}")

    duration = float(data["format"].get("duration", 0))
    length = platform.get("length_seconds") or {}
    if duration > length.get("max", 180):
        found.append(Finding("spec", "fail", f"length {duration:.1f} s is over the platform maximum {length['max']} s"))
    elif not length.get("target", [0, 1e9])[0] <= duration <= length.get("target", [0, 1e9])[1]:
        found.append(Finding("spec", "warn", f"length {duration:.1f} s is outside the {length.get('target')} s target"))
    mbps = float(data["format"].get("bit_rate", 0) or 0) / 1e6
    hi = (out.get("bitrate_mbps") or [0, 16])[-1]
    if mbps > hi * 1.1:
        found.append(Finding("spec", "warn", f"bitrate {mbps:.1f} Mb/s is above {hi} Mb/s", {"mbps": round(mbps, 2)}))
    return found


# --- loudness ------------------------------------------------------------------------


def measure_loudness(render: Path) -> dict:
    log = run([tool("ffmpeg"), "-hide_banner", "-nostats", "-i", str(render), "-af", "ebur128=peak=true",
               "-f", "null", "-"])
    summary = log[log.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+) LUFS", summary)
    tp = re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", summary)
    return {"integrated_lufs": float(i.group(1)) if i else None,
            "true_peak_dbtp": float(tp.group(1)) if tp and tp.group(1) != "-inf" else None}


def check_loudness(render: Path, platform: dict) -> list[Finding]:
    target = platform.get("loudness") or {}
    goal, tol, peak_max = target.get("integrated_lufs", -14), target.get("tolerance", 1), target.get("true_peak_dbtp", -1)
    m = measure_loudness(render)
    found = []
    lufs, tp = m["integrated_lufs"], m["true_peak_dbtp"]
    if lufs is None:
        return [Finding("loudness", "fail", "could not measure loudness (silent audio?)", m)]
    if abs(lufs - goal) > tol:
        # The fix is a change relative to whatever patch is already in effect; the fix loop adds
        # it to the patch and refuses totals beyond the +/-3 dB whitelist.
        found.append(Finding("loudness", "fail", f"loudness {lufs:.1f} LUFS, target {goal} +/- {tol}", m,
                             fix={"gain_db_delta": round(goal - lufs, 1)}))
    else:
        found.append(Finding("loudness", "pass", f"loudness {lufs:.1f} LUFS", m))
    if tp is not None and tp > peak_max + 0.5:
        found.append(Finding("loudness", "fail", f"true peak {tp:.1f} dBTP is above {peak_max}", m))
    return found


# --- caption geometry and faces ------------------------------------------------------------


def parse_ass_events(ass_path: Path) -> list[tuple[float, float]]:
    """(start, end) of every Dialogue event, in seconds."""
    def secs(t: str) -> float:
        h, m, s = t.split(":")
        return int(h) * 3600 + int(m) * 60 + float(s)
    out = []
    for line in ass_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("Dialogue:"):
            parts = line.split(",", 3)
            out.append((secs(parts[1]), secs(parts[2])))
    return out


def caption_boxes(ass_path: Path, fonts_dir: str, times: list[float], width: int = 1080,
                  height: int = 1920) -> list[tuple[float, tuple[int, int, int, int] | None]]:
    """Render the caption layer alone on a flat grey canvas and measure where the ink is.

    This measures what libass actually drew (font, wrapping, outline), not an estimate.
    Returns (time, (x0, y0, x1, y1)) per time, or None where no caption is visible.
    """
    import numpy as np

    if not times:
        return []
    out = []
    # Batches: one select() term per card made FFmpeg's expression parser run out of memory on a
    # 64 s reel with ~250 cards (found on the creator's first clip).
    for i in range(0, len(times), CAPTION_BATCH):
        out += _caption_boxes_batch(ass_path, fonts_dir, times[i:i + CAPTION_BATCH], width, height)
    return out


CAPTION_BATCH = 60


def _caption_boxes_batch(ass_path: Path, fonts_dir: str, times: list[float], width: int,
                         height: int) -> list[tuple[float, tuple[int, int, int, int] | None]]:
    import numpy as np

    fps = 30
    frames = [int(round(t * fps)) for t in times]
    duration = max(times) + 0.5
    sel = "+".join(f"eq(n\\,{f})" for f in frames)
    proc = subprocess.run(
        [tool("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", f"color=c=0x808080:s={width}x{height}:r={fps}:d={duration:.2f}",
         "-vf", f"ass=filename={ass_path.name}:fontsdir={fonts_dir}:shaping=complex,select='{sel}'",
         "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
        cwd=ass_path.parent, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.decode("utf-8", "replace")[-500:])
    buf = np.frombuffer(proc.stdout, dtype=np.uint8)
    n = len(buf) // (width * height)
    # Two cards can share a frame number; select() emits it once, so map frames back to times.
    unique = sorted(set(frames))
    boxes: dict[int, tuple[int, int, int, int] | None] = {}
    for k in range(min(n, len(unique))):
        img = buf[k * width * height:(k + 1) * width * height].reshape(height, width)
        ys, xs = np.nonzero(np.abs(img.astype(np.int16) - 128) > 24)
        boxes[unique[k]] = (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())) if len(xs) else None
    return [(t, boxes.get(f)) for t, f in zip(times, frames)]


def faces_in_output(render_info: dict, faces: dict, probes: dict, width: int = 1080,
                    height: int = 1920) -> list[tuple[float, tuple[int, int, int, int]]]:
    """Map every sampled face onto the output frame: through each segment's crop and timeline."""
    out = []
    offset = 0.0
    for seg in render_info["segments"]:
        dur = seg["end"] - seg["start"]
        src = probes[seg["source"]]
        c = seg["crop"]
        sx, sy = width / c["w"], height / c["h"]
        for sample in (faces.get(seg["source"]) or {}).get("samples", []):
            if not seg["start"] <= sample["t"] <= seg["end"]:
                continue
            for f in sample.get("faces") or [sample]:
                fx0 = (f["cx"] - f["w"] / 2) * src["width"]
                fy0 = (f["cy"] - f["h"] / 2) * src["height"]
                fx1, fy1 = fx0 + f["w"] * src["width"], fy0 + f["h"] * src["height"]
                box = ((fx0 - c["x"]) * sx, (fy0 - c["y"]) * sy, (fx1 - c["x"]) * sx, (fy1 - c["y"]) * sy)
                if box[2] < 0 or box[0] > width or box[3] < 0 or box[1] > height:
                    continue                                  # face is outside this crop
                out.append((offset + sample["t"] - seg["start"], tuple(int(v) for v in box)))
        offset += dur
    return out


def _overlap_share(face: tuple, cap: tuple) -> float:
    ix = max(0, min(face[2], cap[2]) - max(face[0], cap[0]))
    iy = max(0, min(face[3], cap[3]) - max(face[1], cap[1]))
    area = max(1, (face[2] - face[0]) * (face[3] - face[1]))
    return ix * iy / area


def covers_face(face: tuple, cap: tuple) -> bool:
    """A caption covers a face when it crosses the face's core (eyes to chin) over at least 30%
    of the face's width. Area share is the wrong measure: a 52 px caption band straight across
    the eyes of a large face covers under 10% of its area."""
    fx0, fy0, fx1, fy1 = face
    core_top = fy0 + 0.2 * (fy1 - fy0)            # skip the top of the head
    ix = max(0, min(fx1, cap[2]) - max(fx0, cap[0]))
    crosses_core = cap[1] < fy1 and cap[3] > core_top
    return crosses_core and ix >= 0.3 * max(1, fx1 - fx0)


def check_captions(render_info: dict, platform: dict, faces: dict, probes: dict, fonts_dir: str) -> list[Finding]:
    ass = render_info.get("captions_ass")
    if not ass or not Path(ass).exists():
        return [Finding("captions", "warn", "no caption file recorded for this render; geometry not checked")]
    events = parse_ass_events(Path(ass))
    mids = sorted({round((s + e) / 2, 2) for s, e in events if e - s > 0.05})
    boxes = [(t, b) for t, b in caption_boxes(Path(ass), fonts_dir, mids) if b]
    zone = platform.get("safe_zone") or {"x": [65, 1015], "y": [270, 1250]}
    found: list[Finding] = []

    outside = [(t, b) for t, b in boxes
               if b[0] < zone["x"][0] - 4 or b[2] > zone["x"][1] + 4 or b[1] < zone["y"][0] - 4 or b[3] > zone["y"][1] + 4]
    if outside:
        t, b = outside[0]
        wide = any(b[0] < zone["x"][0] - 4 or b[2] > zone["x"][1] + 4 for _, b in outside)
        found.append(Finding("safe zone", "fail", f"{len(outside)} caption card(s) leave the safe zone (first at {t:.1f} s, box {b})",
                             {"cards": len(outside)}, fix={"words_per_card": 2} if wide else None))
    else:
        found.append(Finding("safe zone", "pass", f"all {len(boxes)} caption cards inside the safe zone"))

    face_boxes = faces_in_output(render_info, faces, probes)
    hits = []
    for t, cap in boxes:
        near = [fb for ft, fb in face_boxes if abs(ft - t) <= 0.35]
        covered = [fb for fb in near if covers_face(fb, cap)]
        if covered:
            hits.append((t, round(max(_overlap_share(fb, cap) for fb in covered), 2)))
    if hits:
        found.append(Finding("face overlap", "fail",
                             f"captions cross a face in {len(hits)} card(s) (first at {hits[0][0]:.1f} s). "
                             f"Change the plan: less zoom, or a center that puts the face higher",
                             {"cards": hits[:10]}))
    else:
        found.append(Finding("face overlap", "pass", f"no caption covers a face ({len(face_boxes)} face samples checked)"))
    return found
