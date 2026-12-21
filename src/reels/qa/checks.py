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


# --- caption contrast -----------------------------------------------------------------------

CONTRAST_SAMPLE = 40        # cards measured per reel
MIN_CONTRAST = 2.0          # accent vs background, WCAG ratio; the black outline adds to this
LOW_SHARE_FAIL = 0.25       # this share of low-contrast cards -> add a backing box


def _rel_lum(rgb) -> "np.ndarray | float":
    import numpy as np

    c = np.asarray(rgb, dtype=np.float64) / 255.0
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return lin[..., 0] * 0.2126 + lin[..., 1] * 0.7152 + lin[..., 2] * 0.0722


def check_contrast(render: Path, ass: Path, fonts_dir: str, accent_hex: str, backing: bool) -> list[Finding]:
    """Contrast of the accent colour against what is behind each caption in the finished reel.

    Found on the creator's first clip: the yellow spoken-word highlight read soft over a beige
    shirt (frame review). Background = rendered pixels around the caption with the ink (text plus
    outline, measured from the caption layer alone) masked out.
    """
    import numpy as np

    if backing:
        return [Finding("contrast", "pass", "captions have a backing box")]
    events = parse_ass_events(ass)
    mids = sorted({round((s + e) / 2, 2) for s, e in events if e - s > 0.05})
    if not mids:
        return []
    step = max(1, len(mids) // CONTRAST_SAMPLE)
    times = mids[::step][:CONTRAST_SAMPLE]
    boxes = dict(caption_boxes(ass, fonts_dir, times))
    frames = _frames_rgb(render, times)
    h_lum = np.array([int(accent_hex.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)])
    accent = float(_rel_lum(h_lum))
    low = []
    for t, img in zip(times, frames):
        b = boxes.get(t)
        if b is None or img is None:
            continue
        x0, y0, x1, y1 = b
        pad = 12
        region = img[max(0, y0 - pad):y1 + pad, max(0, x0 - pad):x1 + pad]
        lum = _rel_lum(region)
        # Ink is the brightest (text) and darkest (outline) pixels; keep the middle band.
        bg = lum[(lum > np.percentile(lum, 15)) & (lum < np.percentile(lum, 70))]
        if not bg.size:
            continue
        ratio = (accent + 0.05) / (float(np.median(bg)) + 0.05)
        if ratio < MIN_CONTRAST:
            low.append((t, round(ratio, 2)))
    if not low:
        return [Finding("contrast", "pass", f"accent readable on all {len(times)} sampled cards")]
    share = len(low) / len(times)
    level = "fail" if share >= LOW_SHARE_FAIL else "warn"
    return [Finding("contrast", level, f"accent colour has low contrast on {len(low)} of {len(times)} sampled cards "
                    f"(first at {low[0][0]:.1f} s, ratio {low[0][1]}); light background behind the captions",
                    {"cards": low[:10]}, fix={"caption_backing": True})]


def _frames_rgb(render: Path, times: list[float], width: int = 1080, height: int = 1920) -> list:
    import numpy as np

    frames = [int(round(t * 30)) for t in times]
    unique = sorted(set(frames))
    sel = "+".join(f"eq(n\\,{f})" for f in unique)
    proc = subprocess.run([tool("ffmpeg"), "-v", "error", "-i", str(render), "-vf", f"select='{sel}'",
                           "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
    size = width * height * 3
    got = {f: np.frombuffer(proc.stdout[k * size:(k + 1) * size], dtype=np.uint8).reshape(height, width, 3)
           for k, f in enumerate(unique) if (k + 1) * size <= len(proc.stdout)}
    return [got.get(f) for f in frames]


# --- speech with no caption -----------------------------------------------------------------


def check_uncaptioned(render: Path, timed_words: list, work: Path) -> list[Finding]:
    """Speech an independent detector (Silero VAD) hears in the reel, but no caption covers.
    The drift check cannot see this: it only times the words that exist."""
    from reels.ingest.diagnose import speech_regions, swallowed, uncovered

    wav = work / "qa_speech.wav"
    run([tool("ffmpeg"), "-y", "-v", "error", "-i", str(render), "-vn", "-ac", "1", "-ar", "16000", str(wav)])
    gaps = sorted(uncovered(speech_regions(wav), [(w.start, w.end) for w in timed_words]) + swallowed(timed_words))
    if not gaps:
        return [Finding("captions", "pass", "every stretch of speech has captions")]
    total = sum(b - a for a, b in gaps)
    where = ", ".join(f"{a:.1f}-{b:.1f} s" for a, b in gaps[:5])
    return [Finding("captions", "warn", f"{total:.1f} s of speech has no caption ({where}). The transcript missed "
                    f"these words; ask the user for them or accept the gap", {"gaps": gaps})]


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
    from reels.render.layout import resolve, to_output

    out = []
    offset = 0.0
    for seg in render_info["segments"]:
        dur = seg["end"] - seg["start"]
        src = probes[seg["source"]]
        c = seg["crop"]
        lay = resolve(seg.get("layout"))
        from reels.render.graph import crop_at, picture_map

        sx, sy, ox, oy = picture_map(c, width, height)

        for sample in (faces.get(seg["source"]) or {}).get("samples", []):
            if not seg["start"] <= sample["t"] <= seg["end"]:
                continue
            for f in sample.get("faces") or [sample]:
                fx0 = (f["cx"] - f["w"] / 2) * src["width"]
                fy0 = (f["cy"] - f["h"] / 2) * src["height"]
                fx1, fy1 = fx0 + f["w"] * src["width"], fy0 + f["h"] * src["height"]
                cx0, cy0 = crop_at(c, sample["t"] - seg["start"])        # the window may follow the speaker
                box = ((fx0 - cx0) * sx + ox, (fy0 - cy0) * sy + oy, (fx1 - cx0) * sx + ox, (fy1 - cy0) * sy + oy)
                if box[2] < 0 or box[0] > width or box[3] < 0 or box[1] > height:
                    continue                                  # face is outside this crop
                box = to_output(lay, box)                     # a layout moves and shrinks the picture: so does the face
                if box is None:
                    continue
                out.append((offset + sample["t"] - seg["start"], tuple(int(v) for v in box)))
        offset += dur
    return out


def hands_in_output(render_info: dict, hands: dict, probes: dict, width: int = 1080,
                    height: int = 1920) -> list[tuple[float, tuple[int, int, int, int], bool]]:
    """Every sampled hand on the output frame, like faces_in_output: [(t, box, gesturing)]. `hands` is
    analysis/hands.json (`ingest.hands.load`); {} gives []."""
    from reels.ingest.hands import annotate
    from reels.render.graph import crop_at
    from reels.render.layout import resolve, to_output

    out, offset = [], 0.0
    for seg in render_info["segments"]:
        dur = seg["end"] - seg["start"]
        src, c = probes[seg["source"]], seg["crop"]
        lay = resolve(seg.get("layout"))
        from reels.render.graph import picture_map

        sx, sy, ox, oy = picture_map(c, width, height)
        for sample in annotate((hands.get(seg["source"]) or {}).get("samples", [])):
            if not seg["start"] <= sample["t"] <= seg["end"]:
                continue
            cx0, cy0 = crop_at(c, sample["t"] - seg["start"])
            for h in sample["hands"]:
                box = ((h["x0"] * src["width"] - cx0) * sx + ox, (h["y0"] * src["height"] - cy0) * sy + oy,
                       (h["x1"] * src["width"] - cx0) * sx + ox, (h["y1"] * src["height"] - cy0) * sy + oy)
                if box[2] < 0 or box[0] > width or box[3] < 0 or box[1] > height:
                    continue
                box = to_output(lay, box)
                if box is not None:
                    out.append((offset + sample["t"] - seg["start"], tuple(int(v) for v in box), bool(h["moving"])))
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
        return ([Finding("captions", "warn", "no caption file recorded for this render; geometry not checked")]
                + check_insert_faces(render_info, faces_in_output(render_info, faces, probes)))
    events = parse_ass_events(Path(ass))
    mids = sorted({round((s + e) / 2, 2) for s, e in events if e - s > 0.05})
    boxes = [(t, b) for t, b in caption_boxes(Path(ass), fonts_dir, mids) if b]
    from reels.render.captions_ass import caption_zone

    zone = caption_zone(platform)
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
    found += check_insert_faces(render_info, face_boxes)
    return found


def check_insert_faces(render_info: dict, face_boxes: list) -> list[Finding]:
    """Inserts (titles, follow buttons) must never touch a face, on any video. The render refuses
    this up front; QA re-checks the finished render in case faces or crops changed since."""
    from reels.plan.inserts import touches_face

    found = []
    for ins in render_info.get("inserts") or []:
        if ins.get("mode") in ("card", "behind"):
            continue                      # a card replaces the picture; behind text sits under the matted speaker
        x, y, w, h = ins["box"]
        rect = tuple(ins.get("painted") or (x, y, x + w, y + h))
        near = [(t, f) for t, f in face_boxes if ins["start"] <= t <= ins["end"]]
        hit = next((t for t, f in near if touches_face(rect, f)), None)
        if hit is not None:
            found.append(Finding("insert on face", "fail", f"insert {ins['id']} touches a face at {hit:.1f} s; "
                                 "move it (y) or shrink it (scale) in the plan"))
        else:
            found.append(Finding("insert on face", "pass",
                                 f"insert {ins['id']} clear of faces ({len(near)} face samples in its window)"))
    return found


# --- sound effects -----------------------------------------------------------------------------

SFX_TOLERANCE_S = 1 / 30        # Phase 6 exit test: every cue within one frame of its word, cut or insert


def sfx_landing(samples, rate: int, cue: dict, stop: float | None = None) -> float | None:
    """Where a cue's sound actually lands in the stem: its onset (first rise above 10% of its local peak) or,
    for peak-aligned sounds (whooshes), its loudest point. None if the window is silent."""
    import numpy as np

    lo = max(int((cue["start"] - 0.02) * rate), 0)
    hi = min(int((cue["time"] + (0.6 if cue.get("align") == "peak" else 0.15)) * rate), len(samples))
    if stop is not None:
        # never search into the next cue: a pop 180 ms after a whoosh was read as the whoosh's peak
        hi = min(hi, int(stop * rate))
    if hi - lo < 16:
        return None
    win = np.abs(samples[lo:hi])
    env = np.convolve(win, np.ones(48) / 48, mode="same")          # 1 ms at 48 kHz: tracks the attack, not the cycles
    if env.max() <= 1e-4:
        return None
    if cue.get("align") == "peak":
        return (lo + int(np.argmax(env))) / rate
    return (lo + int(np.argmax(env > 0.1 * env.max()))) / rate


def check_sfx_timing(render_info: dict) -> list[Finding]:
    """Re-measure every cue in the SFX stem the render mixed, against the moment it was meant to land on."""
    import wave

    import numpy as np

    cues = render_info.get("sfx") or []
    stem = render_info.get("sfx_stem")
    if not cues:
        return []
    if not stem or not Path(stem).exists():
        return [Finding("sfx timing", "warn", "render recorded SFX cues but its stem is gone; timing not checked")]
    with wave.open(stem) as w:
        rate, ch = w.getframerate(), w.getnchannels()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    x = x.reshape(-1, ch).mean(axis=1) if ch > 1 else x
    errors = []
    ordered = sorted(cues, key=lambda c: c["start"])
    for i, c in enumerate(ordered):
        nxt = ordered[i + 1]["start"] if i + 1 < len(ordered) else None
        got = sfx_landing(x, rate, c, nxt)
        if got is None or c["start"] < 0:                           # a sound cut by the reel's start is not measured
            continue
        errors.append((abs(got - c["time"]), c["id"], got))
    late = [e for e in errors if e[0] > SFX_TOLERANCE_S]
    worst = max((e[0] for e in errors), default=0.0)
    if late:
        e = max(late)
        return [Finding("sfx timing", "fail", f"{len(late)} of {len(errors)} sound(s) miss their moment by more than one "
                        f"frame (worst {e[1]}: {e[0] * 1000:.0f} ms)", {"worst_ms": round(worst * 1000, 1)})]
    return [Finding("sfx timing", "pass", f"all {len(errors)} sound(s) land within one frame "
                    f"(worst {worst * 1000:.0f} ms)", {"worst_ms": round(worst * 1000, 1)})]


# --- retention ---------------------------------------------------------------------------------

HOOK_ON_SCREEN_S = 1.0          # something to read (a caption or a card) inside the first second


def annotate_light(render_info: dict, enhance_doc: dict) -> dict:
    """Mark each render segment with the lighting changes the footage makes inside it (`light_changes`, seconds from
    the segment start), from the enhancement stage's scene measurement (analysis/enhance.json, kind `light`). A viewer
    sees a lamp switch on or a film's light cue as a change, as much as a cut (2026-12-21: a film clip's light change
    at 14.6 s was invisible to the change-density row)."""
    takes = (enhance_doc or {}).get("takes") or {}
    for s in render_info.get("segments") or []:
        start, end = float(s["start"]), float(s["end"])
        scenes = (((takes.get(s.get("source")) or {}).get("video") or {}).get("scenes") or [])
        s["light_changes"] = [round(float(sc["start"]) - start, 3) for sc in scenes
                              if sc.get("kind") == "light" and start < float(sc["start"]) < end]
    return render_info


def visual_changes(render_info: dict) -> list[float]:
    """Output times where the picture visibly changes: a cut that jumps in the source or changes framing,
    and every insert in or out. A cut between consecutive words at the same framing is invisible."""
    times, t, prev = [0.0], 0.0, None
    for seg in render_info.get("segments") or []:
        if prev is not None:
            jump = seg["source"] != prev["source"] or abs(seg["start"] - prev["end"]) > 0.02
            reframe = seg.get("zoom") != prev.get("zoom") or seg.get("crop") != prev.get("crop")
            if jump or reframe or seg.get("shot_change"):
                times.append(round(t, 3))
        # cuts already in the footage (qa/run.py marks them from analysis/shots.json): the picture changes there too
        times += [round(t + float(c), 3) for c in seg.get("shot_cuts") or []]
        times += [round(t + float(c), 3) for c in seg.get("light_changes") or []]
        t += seg["end"] - seg["start"]
        prev = seg
    for ins in render_info.get("inserts") or []:
        times += [ins["start"], ins["end"]]
        # an action inside a graphic (a tap, a code typed in, a press) is a change the eye follows
        times += [float(a[0]) for a in ins.get("actions") or [] if ins["start"] < float(a[0]) < ins["end"]]
    times.append(round(t, 3))
    return sorted(set(round(x, 3) for x in times))


def check_retention(render_info: dict, max_hold: float, caption_starts: list[float]) -> list[Finding]:
    """Creative checks a viewer feels: is there something to read in the first second, and does the picture
    ever sit unchanged longer than the preset allows? Warnings: the cut is the creator's call."""
    found: list[Finding] = []
    first = min([*caption_starts, *[i["start"] for i in render_info.get("inserts") or []]], default=None)
    if first is None or first > HOOK_ON_SCREEN_S:
        found.append(Finding("retention", "warn", f"nothing to read in the first {HOOK_ON_SCREEN_S:g} s "
                             f"(first text at {first if first is not None else 'none'} s); open on a hook card or caption"))
    ch = visual_changes(render_info)
    gaps = [(b - a, a) for a, b in zip(ch, ch[1:])]
    longest, at = max(gaps, default=(0.0, 0.0))
    if longest > max_hold:
        found.append(Finding("retention", "warn", f"the picture holds unchanged for {longest:.1f} s from {at:.1f} s "
                             f"(preset allows {max_hold:g} s): add a punch-in, a card or a cut",
                             {"longest_s": round(longest, 1), "at": at, "changes": len(ch) - 2}))
    else:
        found.append(Finding("retention", "pass", f"visual change at least every {max_hold:g} s "
                             f"(longest hold {longest:.1f} s, {len(ch) - 2} changes)",
                             {"longest_s": round(longest, 1), "changes": len(ch) - 2}))
    return found


# --- text behind the head ------------------------------------------------------------------------

BEHIND_MIN_VISIBLE = 0.70       # Phase 7 exit bar: at least ~70% of each letter stays visible behind the speaker


def check_behind(render_info: dict) -> list[Finding]:
    found = []
    for b in render_info.get("behind") or []:
        v = b.get("visible") or 0.0
        engine = b.get("provider") or "?"
        note = f" (fell back: {b['fallback_reason']})" if b.get("fallback_reason") else ""
        if v < BEHIND_MIN_VISIBLE:
            found.append(Finding("behind text", "fail", f"{b['id']}: only {v:.0%} of the text is visible behind the "
                                 f"speaker (need {BEHIND_MIN_VISIBLE:.0%}); move it higher or use a shorter word{note}",
                                 {"visible": v}))
        else:
            found.append(Finding("behind text", "pass", f"{b['id']}: {v:.0%} of the text visible, {engine} matte, "
                                 f"frames {b.get('parity')}{note}", {"visible": v}))
    return found
