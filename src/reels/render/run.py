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
from reels.plan.load import load_and_validate, load_words
from reels.plan.qa_patch import apply_to_plan, load_patch, patch_sha256
from reels.project import Project, ProjectError
from reels.plan.schema import caption_mode, overrides_map
from reels.plan.inserts import box, painted_rect
from reels.render.captions_ass import build_ass
from reels.render.graph import OUT_H, audio_only_graph, crop_for, encoder_args, filtergraph, segment_inputs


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


def _measure_loudness(inputs: list[str], segments, work: Path, target: dict, mix: dict | None = None) -> str:
    """Two-pass loudnorm: measure the finished mix (voice, music, SFX), then normalise linearly to the target."""
    i, tp = target.get("integrated_lufs", -14), target.get("true_peak_dbtp", -1)
    graph = work / "loudness_pass1.txt"
    audio_graph, label = audio_only_graph(segments, mix)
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


def framing_for(segments, probes, faces) -> tuple[list, list[str]]:
    """The crop each segment renders with (plan centre, else the person talking), and how it was chosen."""
    crops, how_list = [], []
    for s in segments:
        p = probes[s.source]
        if s.center:
            center, how = s.center, "plan"
        else:
            center, how = speaker_center(faces.get(s.source) or {}, s.start, s.end)
        how_list.append(how)
        crops.append(crop_for(p["width"], p["height"], s.zoom, center))
    return crops, how_list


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
    crops, _ = framing_for(result.segments, probes, faces)
    default_push = float((preset.get("punch_in") or {}).get("push_in") or 1.0)
    pushes = [s.push or default_push for s in result.segments]
    sources = {name: str(project.raw / name) for name in probes}
    _, _, report = _behind_mattes(project, [ins], result.segments, crops, pushes, sources, 0, str, log)
    return report[0]


def _behind_mattes(project, inserts, segments, crops, pushes, sources, first_idx, short, log):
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
        win = source_window(segments[k], crops[k], pushes[k], ins.start, ins.end, seg_starts[k])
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


def caption_text_for(project, plan: dict, result, preset: dict, platform: dict, patch: dict) -> str | None:
    """The .ass captions exactly as the render burns them (shared with `reels golden`), or None if captions are off."""
    caps = plan.get("captions") or {}
    if not caps.get("enabled", True):
        return None
    if caps.get("words_per_card"):
        preset = {**preset, "captions": {**(preset.get("captions") or {}), "words_per_card": caps["words_per_card"]}}
    mode = caption_mode(plan, project.brief().get("speech_language"), project.brief().get("caption_mode"))
    return build_ass(result.segments, load_words(project), overrides_map(plan), preset, platform, mode=mode,
                     y_offset=int(patch.get("caption_y_px", 0)), glossary=_glossary(project),
                     backing=bool(patch.get("caption_backing")), quiet=_quiet_windows(caps, preset, result.inserts),
                     emphasis=set(caps.get("emphasis") or []) or None)


def _glossary(project) -> tuple[str, ...]:
    """The brief's names plus English terms the creator confirmed on earlier reels (learnings/glossary.yaml)."""
    from reels.learn.glossary import english_terms

    return tuple(dict.fromkeys([*(str(g) for g in project.brief().get("glossary") or []), *english_terms()]))


def _quiet_windows(caps: dict, preset: dict, inserts: list) -> list[tuple[float, float]]:
    """Caption-free windows: full-frame cards while `suppress_during_inserts` is on (plan, else preset; default on)."""
    pc = preset.get("captions") or {}
    on = caps.get("suppress_during_inserts", pc.get("suppress_during_inserts", True))
    return [(i.start, i.end) for i in inserts if on and getattr(i, "mode", "overlay") == "card"]


