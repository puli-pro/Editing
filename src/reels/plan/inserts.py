"""Inserts: animated overlays (titles, follow buttons, app screens) placed on the reel by word IDs.

An insert is a video file with an alpha channel (ProRes 4444 .mov, the HyperFrames default for
transparent renders, or any other format FFmpeg decodes with alpha). Like segments, inserts never
carry seconds: they start on a spoken word and end on another, so a re-cut moves them with the
words. The file lives in the project's `inserts/` folder; the renderer composites it before the
captions (captions stay on top).

    "inserts": [
      {"id": "follow", "file": "inserts/follow.mov", "from_word": "w_0181", "to_word": "w_0197",
       "x": 0.5, "y": 0.25, "scale": 0.6, "reason": "Follow button while the CTA is spoken"}
    ]

x, y: where the insert's centre sits, as a share of the 1080x1920 frame. scale: insert width as a
share of the frame width (its height follows its own aspect ratio).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from reels.asr.base import Word
from reels.plan.schema import Resolved

OUT_W, OUT_H = 1080, 1920
SCALE_RANGE = (0.1, 1.0)
ALPHA_HINTS = ("yuva", "rgba", "bgra", "argb", "abgr", "gbrap", "ya8", "ya16")


@dataclass
class Insert:
    id: str
    file: str
    start: float      # output timeline seconds (resolved from words at render time)
    end: float
    x: float
    y: float
    scale: float
    reason: str
    width: int = 0    # source size, filled by probe
    height: int = 0


def output_times(segments: list[Resolved], words: list[Word]) -> dict[str, tuple[float, float]]:
    """Where each kept word plays in the finished reel."""
    by_id = {w.id: w for w in words}
    out: dict[str, tuple[float, float]] = {}
    offset = 0.0
    for seg in segments:
        for wid in seg.word_ids:
            w = by_id[wid]
            out[wid] = (offset + max(w.start - seg.start, 0.0), offset + min(w.end - seg.start, seg.duration))
        offset += seg.duration
    return out


def resolve(plan: dict, segments: list[Resolved], words: list[Word], total: float) -> tuple[list[Insert], list[str], list[str]]:
    """Word-anchored inserts -> output times. Returns (inserts, errors, warnings)."""
    errors: list[str] = []
    warnings: list[str] = []
    inserts: list[Insert] = []
    times = output_times(segments, words)
    raw = plan.get("inserts") or []
    if not isinstance(raw, list):
        return [], ["inserts must be a list"], []
    seen: set[str] = set()
    for i, ins in enumerate(raw, 1):
        label = f"insert {i} ({ins.get('id', '?')})"
        iid = ins.get("id")
        if not iid or iid in seen:
            errors.append(f"{label}: needs a unique id")
        seen.add(iid)
        if not str(ins.get("reason", "")).strip():
            errors.append(f"{label}: give a reason for this insert")
        f = str(ins.get("file", ""))
        if not f.startswith("inserts/") or ".." in f:
            errors.append(f"{label}: file must be inside the project's inserts/ folder (got {f!r})")
        a, b = ins.get("from_word"), ins.get("to_word", ins.get("from_word"))
        if a not in times or b not in times:
            errors.append(f"{label}: from_word/to_word must be words kept in the reel (got {a!r}, {b!r})")
            continue
        start, end = times[a][0], times[b][1]
        if end <= start:
            errors.append(f"{label}: to_word plays before from_word")
            continue
        x, y = ins.get("x", 0.5), ins.get("y", 0.5)
        scale = ins.get("scale", 1.0)
        if not (isinstance(x, (int, float)) and isinstance(y, (int, float)) and 0 <= x <= 1 and 0 <= y <= 1):
            errors.append(f"{label}: x and y must be between 0 and 1")
            continue
        if not (isinstance(scale, (int, float)) and SCALE_RANGE[0] <= scale <= SCALE_RANGE[1]):
            errors.append(f"{label}: scale must be {SCALE_RANGE[0]}-{SCALE_RANGE[1]} (share of frame width)")
            continue
        inserts.append(Insert(iid, f, round(start, 3), round(min(end, total), 3), float(x), float(y),
                              float(scale), ins.get("reason", "")))
    for p, q in zip(sorted(inserts, key=lambda k: k.start), sorted(inserts, key=lambda k: k.start)[1:]):
        if q.start < p.end:
            warnings.append(f"inserts {p.id} and {q.id} overlap in time; one covers the other")
    return inserts, errors, warnings


def has_alpha(pix_fmt: str | None) -> bool:
    return bool(pix_fmt) and any(h in pix_fmt for h in ALPHA_HINTS)


def check_files(project_root: Path, inserts: list[Insert], safe_zone: dict | None = None) -> tuple[list[str], list[str]]:
    """Probe each insert file: exists, decodes, has alpha, fits the frame. Fills width/height."""
    from reels.ff import FFmpegError, ffprobe_json

    errors: list[str] = []
    warnings: list[str] = []
    zone = safe_zone or {"x": [65, 1015], "y": [270, 1250]}
    for ins in inserts:
        path = project_root / ins.file
        if not path.is_file():
            errors.append(f"insert {ins.id}: {ins.file} not found")
            continue
        try:
            v = next(s for s in ffprobe_json(path)["streams"] if s.get("codec_type") == "video")
        except (FFmpegError, StopIteration):
            errors.append(f"insert {ins.id}: {ins.file} has no readable video stream")
            continue
        ins.width, ins.height = int(v["width"]), int(v["height"])
        if not has_alpha(v.get("pix_fmt")) and v.get("codec_name") != "vp9":
            errors.append(f"insert {ins.id}: {ins.file} has no alpha channel (pix_fmt {v.get('pix_fmt')}); it "
                          "would cover the video with a solid box. Render it as ProRes 4444 .mov")
            continue
        coverage = visible_share(path)
        if coverage is not None and coverage < 0.02:
            # Found while testing: FFmpeg's drawbox leaves alpha untouched, so a "button" rendered
            # fully transparent and the insert silently showed nothing.
            warnings.append(f"insert {ins.id}: {ins.file} is almost fully transparent at its midpoint "
                            f"({coverage:.0%} visible); check that its background and shapes are painted")
        w, h = box(ins)[2:]
        x0, y0 = box(ins)[:2]
        if x0 < 0 or y0 < 0 or x0 + w > OUT_W or y0 + h > OUT_H:
            errors.append(f"insert {ins.id}: at x {ins.x}, y {ins.y}, scale {ins.scale} it runs off the frame")
        elif x0 < zone["x"][0] or x0 + w > zone["x"][1] or y0 < zone["y"][0] or y0 + h > zone["y"][1]:
            warnings.append(f"insert {ins.id}: partly outside the platform safe zone; app buttons may cover it")
    return errors, warnings


def visible_share(path: Path) -> float | None:
    """Mean alpha (0-1) of the insert's middle frame; None if it cannot be measured."""
    import subprocess

    from reels.ff import ffprobe_json, tool

    try:
        duration = float(ffprobe_json(path)["format"].get("duration") or 0)
        out = subprocess.run([tool("ffmpeg"), "-v", "error", "-ss", f"{duration / 2:.3f}", "-i", str(path),
                              "-frames:v", "1", "-vf", "alphaextract,scale=1:1", "-f", "rawvideo",
                              "-pix_fmt", "gray", "-"], capture_output=True, timeout=60)
    except Exception:
        return None
    return out.stdout[0] / 255 if out.returncode == 0 and out.stdout else None


def box(ins: Insert) -> tuple[int, int, int, int]:
    """(x, y, width, height) of the insert on the 1080x1920 frame, even numbers for yuv420p."""
    w = max(2, int(OUT_W * ins.scale) // 2 * 2)
    h = max(2, int(w * (ins.height / ins.width if ins.width else 1)) // 2 * 2)
    x = int(ins.x * OUT_W - w / 2)
    y = int(ins.y * OUT_H - h / 2)
    return x, y, w, h
