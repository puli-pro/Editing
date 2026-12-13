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


def ranked_moments(segments, faces: dict, limit: int = 8) -> list[tuple[float, int, float, dict]]:
    """Candidate cover frames, best first: (score, segment index, source time, face). See best_moment."""
    out = []
    for k, seg in enumerate(segments):
        samples = (faces.get(seg.source) or {}).get("samples", [])
        for s in samples:
            if not seg.start + 0.3 <= s["t"] <= seg.end - 0.3 or len(s.get("faces") or []) != 1:
                continue
            near = [float((n.get("faces") or [{}])[0].get("jaw") or 0) for n in samples
                    if abs(n["t"] - s["t"]) <= 0.4 and len(n.get("faces") or []) == 1]
            f = s["faces"][0]
            out.append((f["w"] * 4 - abs(f["cx"] - 0.5) * 2 - max(near or [1.0]) * 10, k, s["t"], f))
    out.sort(key=lambda c: -c[0])
    # spread the candidates out in time: neighbours of one moment share one expression
    picked: list = []
    for c in out:
        if all(abs(c[2] - q[2]) > 1.0 for q in picked):
            picked.append(c)
        if len(picked) >= limit:
            break
    return picked


def mouth_open_share(img, face: dict) -> float:
    """Share of the mouth area showing teeth (bright, unsaturated) or an open cavity (dark). Some speakers talk
    with lips apart and the jaw nearly closed, so jawOpen alone picked a teeth-showing frame (Video_2 test)."""
    import numpy as np

    h, w = img.shape[:2]
    cx, cy, fw, fh = face["cx"] * w, face["cy"] * h, face["w"] * w, face["h"] * h
    x0, x1 = int(max(0, cx - fw * 0.22)), int(min(w, cx + fw * 0.22))
    y0, y1 = int(max(0, cy + fh * 0.18)), int(min(h, cy + fh * 0.5))
    patch = img[y0:y1, x0:x1].astype(np.float32) / 255
    if patch.size == 0:
        return 1.0
    mx, mn = patch.max(axis=2), patch.min(axis=2)
    luma = patch.mean(axis=2)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    teeth = (luma > 0.62) & (sat < 0.28)
    cavity = luma < 0.12
    return float((teeth | cavity).mean())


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


GRID_CROP_Y = (240, 1680)      # Instagram's profile grid shows the centre 3:4 of a 9:16 cover (1080x1440)


def grid_problems(top: int, height: int, face_box: tuple | None = None) -> list[str]:
    """What the 3:4 profile-grid crop would cut (knowledge base 10.3): the cover line, or the face."""
    a, b = GRID_CROP_Y
    out = []
    if top < a or top + height > b:
        out.append(f"the cover line ({top}-{top + height} px) leaves the 3:4 grid crop ({a}-{b} px)")
    if face_box and (face_box[1] < a - 40 or face_box[3] > b):
        out.append(f"the face ({int(face_box[1])}-{int(face_box[3])} px) is cut by the 3:4 grid crop")
    return out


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
    candidates = ranked_moments(result.segments, faces)
    if len(candidates) > 1:
        # Look at the frames themselves: the most closed mouth among the best-framed candidates wins.
        import numpy as np

        def grab(cand):
            seg_c = result.segments[cand[1]]
            raw = subprocess.run([tool("ffmpeg"), "-v", "error", "-ss", f"{cand[2]:.3f}", "-i", str(project.raw / seg_c.source),
                                  "-frames:v", "1", "-vf", "scale=540:960", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                 capture_output=True).stdout
            p_c = probes[seg_c.source]
            ratio = 540 / p_c["width"], 960 / p_c["height"]
            if len(raw) < 540 * 960 * 3:
                return 1.0
            img = np.frombuffer(raw[:540 * 960 * 3], np.uint8).reshape(960, 540, 3)
            return mouth_open_share(img, cand[3]) if ratio else 1.0

        scored = sorted(((grab(c_), -c_[0], c_) for c_ in candidates), key=lambda x: (round(x[0], 3), x[1]))
        _, _, top = scored[0]
        moment = (top[1], top[2], top[3])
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
        for problem in grid_problems(top, max(56, min(band_px, width_px)) * lines):
            log(f"warning: cover: {problem}")
        from reels.render.insert import theme_tokens

        # The cover speaks the reel's measured theme (the first version kept the old fixed purple).
        values = {**BRAND, **theme_tokens(project, "#AE95FF"),
                  "WORDS_HTML": word_spans(text, emph, stagger=0.0), "FRAME": "frame.png",
                  "FIT_PX": str(max(56, min(band_px, width_px))), "TOP_PX": str(top),
                  "FADE": fade_css(top, max(56, min(band_px, width_px)) * lines)}
        for key, v in values.items():
            page = page.replace("{{" + key + "}}", v)
        (work / "index.html").write_text(page, encoding="utf-8")
        from reels.render.insert import hyperframes_env

        env = hyperframes_env()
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
    grid = out.with_name(out.stem + "-grid.jpg")
    a, b = GRID_CROP_Y
    run([tool("ffmpeg"), "-y", "-v", "error", "-i", str(out), "-vf", f"crop=1080:{b - a}:0:{a}", "-q:v", "3", str(grid)])
    log(f"cover: {seg.source} at {t:.2f} s ({'clearest single face, mouth closed' if moment else 'opening frame'}), "
        f"type by {how}; grid preview {grid.name} (check it: the profile grid shows only this 3:4 crop)")
    return out