def _refuse_inserts_on_faces(inserts, segments, crops, faces, probes, platform) -> None:
    """Stop before encoding if an insert would sit on a face, and say where it fits instead."""
    from reels.plan.inserts import face_hits, free_spot
    from reels.qa.checks import faces_in_output

    info = {"segments": [{"source": s.source, "start": s.start, "end": s.end, "crop": c.__dict__}
                         for s, c in zip(segments, crops)]}
    faces_out = faces_in_output(info, faces, probes)
    hits = face_hits(inserts, faces_out)
    if not hits:
        return
    zone = platform.get("safe_zone") or {"x": [65, 1015], "y": [270, 1250]}
    lines = []
    for iid, t in hits:
        ins = next(i for i in inserts if i.id == iid)
        spot = free_spot(ins, faces_out, zone)
        hint = f'set "x": {spot[0]}, "y": {spot[1]} (clear of the face, hair and captions)' if spot else None
        if hint is None:
            from dataclasses import replace

            for scale in [round(ins.scale - 0.05 * k, 2) for k in range(1, 12)]:
                if scale < 0.3:
                    break
                spot = free_spot(replace(ins, scale=scale), faces_out, zone)
                if spot:
                    hint = f'no free spot at scale {ins.scale}; it fits at "scale": {scale}, "x": {spot[0]}, "y": {spot[1]}'
                    break
        hint = hint or "no free spot even at scale 0.3: put it on other words (a wider shot) or drop it"
        lines.append(f"insert {iid} covers a face at {t:.1f} s; {hint}")
    raise ProjectError("an insert would sit on a face:\n  " + "\n  ".join(lines))


