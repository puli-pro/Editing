"""Smart reframing for any aspect ratio: where to cut a window from each segment so the subject stays in it.

The 9:16 render frames each segment from the speaker's face and eyes (render/graph.crop_for, the eye-line grid). This
module does the same job for any output shape (9:16, 4:5, 1:1, 16:9) from the same measurements (analysis/faces.json):

- the subject is the union of the faces the speaker detection keeps (the speaker, and a second person when both are
  in frame), widened to head-and-shoulders (a face is a third of what a viewer needs to see of a person)
- the window is the largest one of that shape the source holds, placed so the subject's eyes sit on the shape's own
  eye-line (higher in a tall frame, nearer the middle in a wide one) and centred across the subject, then clamped
- when the subject moves within a segment, the window follows on a smoothed path with an eased glide (no jitter), and
  the move is dropped when it is too small to matter (a locked frame beats a nervous one)
- each window is scored: the share of the subject inside it (1.0 = all of the head and shoulders)

`reels reframe <slug> --aspect 1:1` writes analysis/reframe_1x1.json and a contact sheet of the framed stills
(analysis/reframe_1x1.jpg) to judge before any render. The 9:16 reel itself keeps render/graph.py's framing.
"""

from __future__ import annotations

import statistics

ASPECTS = {"9:16": (9, 16), "4:5": (4, 5), "1:1": (1, 1), "16:9": (16, 9)}
EYE_LINE = {"9:16": 0.355, "4:5": 0.38, "1:1": 0.4, "16:9": 0.42}   # where the eyes sit, by shape (rule of thirds-ish)
BODY_W, BODY_H = 2.6, 3.2      # head-and-shoulders from a face box: this many face widths across, heights down
MIN_MOVE = 0.03                 # a path that moves less than this share of the window is held still


def parse_aspect(text: str) -> tuple[int, int]:
    if text in ASPECTS:
        return ASPECTS[text]
    a, b = text.replace("x", ":").split(":")
    return int(a), int(b)


def window(src_w: int, src_h: int, aw: int, ah: int) -> tuple[int, int]:
    """The largest window of shape aw:ah inside the source, in even pixels."""
    if src_w / src_h >= aw / ah:
        h = src_h
        w = h * aw / ah
    else:
        w = src_w
        h = w * ah / aw
    return int(w) // 2 * 2, int(h) // 2 * 2


def subject_box(faces: list[dict]) -> tuple[float, float, float, float, float] | None:
    """(x0, y0, x1, y1, eye_y) of head-and-shoulders around the given faces, in source shares."""
    if not faces:
        return None
    xs0, ys0, xs1, ys1, eyes = [], [], [], [], []
    for f in faces:
        cx, cy, w, h = f["cx"], f["cy"], f["w"], f["h"]
        xs0.append(cx - w * BODY_W / 2)
        xs1.append(cx + w * BODY_W / 2)
        ys0.append(cy - h * 0.75)                   # the hair above the face box
        ys1.append(cy + h * BODY_H)
        eye = f.get("eye") if isinstance(f.get("eye"), dict) else None
        eyes.append(eye["y"] if eye else f.get("eye_y", cy - h * 0.12))
    return min(xs0), min(ys0), max(xs1), max(ys1), statistics.median(eyes)


