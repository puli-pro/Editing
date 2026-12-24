"""`reels render <slug> --draft | --final`.

--draft  always allowed; fast settings; renders/draft/<slug>-<time>.mp4
--final  only when approved.json matches edit_plan.json; renders/final/<slug>.mp4
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

from reels.ff import FFmpegError, run, tool
from reels.ingest.faces import speaker_center
from reels.paths import find_repo_root
from reels.plan.approval import check_approved
from reels.plan.fingerprints import render_inputs
from reels.plan.load import load_and_validate, load_words
from reels.plan.qa_patch import apply_to_plan, load_patch, patch_sha256
from reels.project import Project, ProjectError
from reels.plan.schema import caption_mode, overrides_for, overrides_map
from reels.plan.inserts import box, painted_rect
from reels.render.captions_ass import build_ass, caption_zone
from reels.render.graph import EYE_LINE, OUT_H, Crop, audio_only_graph, crop_for, encoder_args, filtergraph, segment_inputs


def fonts_dir_for(work: Path, fonts: Path) -> str:
    """fontsdir for the ass filter, run with cwd=work.

    A relative, forward-slash path keeps Windows drive colons (which FFmpeg's filter parser
    treats as separators) out of the filter string. Across drives no relative path exists, so
    the fonts are copied next to the work files instead.
    """
    try:
        return os.path.relpath(fonts, work).replace("\\", "/")
    except ValueError:
        local = work / "fonts"
        if not local.exists():
            shutil.copytree(fonts, local)
        return "fonts"


def _nvenc_available(repo: Path) -> bool:
    platform_file = repo / ".platform.json"
    if not platform_file.exists():
        return False
    return bool(json.loads(platform_file.read_text(encoding="utf-8")).get("nvenc"))


def _n_inputs(args: list[str]) -> int:
    """How many FFmpeg inputs an argument list opens (the next input's index)."""
    return sum(1 for a in args if a == "-i")


def _measure_loudness(inputs: list[str], segments, work: Path, target: dict, mix: dict | None = None,
                      gains: list[float] | None = None, audio_idx: list[int] | None = None) -> str:
    """Two-pass loudnorm: measure the finished mix (voice, music, SFX), then normalise linearly to the target."""
    i, tp = target.get("integrated_lufs", -14), target.get("true_peak_dbtp", -1)
    graph = work / "loudness_pass1.txt"
    audio_graph, label = audio_only_graph(segments, mix, gains, audio_idx)
    graph.write_text(audio_graph.rstrip("\n") +
                     f";\n[{label}]loudnorm=I={i}:TP={tp}:LRA=11:print_format=json[aout]\n", encoding="utf-8")
    log = run([tool("ffmpeg"), "-hide_banner", "-nostats", *inputs, "-/filter_complex", graph.name,
               "-map", "[aout]", "-f", "null", "-"], cwd=work)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", log, re.DOTALL)
    if not m:
        raise FFmpegError("loudnorm measurement missing from FFmpeg output")
    data = json.loads(m.group(0))
    return (f"loudnorm=I={i}:TP={tp}:LRA=11:measured_I={data['input_i']}:measured_TP={data['input_tp']}:"
            f"measured_LRA={data['input_lra']}:measured_thresh={data['input_thresh']}:"
            f"offset={data['target_offset']}:linear=true")


def _aim_split_band(s, c, center: dict | None, p: dict) -> None:
    """A split_50_50 layout shows a 960 px band of the picture: aim it at the detected face (eyes if known) instead of
    assuming the face sits 40% down. A `band_y` the creator wrote is kept."""
    lay = getattr(s, "layout", None)
    if not isinstance(lay, dict) or lay.get("mode") != "split_50_50" or lay.get("band_y") is not None:
        return
    from reels.render.graph import FACE_TARGET_Y

    if c.eye_y:
        fy = c.eye_y
    elif center and (center.get("cy") or center.get("y")) is not None:
        fy = ((center.get("cy") if center.get("cy") is not None else center.get("y")) * p["height"] - c.y) / c.h
    else:
        fy = FACE_TARGET_Y
    s.layout = {**lay, "band_y": int(min(max(round(fy * 1920 - 480), 0), 960))}


def _grid_crop(s, p: dict, face_info: dict, zoom: float, center: dict | None, how_list: list):
    """The 9:16 grid (plan `framing.grid: "eyes"`): the window puts the speaker's eyes on the eye-line and follows them as
    they move (plan/tracking.py), never cutting the hair. No eye landmarks (footage ingested before `reels eyes`, or the
    face is hidden): the face-centre framing, and the framing note says so."""
    from reels.ingest.faces import eye_for, eye_track
    from reels.plan.tracking import follow
    from reels.render.graph import EYE_LINE

    line = getattr(s, "eye_line", 0.0) or EYE_LINE
    track = eye_track(face_info, s.start, s.end, center)
    if not track:
        how_list[-1] = f"{how_list[-1]}; no eye data (run `reels eyes`), face-centre framing"
        return crop_for(p["width"], p["height"], zoom, center)
    eye = eye_for(face_info, s.start, s.end, center)
    base = crop_for(p["width"], p["height"], zoom, center, eye, line, eye["top"])
    how_list[-1] = f"{how_list[-1]}, eye-line {line:g}"
    if getattr(s, "follow", True) and len(track) >= 3:
        pts = []
        for q in track:
            c = crop_for(p["width"], p["height"], zoom, center, q, line, q["top"])
            pts.append((q["t"] - s.start, c.x, c.y))
        path = follow(pts, base.h, s.end - s.start)
        if path:
            how_list[-1] += ", following"
            return Crop(base.w, base.h, round(sum(k[1] for k in path) / len(path)) // 2 * 2,
                        round(sum(k[2] for k in path) / len(path)) // 2 * 2, path, base.eye_y)
    return base


EYE_JUMP = 60 / 1920         # eyes landing this far (a share of the height) apart on adjacent cuts read as a hop (qa/story: 60 px)


def _match_neighbours(segments, crops, how_list, probes, faces, centers) -> None:
    """Adjacent talking-head cuts keep the eyes at one height. A full-frame shot on a 9:16 source cannot move its
    window (the eyes stay where the camera put them, often 44-46% down), while a punch-in can: left alone, the grid pulls
    the punch-in to the eye-line and the eyes hop 190 px at the cut. So a window that can slide takes the eye height of
    its neighbour, as far as the frame edge allows. A segment whose eye-line the creator set (`framing.eye_line`), a layout, and a change of source
    are never touched."""
    from dataclasses import replace

    n = len(segments)

    def movable(k: int) -> bool:
        s, c = segments[k], crops[k]
        if getattr(s, "grid", "") != "eyes" or s.center or getattr(s, "eye_line", 0.0) or getattr(s, "layout", None):
            return False
        # A window the same size as the source has nowhere to go; a smaller one can slide, and `aim` keeps the move only
        # when it brings the eyes closer to the neighbour (the frame edge may stop it short).
        return c.eye_y is not None and c.h < probes[s.source]["height"]

    def joined(a: int, b: int) -> bool:
        return (segments[a].source == segments[b].source and crops[a].eye_y is not None and crops[b].eye_y is not None
                and not getattr(segments[a], "layout", None) and not getattr(segments[b], "layout", None)
                and abs(crops[a].eye_y - crops[b].eye_y) > EYE_JUMP)

    def aim(k: int, toward: int) -> None:
        s = segments[k]
        moved = replace(s, eye_line=crops[toward].eye_y)
        how = [""]
        crop = _grid_crop(moved, probes[s.source], faces.get(s.source) or {}, moved.zoom, centers[k], how)
        if crop.eye_y is not None and abs(crop.eye_y - crops[toward].eye_y) < abs(crops[k].eye_y - crops[toward].eye_y):
            how_list[k] = f"{how_list[k]}; eyes matched to the neighbouring cut ({crops[toward].eye_y:g})"
            crops[k] = crop

    for k in range(1, n):
        if joined(k - 1, k) and movable(k):
            aim(k, k - 1)
    for k in range(n - 2, -1, -1):
        if joined(k, k + 1) and movable(k):
            aim(k, k + 1)


def framing_for(segments, probes, faces, zooms: list | None = None) -> tuple[list, list[str]]:
    """The crop each segment renders with (plan centre, else the person talking), and how it was chosen.
    `zooms` overrides a segment's zoom (a ramp crops wider and zooms in inside the crop)."""
    crops, how_list, centers, used = [], [], [], []
    for k, s in enumerate(segments):
        p = probes[s.source]
        if s.center:
            center, how = s.center, "plan"
        else:
            center, how = speaker_center(faces.get(s.source) or {}, s.start, s.end)
        how_list.append(how)
        centers.append(center)
        zoom = (zooms or {}).get(k, s.zoom) if zooms else s.zoom
        used.append(zoom)
        eye = None
        if getattr(s, "grid", "") == "eyes" and not s.center:  # the grid frames automatically; a centre the creator set wins
            crops.append(_grid_crop(s, p, faces.get(s.source) or {}, zoom, center, how_list))
            _aim_split_band(s, crops[-1], center, p)
            continue
        crops.append(crop_for(p["width"], p["height"], zoom, center, eye))
        _aim_split_band(s, crops[-1], center, p)
    _match_neighbours(_ZoomView(segments, used), crops, how_list, probes, faces, centers)
    from reels.render.graph import Crop

    for k, s in enumerate(segments):                     # a framed card shows the whole source, never a 9:16 crop
        if isinstance(getattr(s, "layout", None), dict) and s.layout.get("mode") == "framed":
            p = probes[s.source]
            crops[k] = Crop(int(p["width"]) // 2 * 2, int(p["height"]) // 2 * 2, 0, 0, fit=True)
            how_list[k] = "framed"
    return crops, how_list


class _ZoomView(list):
    """The segments, each carrying the zoom this render actually uses (a ramp may differ from the plan's)."""

    def __init__(self, segments, zooms):
        from dataclasses import replace

        super().__init__(replace(s, zoom=z) for s, z in zip(segments, zooms))


def word_times_of(project) -> dict:
    """{word id: (start, end)} for the keyframes that anchor on a spoken word (`at: "w_0102"`). Every caller of
    plan_motion must pass these: without them a word-anchored key (speech_cuts' punch, a creator's keyframe) cannot be
    placed and the framing differs between the render and what placement, QA and the mattes measure."""
    return {w.id: (w.start, w.end) for w in load_words(project)}


def plan_motion(segments, default_push: float, extra: dict | None = None,
                word_times: dict | None = None) -> tuple[dict, list]:
    """Per segment: the zoom to crop at, and a zoompan expression (or None for a static shot).

    A zoom change on continuous speech glides over RAMP_FRAMES (eased) instead of snapping: the crop is taken at the
    wider of the two zooms and the move happens inside it. `extra[k]` adds keyframed factors (moments: a slow push
    on a secret, a snap on a reveal). A segment with transition "cut", or after a real jump, keeps the hard cut.
    """
    from reels.render.graph import RAMP_FRAMES, contiguous, eased, motion_expr

    zooms, motions = {}, []
    for k, s in enumerate(segments):
        n = s.frames or round(s.duration * 30)
        factors = []
        base = s.zoom
        if (k > 0 and contiguous(segments[k - 1], s) and segments[k - 1].zoom != s.zoom
                and getattr(s, "transition", "ease") == "ease"):
            base = min(segments[k - 1].zoom, s.zoom)
            zooms[k] = base
            ramp = round(s.ramp_ms * 30 / 1000) if getattr(s, "ramp_ms", 0) else RAMP_FRAMES      # pacing sets it from the clip's energy
            factors.append(motion_expr([(0, segments[k - 1].zoom / base), (min(ramp, n - 1), s.zoom / base)], n))
        elif base != s.zoom:
            factors.append(f"{s.zoom / base:.4f}")
        push = s.push or default_push
        if push and push > 1.0:
            factors.append(f"(1+{push - 1:.4f}*{eased(f'on/{max(n - 1, 1)}')})")
        factors += (extra or {}).get(k, [])
        z = "*".join(f"({f})" for f in factors) if factors else None
        kfm = keyframe_motion(s, n, word_times)
        if kfm:
            if kfm.get("z"):
                z = f"{z}*({kfm['z']})" if z else kfm["z"]
            motions.append({**kfm, "z": z or "1"})
        else:
            motions.append(z)
    return zooms, motions


def keyframe_motion(s, frames: int, word_times: dict | None) -> dict | None:
    """A segment's keyframes (plan `keyframes` / `move`, render/keyframes.py) as zoompan and rotate expressions:
    {"z": zoom factor over `on`, "x"/"y": pan shares over `on`, "rot": degrees over `t`, "cover": corner-filling scale}.
    A pan with no zoom track gets the least zoom that gives it room, so no edge ever shows."""
    spec = getattr(s, "keyframes", None)
    if not spec:
        return None
    from reels.render import keyframes as kf
    from reels.render.graph import rotation_cover

    tracks = {prop: kf.track_from_plan(keys, s.start, s.end, word_times, prop) for prop, keys in spec.items()}
    fps = 30

    def frames_of(tr):
        return kf.Track([kf.Key(k.t * fps, k.v, k.ease) for k in tr.keys])

    out: dict = {}
    pan = max((max(abs(v) for v in tracks[a].extent()) for a in ("x", "y") if a in tracks), default=0.0)
    if "zoom" in tracks:
        out["z"] = frames_of(tracks["zoom"]).expr("on")
    if pan > 0:
        need = round(1 / max(1 - 2 * pan, 0.5), 4)
        lo = tracks["zoom"].extent()[0] if "zoom" in tracks else 1.0
        if lo < need:
            out["z"] = f"({out['z']})*{need / lo:.4f}" if out.get("z") else f"{need:.4f}"
        for a in ("x", "y"):
            if a in tracks:
                out[a] = frames_of(tracks[a]).expr("on")
    if "rotate" in tracks:
        out["rot"] = tracks["rotate"].expr("t")
        out["cover"] = rotation_cover(max(abs(v) for v in tracks["rotate"].extent()))
    return out or None


def caption_sidecars(project, plan: dict, result, preset: dict, out_path: Path) -> list[str]:
    """The reel's one caption format as a subtitle file beside the render (render/caption_formats.py), the same words
    and timing as the burned-in captions. One format per video (creator, 2026-12-20): `reels captions <slug> --formats`
    previews the other two for choosing, it never ships them."""
    from reels.render import caption_formats as cf

    if not (plan.get("captions") or {}).get("enabled", True):
        return []
    try:
        words = load_words(project)
        brief = project.brief()
        modes = [caption_mode(plan, project.speech_language(), brief.get("caption_mode"))]
        wpc = (plan.get("captions") or {}).get("words_per_card") or (preset.get("captions") or {}).get("words_per_card") or 3
        per_card = int(wpc[-1] if isinstance(wpc, list) else wpc)
        tracks = cf.tracks(result.segments, words, plan, modes, _glossary(project), per_card)
        written = cf.write_sidecars(out_path, tracks)
    except Exception as exc:                       # subtitles are a by-product: never fail a render over them
        return [f"note: caption files not written ({exc})"]
    notes = [f"captions: {', '.join(cf.NAMES.get(m, m) for m in tracks)} subtitle file beside the render "
             f"({', '.join(p.name for p in written)})"]
    notes += [f"warning: caption formats: {p}" for p in cf.consistency(tracks)]
    return notes


def matte_insert(slug: str, insert_id: str, engine: str | None = None, log=print) -> dict:
    """`reels cutout <slug> <id>`: matte one behind-the-head window without rendering the reel."""
    project = Project.open(slug)
    plan, result, platform, preset = load_and_validate(project)
    if not result.ok:
        raise ProjectError("edit_plan.json has errors; run `uv run reels plan validate`:\n  " + "\n  ".join(result.errors))
    ins = next((i for i in result.inserts if i.id == insert_id and i.mode == "behind"), None)
    if ins is None:
        raise ProjectError(f"no behind insert {insert_id!r} in the plan")
    if engine:
        ins.engine = engine
    probes = project.read_json(project.analysis / "probe.json")
    faces = project.read_json(project.analysis / "faces.json") if (project.analysis / "faces.json").exists() else {}
    default_push = float((preset.get("punch_in") or {}).get("push_in") or 1.0)
    ramp_zooms, motions = plan_motion(result.segments, default_push, _moment_factors(result, result.segments),
                                      word_times_of(project))
    crops, _ = framing_for(result.segments, probes, faces, ramp_zooms)
    sources = {name: str(project.raw / name) for name in probes}
    _, _, report = _behind_mattes(project, [ins], result.segments, crops, motions, sources, 0, str, log)
    return report[0]


def _moment_styles(result, project=None, platform: dict | None = None, preset: dict | None = None) -> list:
    """Caption styles per moment. A punch grows upward from the caption baseline, so its size is limited to the
    room under the chin during that moment (Video_2 test: a seated speaker sat low and 1.45x captions crossed his
    chin, failing QA's face check; a fixed scale cannot know where the face is)."""
    from reels.plan.moments import caption_styles

    styles = caption_styles(getattr(result, "moments", []) or [])
    if not project or not any(st[2] == "punch" for st in styles):
        return styles
    return [(*st, punch_room(project, result, st[0], st[1], platform or {}, preset or {})) if st[2] == "punch" else st
            for st in styles]


PUNCH_CLEARANCE_PX = 28      # air between the chin and the top of a punch caption


def punch_room(project, result, t0: float, t1: float, platform: dict, preset: dict) -> float:
    """Largest caption scale (1.0-1.45) whose top stays below every face in [t0, t1] of the output."""
    from reels.qa.checks import faces_in_output
    from reels.render.captions_ass import PUNCH_SCALE

    faces_p = project.analysis / "faces.json"
    probes_p = project.analysis / "probe.json"
    if not faces_p.exists() or not probes_p.exists():
        return PUNCH_SCALE
    faces, probes = project.read_json(faces_p), project.read_json(probes_p)
    crops, _ = framing_for(result.segments, probes, faces)
    info = {"segments": [{"source": s.source, "start": s.start, "end": s.end, "crop": c.__dict__, "layout": getattr(s, "layout", None)}
                         for s, c in zip(result.segments, crops)]}
    chins = [f[3] for t, f in faces_in_output(info, faces, probes) if t0 - 0.2 <= t <= t1 + 0.2]
    if not chins:
        return PUNCH_SCALE
    from reels.render.captions_ass import caption_zone

    zone = caption_zone(platform)
    cap = preset.get("captions") or {}
    line_px = 86 * float(cap.get("size_scale", 1.0)) * 1.35        # one caption line, Telugu ascenders included
    room = zone["y"][1] - max(chins) - PUNCH_CLEARANCE_PX
    return round(max(1.0, min(PUNCH_SCALE, room / line_px)), 2)


def _noisy_room(project) -> bool:
    """A noise floor above -45 dB (fans, traffic) gets light denoise; clean rooms do not (it smears speech)."""
    diag = project.analysis / "diagnostics.json"
    if not diag.exists():
        return False
    sources = (project.read_json(diag).get("sources") or {}).values()
    return any((s.get("noise_floor_db") or -99) > -45 and not s.get("music_bed") for s in sources)


def _moment_factors(result, segments) -> dict:
    """Zoom factors from the plan's moments, per segment (filled by plan.moments; empty when there are none)."""
    from reels.plan.moments import zoom_factors

    return zoom_factors(getattr(result, "moments", []) or [], segments)


def _behind_mattes(project, inserts, segments, crops, motions, sources, first_idx, short, log):
    """Matte each behind-the-head window (cached), check parity and how much of the text stays visible.
    Returns (insert id -> input index, ffmpeg -i args, report). The person is matted in a separate process."""
    from reels.cutout.run import make_matte, source_window

    mattes, args, report = {}, [], []
    behind = [i for i in inserts if getattr(i, "mode", "overlay") == "behind"]
    seg_starts, t = [], 0.0
    for s in segments:
        seg_starts.append(t)
        t += s.duration
    for ins in behind:
        k = ins.segment
        win = source_window(segments[k], crops[k], motions[k], ins.start, ins.end, seg_starts[k])
        matte, info = make_matte(project.root, ins.id, Path(sources[segments[k].source]), win, ins.engine, log)
        from reels.cutout.run import visible_share

        pairs = _text_matte_pairs(project.root / ins.file, matte)
        visible = sum(visible_share(a, m) for a, m in pairs) / len(pairs) if pairs else 0.0
        mattes[ins.id] = first_idx + len(args) // 2
        args += ["-i", short(str(matte))]
        report.append({"id": ins.id, "start": ins.start, "end": ins.end, "matte": str(matte), "visible": round(visible, 3),
                       **{k2: info.get(k2) for k2 in ("provider", "fps", "seconds", "parity", "cached",
                                                      "fallback_reason", "gpu_free_mib_min")}})
        log(f"behind {ins.id}: {info.get('provider')} matte, {info.get('parity')} frames"
            f"{' (cached)' if info.get('cached') else ''}, text {visible:.0%} visible")
    return mattes, args, report


def _layout_mattes(project, segments, crops, motions, sources, first_idx, short, log):
    """A person matte for every cutout_foreground segment (cached, RVM or MediaPipe). Returns (segment index -> input
    index, ffmpeg -i args, report). Matting one window at a time keeps the GPU to a single step."""
    from reels.cutout.run import make_matte, source_window
    from reels.render.layout import resolve as resolve_layout

    idx, args, report = {}, [], []
    t = 0.0
    for k, s in enumerate(segments):
        lay = resolve_layout(getattr(s, "layout", None))
        if lay.matte:
            win = source_window(s, crops[k], motions[k], t, t + s.duration, t)
            matte, info = make_matte(project.root, f"layout-{s.id}", Path(sources[s.source]), win, lay.engine, log)
            idx[k] = first_idx + len(args) // 2
            args += ["-i", short(str(matte))]
            report.append({"segment": s.id, "matte": str(matte), **{k2: info.get(k2) for k2 in ("provider", "parity", "cached", "fallback_reason")}})
            log(f"cutout {s.id}: {info.get('provider')} matte, {info.get('parity')} frames{' (cached)' if info.get('cached') else ''}")
        t += s.duration
    return idx, args, report


def _text_matte_pairs(text_file: Path, matte: Path, samples: int = 5) -> list:
    """(text alpha, matte) arrays for a few frames across the window, for visibility and fitting."""
    import subprocess as sp

    import numpy as np

    from reels.cutout.run import frame_count

    n = frame_count(matte)
    w, h = 1080, 1920
    pairs = []
    for j in range(samples):
        i = int((j + 0.5) * n / samples)
        t = i / 30
        a = sp.run([tool("ffmpeg"), "-v", "error", "-ss", f"{t:.3f}", "-i", str(text_file), "-frames:v", "1", "-vf",
                    f"alphaextract,scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
        m = sp.run([tool("ffmpeg"), "-v", "error", "-i", str(matte), "-vf", f"select=eq(n\\,{i})", "-frames:v", "1",
                    "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
        if len(a) >= w * h and len(m) >= w * h:
            ta = np.frombuffer(a[:w * h], np.uint8).reshape(h, w)
            if ta.sum():
                pairs.append((ta, np.frombuffer(m[:w * h], np.uint8).reshape(h, w)))
    return pairs


def resolve_look(project, preset: dict) -> dict:
    """Presets may say `accent: auto`, `halo: auto`, `grade: auto`: fill them from analysis/look.json (measured on
    this footage, `reels look`), measuring it first if needed."""
    cap = preset.get("captions") or {}
    wants = cap.get("accent") == "auto" or cap.get("halo") == "auto" or preset.get("grade") == "auto"
    from reels.look import load, measure

    if not wants:
        # A fixed-colour preset still gets a theme for cards and chapter flashes, derived from its own accent.
        from reels.look import theme_for

        tone = (load(project.root) or {}).get("tone") or "neutral"
        return {**preset, "theme": theme_for(cap.get("accent") or "#AE95FF", tone)}

    look = load(project.root)
    if look is None:
        measure(project.slug)
        look = load(project.root) or {}
    cap = dict(cap)
    if cap.get("accent") == "auto":
        cap["accent"] = look.get("accent", "#B9A6FF")
    if cap.get("halo") == "auto":
        cap["halo"] = bool(look.get("halo"))
    out = {**preset, "captions": cap}
    from reels.look import finish_filter, grade_filter, theme

    if preset.get("grade") == "auto":
        out["grade_filter"] = grade_filter(look)
        out["finish_filter"] = finish_filter(look)
    out["theme"] = theme(look, cap.get("accent") or "#AE95FF", chosen=cap.get("accent"))
    return out


def fixed_rects(inserts) -> list:
    """[(t0, t1, rect)] for graphics whose position is already decided: the creator's overlays and stage clips."""
    from reels.plan.inserts import painted_rect

    out = []
    for i in inserts:
        if i.mode == "stage":
            x, y, w, h = i.stage_box
            out.append((i.start, i.end, (x, y, x + w, y + h)))
        elif i.mode == "overlay" and i.place != "auto":
            out.append((i.start, i.end, painted_rect(i)))
    return out


def caption_conflicts(project, plan: dict, result, preset: dict, platform: dict, patch: dict) -> list[str]:
    """Moments where a face sits in the caption band and no free strip exists: said out loud, never placed on a person."""
    if not (plan.get("captions") or {}).get("enabled", True) or (plan.get("captions") or {}).get("routing", True) is False:
        return []
    from reels.plan.caption_routing import check as routing_check
    from reels.plan.caption_routing import routes as caption_routes

    faces_out = faces_in_frame(project, result, preset)
    zone, off = caption_zone(platform), int(patch.get("caption_y_px", 0))
    from reels.plan.caption_routing import cut_times

    routed = caption_routes(faces_out, zone, off, blocked=fixed_rects(result.inserts), hands=hands_in_frame(project, result, preset),
                            cuts=cut_times(getattr(result, "segments", None) or [], _shots_of(project)))
    return routing_check(routed, faces_out, zone, off)


def _shots_of(project) -> dict:
    """Cuts already in the footage (analysis/shots.json); {} for a single-shot take or an older project."""
    from reels.ingest import shots as shots_mod

    return shots_mod.load(project) if project is not None else {}


def faces_in_frame(project, result, preset: dict) -> list:
    """Every sampled face as it lands in the OUTPUT frame (crop, zoom ramps, layout), or [] without face data."""
    return _frame_data(project, result, preset)[0]


def hands_in_frame(project, result, preset: dict) -> list:
    """Every sampled hand on the OUTPUT frame: [(t, box, gesturing)], or [] when `reels hands` has not been run."""
    return _frame_data(project, result, preset)[1]


def _frame_data(project, result, preset: dict) -> tuple[list, list]:
    """Faces and hands on the output frame, worked out once per render (the caption routing, its conflict check and the
    automatic placement all read the same two lists)."""
    cached = getattr(result, "_frame_data", None)
    if cached is not None:
        return cached
    from reels.ingest.hands import load as load_hands
    from reels.qa.checks import faces_in_output, hands_in_output

    if not (project.analysis / "faces.json").exists() or not (project.analysis / "probe.json").exists():
        return [], []
    probes = project.read_json(project.analysis / "probe.json")
    faces = project.read_json(project.analysis / "faces.json")
    default_push = float((preset.get("punch_in") or {}).get("push_in") or 1.0)
    zooms, _ = plan_motion(result.segments, default_push, _moment_factors(result, result.segments),
                                      word_times_of(project))
    crops, _ = framing_for(result.segments, probes, faces, zooms)
    info = {"segments": [{"source": s.source, "start": s.start, "end": s.end, "crop": c.__dict__, "layout": getattr(s, "layout", None)}
                         for s, c in zip(result.segments, crops)]}
    data = (faces_in_output(info, faces, probes), hands_in_output(info, load_hands(project.root), probes))
    try:
        result._frame_data = data
    except AttributeError:
        pass
    return data


def caption_text_for(project, plan: dict, result, preset: dict, platform: dict, patch: dict) -> str | None:
    """The .ass captions exactly as the render burns them (shared with `reels golden`), or None if captions are off."""
    caps = plan.get("captions") or {}
    if not caps.get("enabled", True):
        return None
    preset = resolve_look(project, preset)
    look_halo = (preset.get("captions") or {}).get("halo") is True
    if caps.get("words_per_card"):
        preset = {**preset, "captions": {**(preset.get("captions") or {}), "words_per_card": caps["words_per_card"]}}
    # The plan may set how key words are picked out (Phase 16.5): highlight, emphasis_style, emphasis_scale.
    style = {k: caps[k] for k in ("highlight", "emphasis_style", "emphasis_scale", "motion", "exit", "style") if k in caps}
    if style:
        preset = {**preset, "captions": {**(preset.get("captions") or {}), **style}}
    mode = caption_mode(plan, project.speech_language(), project.brief().get("caption_mode"))
    routed = []
    if caps.get("routing", True):                    # Phase 17: move captions off faces (plan `captions.routing: false` to stop)
        from reels.plan.caption_routing import cut_times
        from reels.plan.caption_routing import routes as caption_routes

        routed = caption_routes(faces_in_frame(project, result, preset), caption_zone(platform), int(patch.get("caption_y_px", 0)),
                                blocked=fixed_rects(result.inserts), hands=hands_in_frame(project, result, preset),
                                cuts=cut_times(getattr(result, "segments", None) or [], _shots_of(project)))
    return build_ass(result.segments, load_words(project), overrides_for(plan, mode), preset, platform, mode=mode,
                     y_offset=int(patch.get("caption_y_px", 0)), glossary=_glossary(project),
                     backing=bool(patch.get("caption_backing")) or look_halo,
                     quiet=_quiet_windows(caps, preset, result.inserts),
                     emphasis=set(caps.get("emphasis") or []) or None,
                     styles=_moment_styles(result, project, platform, preset),
                     display=caption_display(caps, preset),
                     docks=[(i.start, i.end, i.dock_y) for i in result.inserts if getattr(i, "dock_y", 0)],
                     routes=routed,
                     skip_words=_speech_word_ids(plan, result.segments, result.inserts))


def _speech_word_ids(plan: dict, segments: list, inserts: list) -> set[str]:
    """Word IDs carried by active non-behind Speech Design lockups, so ASS captions never repeat them across cuts."""
    active = {getattr(i, "id", "") for i in inserts
              if getattr(i, "source", "") == "speech" and getattr(i, "mode", "overlay") != "behind"}
    if not active:
        return set()
    kept_ids = [wid for seg in segments for wid in seg.word_ids]
    pos = {wid: k for k, wid in enumerate(kept_ids)}
    out: set[str] = set()
    for raw in plan.get("inserts") or []:
        if raw.get("source") != "speech" or raw.get("mode", "overlay") == "behind" or raw.get("id") not in active:
            continue
        a, b = pos.get(raw.get("from_word")), pos.get(raw.get("to_word"))
        if a is not None and b is not None and a <= b:
            out.update(kept_ids[a:b + 1])
    return out


def _glossary(project) -> tuple[str, ...]:
    """The brief's names plus English terms the creator confirmed on earlier reels (learnings/glossary.yaml)."""
    from reels.learn.glossary import english_terms

    return tuple(dict.fromkeys([*(str(g) for g in project.brief().get("glossary") or []), *english_terms()]))


def caption_display(caps: dict, preset: dict) -> str:
    return str(caps.get("display") or (preset.get("captions") or {}).get("display") or "hybrid")


def _quiet_windows(caps: dict, preset: dict, inserts: list) -> list[tuple[float, float]]:
    """Caption-free windows: full-frame cards while `suppress_during_inserts` is on (plan, else preset; default on),
    overlays placed in the caption band (`"band": true`), and in `hybrid` display every visual beat on screen: one
    focal element at a time, the graphic carries the words (creator, 2026-12-10)."""
    pc = preset.get("captions") or {}
    on = caps.get("suppress_during_inserts", pc.get("suppress_during_inserts", True))
    hybrid = caption_display(caps, preset) == "hybrid"
    # An overlay that takes the caption band always clears it: two things in one place is never right.
    # A designed phrase (Speech Design) IS the caption for its words: the band steps aside in every display. Its hero
    # set behind the head is only the one word, so the band keeps the sentence running under it (the reference look).
    def deep_word(i) -> bool:
        return getattr(i, "source", "") == "speech" and getattr(i, "mode", "overlay") == "behind"

    return [(i.start, i.end) for i in inserts
            if not deep_word(i) and ((on and getattr(i, "mode", "overlay") == "card") or getattr(i, "band", False)
                                     or getattr(i, "source", "") == "speech"
                                     or (hybrid and getattr(i, "mode", "overlay") in ("overlay", "behind")))]


class InsertsOnFaces(ProjectError):
    """An insert would sit on a face. `fixes` maps insert id to the free spot the check found ({x, y, scale})."""

    def __init__(self, message: str, fixes: dict):
        super().__init__(message)
        self.fixes = fixes


def _refuse_inserts_on_faces(inserts, segments, crops, faces, probes, platform, hands: dict | None = None) -> None:
    """Stop before encoding if an insert would sit on a face, and say where it fits instead."""
    from reels.plan.inserts import face_hits, free_spot
    from reels.qa.checks import faces_in_output

    info = {"segments": [{"source": s.source, "start": s.start, "end": s.end, "crop": c.__dict__, "layout": getattr(s, "layout", None)}
                         for s, c in zip(segments, crops)]}
    faces_out = faces_in_output(info, faces, probes)
    from reels.qa.checks import hands_in_output

    hands_out = hands_in_output(info, hands or {}, probes)
    cz = caption_zone(platform)
    zone = {**(platform.get("safe_zone") or {"x": [65, 1015], "y": [270, 1250]}),
            "band_top": cz["band_top"], "band_bottom": cz["y"][1]}
    notes = []
    from reels.plan.caption_routing import CARD_H
    from reels.plan.caption_routing import routes as caption_routes
    from reels.plan.placement import place as compositor_place

    # Captions, graphics and the speaker are decided together: fixed graphics (the creator's, stage clips) first, then
    # the caption strips that move off faces, then each automatic graphic around all of them and around each other.
    obstacles = fixed_rects(inserts)
    from reels.plan.caption_routing import cut_times

    for a, b, y in caption_routes(faces_out, caption_zone(platform), blocked=obstacles, hands=hands_out, cuts=cut_times(segments)):
        obstacles.append((a, b, (zone["x"][0], y, zone["x"][1], y + CARD_H)))
    for ins in sorted(inserts, key=lambda i: i.start):   # Phase 17: the compositor places `place: auto` overlays
        if ins.place == "auto" and ins.mode == "overlay":
            spot = compositor_place(ins, faces_out, zone, obstacles, hands_out)
            if spot:
                notes.append(f"placed {ins.id}: x {spot[0]}, y {spot[1]}, scale {spot[2]} ({spot[3]})")
                ins.x, ins.y, ins.scale = spot[0], spot[1], spot[2]
                from reels.plan.inserts import painted_rect

                obstacles.append((ins.start, ins.end, painted_rect(ins)))
    hits = face_hits(inserts, faces_out)
    if not hits:
        return notes
    lines, fixes = [], {}
    for iid, t in hits:
        ins = next(i for i in inserts if i.id == iid)
        spot = free_spot(ins, faces_out, zone)
        if spot:
            fixes[iid] = {"x": spot[0], "y": spot[1]}
        hint = f'set "x": {spot[0]}, "y": {spot[1]} (clear of the face, hair and captions)' if spot else None
        if hint is None:
            from dataclasses import replace

            for scale in [round(ins.scale - 0.05 * k, 2) for k in range(1, 12)]:
                if scale < 0.3:
                    break
                spot = free_spot(replace(ins, scale=scale), faces_out, zone)
                if spot:
                    fixes[iid] = {"x": spot[0], "y": spot[1], "scale": scale}
                    hint = f'no free spot at scale {ins.scale}; it fits at "scale": {scale}, "x": {spot[0]}, "y": {spot[1]}'
                    break
        hint = hint or "no free spot even at scale 0.3: put it on other words (a wider shot) or drop it"
        lines.append(f"insert {iid} covers a face at {t:.1f} s; {hint}")
    raise InsertsOnFaces("an insert would sit on a face:\n  " + "\n  ".join(lines), fixes)


RENDER_MIN_FREE_GB = 3.0     # a draft or final reel is tens of MB; this stops a full drive, not a tight one


def wants_segment_cache(final: bool, flag: bool | None, preset: dict) -> bool:
    """The draft segment cache is opt-in (flag, else preset `render.segment_cache`) and never applies to a final render."""
    if final:
        return False
    return bool(flag) if flag is not None else bool((preset.get("render") or {}).get("segment_cache"))


def run_render(slug: str, final: bool, log=print, segment_cache: bool | None = None, audio: str | None = None) -> Path:
    """`audio`: draft only, "original" or "separated" to hear a draft either way whatever the plan says (a final
    always follows the plan's `audio.separation`)."""
    if final and audio:
        raise ProjectError("--audio is for drafts; a final follows the plan's audio.separation")
    project = Project.open(slug)
    repo = find_repo_root()
    from reels.learn.history import snapshot

    snapshot(project.root, "final render" if final else "draft render")
    plan, result, platform, preset = load_and_validate(project)
    for w in result.warnings:
        log(f"warning: {w}")
    if not result.ok:
        raise ProjectError("edit_plan.json has errors; run `uv run reels plan validate "
                           f"{slug}`:\n  " + "\n  ".join(result.errors))
    from reels.plan.asr_fix import unconfirmed_on_screen

    misheard = unconfirmed_on_screen(project, plan, result.segments, load_words(project))
    if misheard:
        raise ProjectError("a graphic would show a word the speech engine misheard (audit 2026-12-13: these reached an "
                           "approved final):\n  " + "\n  ".join(h["message"] for h in misheard))
    if final:
        approved = check_approved(project.plan_path, project.approved_path,
                                  repo / "presets" / f"{plan.get('preset')}.yaml",
                                  inputs=render_inputs(project, json.loads(project.plan_path.read_text(encoding="utf-8"))))
        if approved.get("uncovered"):
            log("warning: this approval was made before approvals covered " + ", ".join(approved["uncovered"])
                + f", so a change to them since cannot be detected; approve again (`uv run reels approve {slug}`) "
                "to cover them")
        if approved.get("inputs") is None:
            log("warning: this approval was made before approvals covered the transcript, brief, caption glossary, music "
                "and graphic files, so a change to them since cannot be detected; run `uv run reels approve "
                f"{slug}` again to cover them")
        if "qa_patch_sha256" in approved and approved["qa_patch_sha256"] != patch_sha256(project.root):
            log("warning: the QA patch changed after you approved (mechanical fixes only); "
                "the final render uses the current qa_patch.json")

    import tempfile

    from reels.diskguard import free_space_guard

    # The encode writes a temp file next to the output and FFmpeg scratch in the temp folder: check both drives first.
    free_space_guard([project.root, Path(tempfile.gettempdir())], need_gb=RENDER_MIN_FREE_GB, what="render")

    probes = project.read_json(project.analysis / "probe.json")
    faces = project.read_json(project.analysis / "faces.json") if (project.analysis / "faces.json").exists() else {}
    sources = {name: str(project.raw / name) for name in probes}
    segments = result.segments

    preset = resolve_look(project, preset)
    default_push = float((preset.get("punch_in") or {}).get("push_in") or 1.0)
    words_by_id = {w.id: w for w in load_words(project)}
    ramp_zooms, motions = plan_motion(segments, default_push, _moment_factors(result, segments),
                                      {w: (x.start, x.end) for w, x in words_by_id.items()})
    # The enhancement stage (reels enhance): per-scene grade, steadying, the measured voice chain, ducking, fades.
    from reels.enhance import render as enhance_render

    enh = enhance_render.for_render(project, plan, preset, segments, words_by_id, log)
    if enh and enh["margins"]:
        ramp_zooms = {**ramp_zooms, **{k: round(ramp_zooms.get(k, segments[k].zoom) * m, 4)
                                       for k, m in enh["margins"].items()}}
    crops, framing = framing_for(segments, probes, faces, ramp_zooms)
    if enh:
        from reels.enhance.measure import load as load_enhance

        enhance_render.steady(crops, segments, enh, (load_enhance(project) or {}).get("takes") or {}, probes)
        for n in enh["notes"]:
            log(f"enhance  {n}")
    looks = (enh or {}).get("looks")
    blind = [s.id for s, how in zip(segments, framing) if "no eye data" in how]
    if blind:
        log(f"warning: framing.grid is on but {len(blind)} segment(s) have no eye data ({', '.join(blind[:4])}"
            f"{'...' if len(blind) > 4 else ''}): they keep the face-centre framing. Run `uv run reels eyes {slug}`.")
    soft = [s.id for s in segments if probes[s.source]["height"] / s.zoom < OUT_H * 0.98]
    if soft:
        zooms = sorted({s.zoom for s in segments if s.id in soft})
        heights = sorted({probes[s.source]["height"] for s in segments if s.id in soft})
        log(f"warning: {len(soft)} of {len(segments)} segments enlarge the image "
            f"({'/'.join(f'{z:g}x' for z in zooms)} on a {'/'.join(map(str, heights))} px tall source), so they "
            f"look slightly soft. Film in 4K for sharp punch-ins.")

    if result.inserts:
        from reels.ingest.hands import load as load_hands

        hands = load_hands(project.root)
        if not hands and any(i.place == "auto" for i in result.inserts):
            log("note: no hand data, so automatic graphics keep off the face and torso only. `uv run reels hands "
                f"{slug}` adds the hands (CPU, cached).")
        for note in _refuse_inserts_on_faces(result.inserts, segments, crops, faces, probes, platform, hands) or []:
            log(note)
        followers = [i for i in result.inserts if getattr(i, "follow", "")]
        if followers:
            # Text attached to a tracked object: after placement (it keeps its place relative to the head), the graphic
            # rides with the face; its own x/y keys, if any, win.
            from reels.plan.inserts import follow_track

            out_faces = faces_in_frame(project, result, preset)
            for i in followers:
                tr = follow_track(i.start, i.end, out_faces)
                if tr:
                    i.motion = {**tr, **(i.motion or {})}
                    log(f"{i.id}: follows the face ({len(tr['x'].keys)} keys)")

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir = project.renders / ("final" if final else "draft")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / (f"{slug}.mp4" if final else f"{slug}-{stamp}.mp4")
    work = project.renders / "work" / stamp
    work.mkdir(parents=True, exist_ok=True)

    patch = load_patch(project.root, plan)
    plan = apply_to_plan(plan, patch)
    ass_name = None
    for line in caption_conflicts(project, plan, result, preset, platform, patch):
        log(f"warning: {line}")
    ass = caption_text_for(project, plan, result, preset, platform, patch)
    if ass is not None:
        ass_name = "captions.ass"
        (work / ass_name).write_text(ass, encoding="utf-8")
        from reels.qa.glyphs import ass_texts, coverage, missing

        covered = coverage(repo / "fonts")
        lost = sorted({ch for _, text in ass_texts(work / ass_name) for ch in missing(text, covered)}) if covered else []
        if lost:
            log("warning: no bundled font has " + ", ".join(f"{c!r} (U+{ord(c):04X})" for c in lost)
                + ": it will fall back to a system font or a box; fix it in word_overrides or add a font to fonts/")
    # Relative, forward-slash paths keep Windows drive colons out of the filter string.
    fonts_rel = fonts_dir_for(work, repo / "fonts")

    t0 = time.perf_counter()
    # Relative paths (FFmpeg runs with cwd=work) keep the command short: each segment is one input.
    def short(path: str) -> str:
        try:
            return os.path.relpath(path, work)
        except ValueError:            # another drive
            return path
    pushes = [s.push or default_push for s in segments]
    # Phase 19: draft only, opt-in. Each cacheable segment's picture is rendered once and reused until it changes.
    use_segcache = wants_segment_cache(final, segment_cache, preset)
    seg_clips: dict[int, str] = {}
    seg_stats: dict | None = None
    if use_segcache:
        from reels.render import segment_cache as segcache

        seg_clips, seg_stats = segcache.prepare(project.root, segments, crops, sources, pushes, motions,
                                                preset.get("grade_filter", ""), preset.get("finish_filter", ""),
                                                (preset.get("theme") or {}).get("deep"), log=log, looks=looks)
        log(f"segment cache: {seg_stats['hits']} reused, {seg_stats['built']} built, {seg_stats['skipped']} live")
    inputs = segment_inputs(segments, {name: short(path) for name, path in sources.items()},
                            {k: short(v) for k, v in seg_clips.items()})
    insert_inputs = [arg for ins in result.inserts for arg in ("-i", short(str(project.root / ins.file)))]
    # Audio extras go after the inserts: the SFX stem (all cues pre-mixed) and the licensed music bed (looped).
    from reels.plan.sfx import build_stem

    stem = build_stem(result.sfx, result.duration, work)
    audio_inputs = (["-i", stem.name] if stem else []) + (
        ["-stream_loop", "-1", "-i", short(str(repo / result.music["file"]))] if result.music else [])
    voice_target = float((platform.get("loudness") or {}).get("integrated_lufs", -14))

    polish = bool((preset.get("audio") or {}).get("voice_polish"))
    noisy = _noisy_room(project)
    from reels.plan.moments import music_envelope

    env = music_envelope(result.moments)

    # Phase 18 (all optional, all measured; plan/sound.py): take leveling, room tone, a speech-presence dip under music
    from reels.plan import prosody as prosody_mod
    from reels.plan import sound

    audio_cfg = preset.get("audio") or {}
    plan_audio = plan.get("audio") if isinstance(plan.get("audio"), dict) else {}
    diag = project.read_json(project.analysis / "diagnostics.json") if (project.analysis / "diagnostics.json").exists() else None
    gains: list[float] = []
    if plan_audio.get("level_takes", audio_cfg.get("level_takes", False)):
        pros = prosody_mod.by_id(prosody_mod.load(project))
        gains, level_notes = sound.take_gains(segments, pros)
        if not pros:
            log("sound  leveling asked for but analysis/prosody.json is missing (run `reels prosody`): skipped")
        for n in level_notes:
            log(f"sound  level {n}")
    if not any(gains) and (enh or {}).get("balance"):
        gains = list(enh["balance"])                  # the enhancement stage's take balance (measured speech levels)
    if (enh or {}).get("take_eq"):                    # ... and its take tone match, after the gain, before the chain
        base = gains or [0.0] * len(segments)
        gains = [(base[k] if k < len(base) else 0.0, eq) for k, eq in enumerate(enh["take_eq"])]
    room_db = sound.room_tone_db(diag, audio_cfg, plan_audio)
    dip = sound.music_dip(audio_cfg, plan_audio)

    def mix_for(first_extra: int) -> dict | None:
        if not stem and not result.music and not polish and room_db is None and not (enh or {}).get("voice"):
            return None
        music = {**result.music, "idx": first_extra + (1 if stem else 0)} if result.music else None
        return {"duration": result.duration, "sfx_idx": first_extra if stem else None, "music": music,
                "voice_target_lufs": voice_target, "polish": polish, "noisy": noisy, "music_env": env,
                "room_tone_db": room_db, "music_dip": dip, "voice": (enh or {}).get("voice"),
                "duck": (enh or {}).get("duck")}

    # Optional separated audio (reels.audio.separate): each segment's sound from the take's remixed voice + music,
    # seeked exactly like the take. Appended after every other input, so no existing index moves.
    from reels.audio import separate as sep

    remixed = sep.for_render(project, plan, load_words(project), sorted({s.source for s in segments}), audio, final, log)
    sep_inputs = [a for s in segments for a in ("-ss", f"{s.start:.4f}", "-t", f"{s.duration + 0.25:.4f}",
                                                "-i", short(str(remixed[s.source])))] if remixed else []

    def sep_idx(first: int) -> list[int] | None:
        return [first + k for k in range(len(segments))] if remixed else None

    loudnorm = _measure_loudness(inputs + audio_inputs + sep_inputs, segments, work, platform.get("loudness") or {},
                                 mix_for(len(segments)), gains, sep_idx(_n_inputs(inputs + audio_inputs)))
    if patch.get("gain_db"):
        loudnorm += f",volume={float(patch['gain_db']):+.2f}dB"
    graph = work / "graph.txt"
    mattes, matte_inputs, behind_report = _behind_mattes(project, result.inserts, segments, crops, motions, sources,
                                                         len(segments) + len(result.inserts), short, log)
    lmattes, lmatte_inputs, cutout_report = _layout_mattes(project, segments, crops, motions, sources,
                                                           len(segments) + len(result.inserts) + len(matte_inputs) // 2, short, log)
    matte_inputs = [*matte_inputs, *lmatte_inputs]
    graph.write_text(filtergraph(segments, crops, ass_name, fonts_rel, loudnorm, result.inserts, pushes,
                                 mix_for(len(segments) + len(result.inserts) + len(matte_inputs) // 2), mattes,
                                 motions, preset.get("grade_filter", ""), preset.get("finish_filter", ""),
                                 (preset.get("theme") or {}).get("deep"), layout_mattes=lmattes, gains=gains, cached=set(seg_clips),
                                 audio_idx=sep_idx(_n_inputs(inputs + insert_inputs + matte_inputs + audio_inputs)),
                                 looks=looks, master_fades=(enh or {}).get("fades", "")),
                     encoding="utf-8")

    nvenc = _nvenc_available(repo)
    max_mbps = int(((platform.get("output") or {}).get("bitrate_mbps") or [8, 16])[-1])
    tmp_out = work / "out.mp4"
    run([tool("ffmpeg"), "-y", "-hide_banner", "-nostats", "-v", "error", *inputs, *insert_inputs, *matte_inputs, *audio_inputs,
         *sep_inputs, "-/filter_complex", graph.name,
         "-map", "[vout]", "-map", "[aout]", *encoder_args(final, nvenc, max_mbps), tmp_out.name], cwd=work)
    shutil.move(str(tmp_out), out_path)

    report = {
        "slug": slug, "mode": "final" if final else "draft", "output": str(out_path), "segment_cache": seg_stats,
        "encoder": "h264_nvenc" if nvenc else "libx264", "seconds": round(time.perf_counter() - t0, 1),
        "duration": round(result.duration, 3), "loudnorm": loudnorm, "platform": plan.get("platform"),
        "work_dir": str(work), "captions_ass": str(work / ass_name) if ass_name else None,
        "qa_patch": patch or None,
        "sfx": [{"id": c.id, "sound": c.sound, "time": c.time, "start": c.start, "file": c.file, "gain_db": c.gain_db,
                 "align": c.align}
                for c in result.sfx],
        "sfx_stem": str(stem) if stem else None,
        "audio_source": "separated" if remixed else "original",
        "separated_audio": {k: str(v) for k, v in remixed.items()} if remixed else None,
        "behind": behind_report,
        "cutout": cutout_report,
        "enhance": {"notes": enh["notes"], "grades": [lk["grade"] for lk in looks] if looks else None,
                    "correction": [lay["correction"] for lay in enh.get("layers") or []] or None,
                    "look": [lay["look"] for lay in enh.get("layers") or []] or None,
                    "steadied": [segments[k].id for k in enh["margins"]], "voice": enh["voice"],
                    "duck": enh["duck"], "fades": enh["fades"], "balance": enh.get("balance"),
                    "take_eq": enh.get("take_eq")} if enh else None,
        "halo": (preset.get("captions") or {}).get("halo") is True,   # the measured look turned the caption halo on
        "moments": [{"id": m.id, "type": m.type, "start": m.start, "end": m.end} for m in result.moments],
        "music": result.music,
        "inserts": [{"id": i.id, "file": i.file, "start": i.start, "end": i.end, "box": list(box(i)), "mode": getattr(i, "mode", "overlay"),
                     "painted": list(painted_rect(i)),
                     "actions": [list(a) for a in getattr(i, "actions", ()) or ()]}
                    for i in result.inserts],
        "segments": [{"id": s.id, "source": s.source, "start": s.start, "end": s.end, "zoom": s.zoom,
                      "crop": c.__dict__, "layout": getattr(s, "layout", None), "framing": how, "transition": getattr(s, "transition", "ease")}
                     for s, c, how in zip(segments, crops, framing)],
    }
    report["manifest"] = render_manifest(repo, plan, preset, platform, report)
    (out_dir / (out_path.stem + ".render.json")).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for note in caption_sidecars(project, plan, result, preset, out_path):
        log(note)
    log(f"rendered {out_path} ({result.duration:.1f} s, {report['encoder']}, {report['seconds']} s)")
    if not final:
        print("Draft only. Approve with `uv run reels approve "
              f"{slug}` in your own terminal, then `uv run reels render {slug} --final`.", file=sys.stderr)
    return out_path


def _ffmpeg_version() -> str:
    import subprocess

    try:
        out = subprocess.run([tool("ffmpeg"), "-hide_banner", "-version"], capture_output=True, text=True, timeout=20)
        return (out.stdout.splitlines() or ["?"])[0]
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def render_manifest(repo: Path, plan: dict, preset: dict, platform: dict, report: dict) -> dict:
    """What made this video, so it can be reproduced and audited (knowledge base 30.2): renderer versions, the
    preset and platform profile, fonts, fixed seeds, and every fallback the render took. The render report around it
    already lists segments, inserts, sound and captions."""
    from reels.render.graph import FPS, OUT_W, ROOM_SEED

    hf = "unknown"
    try:
        hf = json.loads((repo / "hyperframes" / "package.json").read_text(encoding="utf-8"))["dependencies"]["hyperframes"]
    except (OSError, ValueError, KeyError):
        pass
    fallbacks = []
    for b in report.get("behind") or []:
        if isinstance(b, dict) and b.get("fallback_reason"):
            fallbacks.append({"what": f"behind text {b.get('id')}", "why": b["fallback_reason"]})
    for c in report.get("cutout") or []:
        if isinstance(c, dict) and (c.get("fallback_reason") or c.get("fallback")):
            fallbacks.append({"what": f"cutout {c.get('id', '?')}", "why": c.get("fallback_reason") or c.get("fallback")})
    if not report.get("captions_ass"):
        fallbacks.append({"what": "captions", "why": "no caption file was built for this render"})
    return {
        "created_at_utc": datetime.utcnow().replace(microsecond=0).isoformat() + "Z",
        "output": {"width": OUT_W, "height": OUT_H, "fps": FPS, "duration_s": report.get("duration"),
                   "encoder": report.get("encoder")},
        "renderer": {"ffmpeg": _ffmpeg_version(), "hyperframes": hf},
        "profiles": {"preset": plan.get("preset"), "platform": plan.get("platform"),
                     "loudness": platform.get("loudness"), "safe_zone": platform.get("safe_zone")},
        "fonts": sorted(p.name for p in (repo / "fonts").glob("*.[ot]tf")),
        "grade": preset.get("grade"),
        "seeds": {"room_tone": ROOM_SEED},
        "fallbacks_used": fallbacks,
    }


def card_clip_spec(slug: str, insert_id: str, total_s: float) -> dict:
    """What card_clip would cut, without cutting it: the source file, the framed window (crop, ramps, push,
    moments) and where the face sits in that frame. Cheap, so the insert cache can key on it before any render."""
    from reels.cutout.run import source_window

    project = Project.open(slug)
    plan, result, _, preset = load_and_validate(project)
    ins = next((i for i in result.inserts if i.id == insert_id), None)
    if ins is None:
        raise ProjectError(f"no insert {insert_id!r} in the plan")
    probes = project.read_json(project.analysis / "probe.json")
    faces = project.read_json(project.analysis / "faces.json") if (project.analysis / "faces.json").exists() else {}
    default_push = float((preset.get("punch_in") or {}).get("push_in") or 1.0)
    zooms, motions = plan_motion(result.segments, default_push, _moment_factors(result, result.segments),
                                      word_times_of(project))
    crops, _ = framing_for(result.segments, probes, faces, zooms)
    t, k = 0.0, 0
    for k, s in enumerate(result.segments):
        if t - 1e-6 <= ins.start < t + s.duration:
            break
        t += s.duration
    seg, crop = result.segments[k], crops[k]
    end = min(ins.start + total_s, t + seg.duration)
    win = source_window(seg, crop, motions[k], ins.start, end, t, preroll=0.0)
    win["frames"] = round(total_s * 30)
    fx, fy = 540.0, 760.0
    src_t = seg.start + (ins.start - t) + total_s / 2
    p = probes[seg.source]
    samples = [s for s in (faces.get(seg.source) or {}).get("samples", []) if s.get("faces")]
    if samples:
        near = min(samples, key=lambda s: abs(s["t"] - src_t))
        f = max(near["faces"], key=lambda f: f["w"])
        from reels.render.graph import picture_map

        kx, ky, ox, oy = picture_map(crop)
        fx = (f["cx"] * p["width"] - crop.x) * kx + ox
        fy = (f["cy"] * p["height"] - crop.y) * ky + oy
    return {"source": Path(project.raw / seg.source), "win": win, "face": (round(fx, 1), round(fy, 1))}


def card_clip(slug: str, insert_id: str, total_s: float, out: Path) -> tuple[Path, tuple[float, float]]:
    """The speaker for a card's window, framed exactly as the render frames it (crop, ramps, push, moments), and
    where the face sits in that frame (output px), for the card's picture-in-picture circle."""
    from reels.cutout.run import build_clip

    spec = card_clip_spec(slug, insert_id, total_s)
    build_clip(spec["source"], spec["win"], out)
    return out, spec["face"]