def run_render(slug: str, final: bool, log=print) -> Path:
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
    if final:
        approved = check_approved(project.plan_path, project.approved_path,
                                  repo / "presets" / f"{plan.get('preset')}.yaml")
        if "qa_patch_sha256" in approved and approved["qa_patch_sha256"] != patch_sha256(project.root):
            log("warning: the QA patch changed after you approved (mechanical fixes only); "
                "the final render uses the current qa_patch.json")

    probes = project.read_json(project.analysis / "probe.json")
    faces = project.read_json(project.analysis / "faces.json") if (project.analysis / "faces.json").exists() else {}
    sources = {name: str(project.raw / name) for name in probes}
    segments = result.segments

    crops, framing = framing_for(segments, probes, faces)
    soft = [s.id for s in segments if probes[s.source]["height"] / s.zoom < OUT_H * 0.98]
    if soft:
        zooms = sorted({s.zoom for s in segments if s.id in soft})
        heights = sorted({probes[s.source]["height"] for s in segments if s.id in soft})
        log(f"warning: {len(soft)} of {len(segments)} segments enlarge the image "
            f"({'/'.join(f'{z:g}x' for z in zooms)} on a {'/'.join(map(str, heights))} px tall source), so they "
            f"look slightly soft. Film in 4K for sharp punch-ins.")

    if result.inserts:
        _refuse_inserts_on_faces(result.inserts, segments, crops, faces, probes, platform)

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir = project.renders / ("final" if final else "draft")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / (f"{slug}.mp4" if final else f"{slug}-{stamp}.mp4")
    work = project.renders / "work" / stamp
    work.mkdir(parents=True, exist_ok=True)

    patch = load_patch(project.root, plan)
    plan = apply_to_plan(plan, patch)
    ass_name = None
    ass = caption_text_for(project, plan, result, preset, platform, patch)
    if ass is not None:
        ass_name = "captions.ass"
        (work / ass_name).write_text(ass, encoding="utf-8")
    # Relative, forward-slash paths keep Windows drive colons out of the filter string.
    fonts_rel = fonts_dir_for(work, repo / "fonts")

    t0 = time.perf_counter()
    # Relative paths (FFmpeg runs with cwd=work) keep the command short: each segment is one input.
    def short(path: str) -> str:
        try:
            return os.path.relpath(path, work)
        except ValueError:            # another drive
            return path
    inputs = segment_inputs(segments, {name: short(path) for name, path in sources.items()})
    insert_inputs = [arg for ins in result.inserts for arg in ("-i", short(str(project.root / ins.file)))]
    # Audio extras go after the inserts: the SFX stem (all cues pre-mixed) and the licensed music bed (looped).
    from reels.plan.sfx import build_stem

    stem = build_stem(result.sfx, result.duration, work)
    audio_inputs = (["-i", stem.name] if stem else []) + (
        ["-stream_loop", "-1", "-i", short(str(repo / result.music["file"]))] if result.music else [])
    voice_target = float((platform.get("loudness") or {}).get("integrated_lufs", -14))

    def mix_for(first_extra: int) -> dict | None:
        if not stem and not result.music:
            return None
        music = {**result.music, "idx": first_extra + (1 if stem else 0)} if result.music else None
        return {"duration": result.duration, "sfx_idx": first_extra if stem else None, "music": music,
                "voice_target_lufs": voice_target}

    loudnorm = _measure_loudness(inputs + audio_inputs, segments, work, platform.get("loudness") or {},
                                 mix_for(len(segments)))
    if patch.get("gain_db"):
        loudnorm += f",volume={float(patch['gain_db']):+.2f}dB"
    graph = work / "graph.txt"
    default_push = float((preset.get("punch_in") or {}).get("push_in") or 1.0)
    pushes = [s.push or default_push for s in segments]
    mattes, matte_inputs, behind_report = _behind_mattes(project, result.inserts, segments, crops, pushes, sources,
                                                         len(segments) + len(result.inserts), short, log)
    graph.write_text(filtergraph(segments, crops, ass_name, fonts_rel, loudnorm, result.inserts, pushes,
                                 mix_for(len(segments) + len(result.inserts) + len(matte_inputs) // 2), mattes),
                     encoding="utf-8")

    nvenc = _nvenc_available(repo)
    max_mbps = int(((platform.get("output") or {}).get("bitrate_mbps") or [8, 16])[-1])
    tmp_out = work / "out.mp4"
    run([tool("ffmpeg"), "-y", "-hide_banner", "-nostats", "-v", "error", *inputs, *insert_inputs, *matte_inputs, *audio_inputs,
         "-/filter_complex", graph.name,
         "-map", "[vout]", "-map", "[aout]", *encoder_args(final, nvenc, max_mbps), tmp_out.name], cwd=work)
    shutil.move(str(tmp_out), out_path)

    report = {
        "slug": slug, "mode": "final" if final else "draft", "output": str(out_path),
        "encoder": "h264_nvenc" if nvenc else "libx264", "seconds": round(time.perf_counter() - t0, 1),
        "duration": round(result.duration, 3), "loudnorm": loudnorm, "platform": plan.get("platform"),
        "work_dir": str(work), "captions_ass": str(work / ass_name) if ass_name else None,
        "qa_patch": patch or None,
        "sfx": [{"id": c.id, "sound": c.sound, "time": c.time, "start": c.start, "file": c.file, "gain_db": c.gain_db,
                 "align": c.align}
                for c in result.sfx],
        "sfx_stem": str(stem) if stem else None,
        "behind": behind_report,
        "music": result.music,
        "inserts": [{"id": i.id, "file": i.file, "start": i.start, "end": i.end, "box": list(box(i)), "mode": getattr(i, "mode", "overlay"),
                     "painted": list(painted_rect(i))}
                    for i in result.inserts],
        "segments": [{"id": s.id, "source": s.source, "start": s.start, "end": s.end, "zoom": s.zoom,
                      "crop": c.__dict__, "framing": how} for s, c, how in zip(segments, crops, framing)],
    }
    (out_dir / (out_path.stem + ".render.json")).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    log(f"rendered {out_path} ({result.duration:.1f} s, {report['encoder']}, {report['seconds']} s)")
    if not final:
        print("Draft only. Approve with `uv run reels approve "
              f"{slug}` in your own terminal, then `uv run reels render {slug} --final`.", file=sys.stderr)
    return out_path
