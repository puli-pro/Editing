"""`reels cover <slug> --text "..." [--emph word]`: the Reels grid cover (an image), chosen and set, not left to
Instagram's first frame.

Frame choice, from faces.json (no tokens): a moment inside the reel where exactly one face is seen, large, near the
horizontal centre, with the mouth closed (lowest jawOpen); mid-word frames look like a grimace on the grid. The frame
is cropped exactly as the render frames that moment. The hook line is then set by HyperFrames (real CSS layout, the
same type as the hook card: Inter SemiBold, one word in Instrument Serif and the brand purple) over a soft top fade,
inside the safe zone. Without HyperFrames, FFmpeg sets the line plainly (no accent word: FFmpeg cannot place one
word inside a centred line precisely).
"""

from __future__ import annotations

import html
import shutil
import subprocess
from pathlib import Path

from reels.ff import run, tool
from reels.paths import find_repo_root


def best_moment(segments, faces: dict) -> tuple[int, float, dict] | None:
    """(segment index, source time, face) of the best cover frame, or None if no single face was seen.

    Faces are sampled 3 times a second and a mouth moves faster than that, so the mouth must stay closed across the
    neighbouring samples too (max jawOpen within 0.4 s): the first version picked a low-jaw sample whose frame
    showed an open mouth.
    """
    best, best_score = None, -1e9
    for k, seg in enumerate(segments):
        samples = (faces.get(seg.source) or {}).get("samples", [])
        for s in samples:
            if not seg.start + 0.3 <= s["t"] <= seg.end - 0.3 or len(s.get("faces") or []) != 1:
                continue
            near = [float((n.get("faces") or [{}])[0].get("jaw") or 0) for n in samples
                    if abs(n["t"] - s["t"]) <= 0.4 and len(n.get("faces") or []) == 1]
            f = s["faces"][0]
            score = f["w"] * 4 - abs(f["cx"] - 0.5) * 2 - max(near or [1.0]) * 10
            if score > best_score:
                best, best_score = (k, s["t"], f), score
    return best


def fade_css(top: int, height: int) -> str:
    """A soft dark band centred on the words, so they read on a bright wall or a cream shirt alike."""
    a, b = max(0, top - 260), min(1920, top + height + 260)
    return (f"top: {a}px; height: {b - a}px; background: linear-gradient(rgba(11,11,12,0), rgba(11,11,12,.55) 32%, "
            f"rgba(11,11,12,.55) 68%, rgba(11,11,12,0));")


def text_band(face: dict | None, crop, src_w: int, src_h: int, lines: int) -> tuple[int, int]:
    """(top px, font px) for the cover line: above the head when it fits, else below the chin, never on the face.
    The head zone is the face box plus hair (0.8 face heights above) and 60 px of air, as for inserts."""
    from reels.plan.inserts import face_zone

    safe_top, safe_bottom = 270, 1250
    if not face:
        return 300, 132
    sx, sy = 1080 / crop.w, 1920 / crop.h
    fy0 = ((face["cy"] - face["h"] / 2) * src_h - crop.y) * sy
    fy1 = ((face["cy"] + face["h"] / 2) * src_h - crop.y) * sy
    fx0 = ((face["cx"] - face["w"] / 2) * src_w - crop.x) * sx
    fx1 = ((face["cx"] + face["w"] / 2) * src_w - crop.x) * sx
    zone = face_zone((fx0, fy0, fx1, fy1))
    above = zone[1] - safe_top
    size = int(above / (lines * 1.02))
    if size >= 84:
        size = min(size, 150)
        return int(zone[1] - lines * size * 1.02), size
    below_top = int(zone[3])
    size = min(150, int((safe_bottom - below_top) / (lines * 1.02)))
    return below_top, max(size, 60)


def _ff_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace(":", "\\:").replace("'", "’").replace("%", "\\%")


def make_cover(slug: str, text: str, emph: str | None = None, log=print) -> Path:
    import os

    from reels.plan.load import load_and_validate
    from reels.project import Project, ProjectError
    from reels.render.insert import BRAND, FONTS, word_spans
    from reels.render.run import framing_for

    project = Project.open(slug)
    plan, result, _, _ = load_and_validate(project)
    if not result.ok:
        raise ProjectError("plan has errors; run `uv run reels plan validate`")
    repo = find_repo_root()
    probes = project.read_json(project.analysis / "probe.json")
    faces = project.read_json(project.analysis / "faces.json") if (project.analysis / "faces.json").exists() else {}
    crops, _ = framing_for(result.segments, probes, faces)
    moment = best_moment(result.segments, faces)
    if moment is None:
        k, t, face = 0, result.segments[0].start + min(0.5, result.segments[0].duration / 2), None
    else:
        k, t, face = moment
    c, seg = crops[k], result.segments[k]
    work = project.root / "covers" / "work"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    frame = work / "frame.png"
    run([tool("ffmpeg"), "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", str(project.raw / seg.source), "-frames:v", "1",
         "-vf", f"crop={c.w}:{c.h}:{c.x}:{c.y},scale=1080:1920:flags=lanczos", str(frame)])
    out = project.root / "covers" / f"{slug}-cover.jpg"

    bin_path = repo / "hyperframes" / "node_modules" / ".bin" / ("hyperframes.cmd" if os.name == "nt" else "hyperframes")
    template = repo / "hyperframes" / "templates" / "cover" / "index.html"
    how = "HyperFrames"
    if bin_path.exists() and template.exists():
        for font in FONTS:
            shutil.copy2(repo / "fonts" / font, work / font)
        page = template.read_text(encoding="utf-8")
        p = probes[seg.source]
        lines = 1 if len(text) <= 16 else 2
        top, band_px = text_band(face, c, p["width"], p["height"], lines)
        width_px = int(920 * lines / (0.55 * max(len(text), 1)))      # fit the words across the given lines
        values = {**BRAND, "WORDS_HTML": word_spans(text, emph, stagger=0.0), "FRAME": "frame.png",
                  "FIT_PX": str(max(56, min(band_px, width_px))), "TOP_PX": str(top),
                  "FADE": fade_css(top, max(56, min(band_px, width_px)) * lines)}
        for key, v in values.items():
            page = page.replace("{{" + key + "}}", v)
        (work / "index.html").write_text(page, encoding="utf-8")
        env = {**os.environ, "HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1"}
        proc = subprocess.run([str(bin_path), "render", "--format", "png-sequence", "--fps", "10", "--output", "frames"],
                              cwd=work, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        pngs = sorted((work / "frames").glob("*.png"))
        if proc.returncode == 0 and pngs:
            run([tool("ffmpeg"), "-y", "-v", "error", "-i", str(pngs[-1]), "-q:v", "2", str(out)])
        else:
            how = "FFmpeg (HyperFrames failed)"
    else:
        how = "FFmpeg (no HyperFrames)"
    if how.startswith("FFmpeg"):
        size = min(120, int(900 / (0.55 * max(len(text), 1))))
        run([tool("ffmpeg"), "-y", "-v", "error", "-i", str(frame), "-vf",
             f"drawtext=fontfile={(repo / 'fonts' / 'Inter-SemiBold.ttf').as_posix().replace(':', chr(92) + ':')}:"
             f"text='{_ff_escape(text)}':fontsize={size}:fontcolor=0xF4F4F5:x=(w-text_w)/2:y=330:"
             f"shadowcolor=black@0.5:shadowx=0:shadowy=6", "-q:v", "2", str(out)])
    log(f"cover: {seg.source} at {t:.2f} s ({'clearest single face, mouth closed' if moment else 'opening frame'}), "
        f"type by {how}")
    return out