def place(src_w: int, src_h: int, box, aspect: str) -> dict:
    """The window for one subject box: eyes on the shape's eye-line, centred across, clamped; with its subject score."""
    aw, ah = parse_aspect(aspect)
    w, h = window(src_w, src_h, aw, ah)
    if box is None:
        return {"x": (src_w - w) // 2 // 2 * 2, "y": (src_h - h) // 2 // 2 * 2, "w": w, "h": h, "kept": None}
    x0, y0, x1, y1, ey = box
    line = EYE_LINE.get(aspect, 0.38)
    x = (x0 + x1) / 2 * src_w - w / 2
    y = ey * src_h - h * line
    y = min(y, y0 * src_h)                       # never cut the top of the head
    x = min(max(x, 0), src_w - w)
    y = min(max(y, 0), src_h - h)
    bx0, by0, bx1, by1 = x0 * src_w, y0 * src_h, x1 * src_w, y1 * src_h
    inter = max(0.0, min(bx1, x + w) - max(bx0, x)) * max(0.0, min(by1, y + h) - max(by0, y))
    area = max((bx1 - bx0) * (by1 - by0), 1.0)
    return {"x": int(x) // 2 * 2, "y": int(y) // 2 * 2, "w": w, "h": h, "kept": round(min(1.0, inter / area), 3)}


def _faces_at(face_info: dict, t0: float, t1: float) -> list[list[dict]]:
    """Face lists per sample inside [t0, t1] from analysis/faces.json (one take)."""
    out = []
    for smp in face_info.get("samples") or []:
        t = smp.get("t", 0)
        if t0 <= t <= t1:
            fs = []
            for f in smp.get("faces") or []:
                if all(k in f for k in ("cx", "cy", "w", "h")):
                    fs.append(f)
                elif "box" in f:                         # [x, y, w, h] shares
                    bx, by, bw, bh = f["box"]
                    fs.append({"cx": bx + bw / 2, "cy": by + bh / 2, "w": bw, "h": bh, **({"eye_y": f["eye_y"]} if "eye_y" in f else {})})
            if fs:
                out.append((t, fs))
    return out


def plan_segment(src_w: int, src_h: int, face_info: dict, start: float, end: float, aspect: str) -> dict:
    """One segment's framing for `aspect`: a still window, or a smoothed path when the subject really moves."""
    samples = _faces_at(face_info or {}, start, end)
    if not samples:
        res = place(src_w, src_h, None, aspect)
        return {**res, "path": [], "how": "no face: centred"}
    # The biggest face is the subject; a second face near its size is in the shot too (an interview).
    boxes = []
    for t, fs in samples:
        fs = sorted(fs, key=lambda f: -f["w"] * f["h"])
        keep = [f for f in fs if f["w"] * f["h"] >= 0.45 * fs[0]["w"] * fs[0]["h"]][:2]
        boxes.append((t, subject_box(keep)))
    still = place(src_w, src_h, tuple(statistics.median(b[i] for _, b in boxes) for i in range(5)), aspect)
    pts = [(t - start, place(src_w, src_h, b, aspect)) for t, b in boxes]
    span_x = max(p["x"] for _, p in pts) - min(p["x"] for _, p in pts)
    span_y = max(p["y"] for _, p in pts) - min(p["y"] for _, p in pts)
    if max(span_x / still["w"], span_y / still["h"]) < MIN_MOVE or len(pts) < 3:
        return {**still, "path": [], "how": "subject holds still: locked window"}
    # Smooth (median of 3, then average of 3) and keep a key every ~0.5 s: an eased glide, never jitter.
    xs = [p["x"] for _, p in pts]
    ys = [p["y"] for _, p in pts]
    med = lambda v, i: statistics.median(v[max(0, i - 1):i + 2])                       # noqa: E731
    xs = [med(xs, i) for i in range(len(xs))]
    ys = [med(ys, i) for i in range(len(ys))]
    path, last_t = [], -1.0
    for (t, _), x, y in zip(pts, xs, ys):
        if t - last_t >= 0.5:
            path.append([round(t, 3), int(x) // 2 * 2, int(y) // 2 * 2])
            last_t = t
    kept = min(p["kept"] or 0 for _, p in pts)
    return {**still, "path": path, "kept": round(kept, 3), "how": "subject moves: the window follows on an eased path"}


def plan(project, aspect: str) -> dict:
    """Every segment's window for `aspect` (analysis/reframe_<aspect>.json)."""
    from reels.plan.load import load_and_validate

    parse_aspect(aspect)
    _, result, _, _ = load_and_validate(project)
    probes = project.read_json(project.analysis / "probe.json")
    faces_p = project.analysis / "faces.json"
    faces = project.read_json(faces_p) if faces_p.exists() else {}
    segs = []
    for s in result.segments:
        p = probes[s.source]
        r = plan_segment(int(p["width"]), int(p["height"]), faces.get(s.source) or {}, s.start, s.end, aspect)
        segs.append({"id": s.id, "source": s.source, "start": s.start, "end": s.end, **r})
    kept = [s["kept"] for s in segs if s.get("kept") is not None]
    doc = {"aspect": aspect, "segments": segs, "subject_kept_min": min(kept) if kept else None}
    name = aspect.replace(":", "x")
    project.write_json(project.analysis / f"reframe_{name}.json", doc)
    return doc


def sheet(project, doc: dict, cols: int = 4, tile_h: int = 360) -> str | None:
    """A contact sheet of each segment's middle frame cut to the planned window (stills, never a render)."""
    import subprocess

    import numpy as np

    from reels.ff import tool

    tiles = []
    for s in doc["segments"][:16]:
        t = (s["start"] + s["end"]) / 2
        x, y = s["x"], s["y"]
        if s.get("path"):
            mid = min(s["path"], key=lambda p: abs(p[0] - (t - s["start"])))
            x, y = mid[1], mid[2]
        tw = int(tile_h * s["w"] / s["h"]) // 2 * 2
        raw = subprocess.run([tool("ffmpeg"), "-v", "error", "-ss", f"{t:.3f}", "-i", str(project.raw / s["source"]),
                              "-frames:v", "1", "-vf", f"crop={s['w']}:{s['h']}:{x}:{y},scale={tw}:{tile_h}",
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        if len(raw) >= tw * tile_h * 3:
            tiles.append(np.frombuffer(raw[:tw * tile_h * 3], np.uint8).reshape(tile_h, tw, 3))
    if not tiles:
        return None
    tw = max(t.shape[1] for t in tiles)
    rows = []
    for i in range(0, len(tiles), cols):
        row = [np.pad(t, ((0, 0), (0, tw - t.shape[1] + 8), (0, 0)), constant_values=24) for t in tiles[i:i + cols]]
        while len(row) < cols:
            row.append(np.full((tile_h, tw + 8, 3), 24, np.uint8))
        rows.append(np.pad(np.concatenate(row, 1), ((0, 8), (0, 0), (0, 0)), constant_values=24))
    img = np.concatenate(rows, 0)
    out = project.analysis / f"reframe_{doc['aspect'].replace(':', 'x')}.jpg"
    h, w, _ = img.shape
    subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                    "-i", "-", "-frames:v", "1", str(out)], input=img.tobytes(), check=True)
    return str(out)
