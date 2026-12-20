"""Smart reframing for any aspect ratio: where to cut a window from each segment so the subject stays in it.

The 9:16 render frames each segment from the speaker's face and eyes (render/graph.crop_for, the eye-line grid). This
module does the same job for any output shape (9:16, 4:5, 1:1, 16:9) from the same measurements (analysis/faces.json):

- the subject is the union of the faces the speaker detection keeps (the speaker, and a second person when both are
  in frame), widened to head-and-shoulders (a face is a third of what a viewer needs to see of a person)
- the window is the largest one of that shape the source holds, placed so the subject's eyes sit on the shape's own
  eye-line (higher in a tall frame, nearer the middle in a wide one) and centred across the subject, then clamped
- when the subject moves within a segment, the window follows like an operator would: it holds still while the subject
  stays inside a dead zone around the framing, and only when the subject leaves it glides (an eased key, never a
  linear crawl) just far enough to bring them back; a move too small to matter is dropped (a locked frame beats a
  nervous one)
- each window is scored: the share of the subject inside it (1.0 = all of the head and shoulders); when a shape
  cannot hold the subject (16:9 from a portrait take keeps the face and loses the shoulders) the segment says so and
  suggests `fit: pad` (the whole picture on a soft, blurred fill of itself) instead of a crop that cuts the person

`reels reframe <slug> --aspect 1:1` writes analysis/reframe_1x1.json and a contact sheet of the framed stills
(analysis/reframe_1x1.jpg) to judge before any render. The 9:16 reel itself keeps render/graph.py's framing.
"""

from __future__ import annotations

import statistics

ASPECTS = {"9:16": (9, 16), "4:5": (4, 5), "1:1": (1, 1), "16:9": (16, 9)}
EYE_LINE = {"9:16": 0.355, "4:5": 0.38, "1:1": 0.4, "16:9": 0.42}   # where the eyes sit, by shape (rule of thirds-ish)
BODY_W, BODY_H = 2.6, 3.2      # head-and-shoulders from a face box: this many face widths across, heights down
MIN_MOVE = 0.03                 # a path that moves less than this share of the window is held still
DEAD_ZONE = 0.06                # the subject may wander this share of the window before the window follows
FOLLOW_EASE = "ease-in-out"     # how a follow move starts and lands (library/creative/easings.yaml)
KEPT_MIN = 0.8                  # a window keeping less of the head-and-shoulders than this suggests padding instead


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
        return {**res, "path": [], "how": "no face: centred", "fit": "crop"}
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
        return _fit({**still, "path": [], "how": "subject holds still: locked window"}, src_w, src_h)
    path = follow_path(pts, still, start)
    kept = min(p["kept"] or 0 for _, p in pts)
    out = {**still, "path": path, "kept": round(kept, 3),
           "how": "subject moves: the window follows on eased keys, holding inside a dead zone"}
    if not path:
        out["how"] = "subject stays inside the dead zone: locked window"
    return _fit(out, src_w, src_h)


def follow_path(pts: list, still: dict, start: float = 0.0) -> list:
    """[[t, x, y, ease], ...]: the window holds while the subject's ideal window stays within DEAD_ZONE of where the
    window is, and glides (eased) to bring it back to the edge of the zone when it leaves. Samples are median-filtered
    first, so one bad face detection never moves the frame."""
    xs = [p["x"] for _, p in pts]
    ys = [p["y"] for _, p in pts]
    med = lambda v, i: statistics.median(v[max(0, i - 1):i + 2])                       # noqa: E731
    xs = [med(xs, i) for i in range(len(xs))]
    ys = [med(ys, i) for i in range(len(ys))]
    dz_x, dz_y = DEAD_ZONE * still["w"], DEAD_ZONE * still["h"]
    cx, cy = xs[0], ys[0]
    keys = [[round(pts[0][0], 3), int(cx) // 2 * 2, int(cy) // 2 * 2, FOLLOW_EASE]]
    for (t, _), x, y in zip(pts[1:], xs[1:], ys[1:]):
        nx = cx if abs(x - cx) <= dz_x else x - dz_x * (1 if x > cx else -1)
        ny = cy if abs(y - cy) <= dz_y else y - dz_y * (1 if y > cy else -1)
        if (nx, ny) != (cx, cy) and t - keys[-1][0] >= 0.5:
            keys.append([round(t, 3), int(nx) // 2 * 2, int(ny) // 2 * 2, FOLLOW_EASE])
            cx, cy = nx, ny
    span_x = max(k[1] for k in keys) - min(k[1] for k in keys)
    span_y = max(k[2] for k in keys) - min(k[2] for k in keys)
    if len(keys) < 2 or max(span_x / still["w"], span_y / still["h"]) < MIN_MOVE:
        return []
    return keys


def _fit(seg: dict, src_w: int, src_h: int) -> dict:
    """Suggest padding when the crop cannot hold the subject: the whole source fills one side of the window already."""
    kept = seg.get("kept")
    if kept is not None and kept < KEPT_MIN:
        seg["fit"] = "pad"
        seg["fit_why"] = (f"this shape keeps {kept:.0%} of the head and shoulders: show the whole picture on a blurred "
                          f"fill of itself (fit: pad) instead of cutting the person")
    else:
        seg["fit"] = "crop"
    return seg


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
    pads = [s["id"] for s in segs if s.get("fit") == "pad"]
    doc = {"aspect": aspect, "segments": segs, "subject_kept_min": min(kept) if kept else None, "pad_suggested": pads}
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
