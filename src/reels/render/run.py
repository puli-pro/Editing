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

    crops, soft, framing = [], [], []
    for s in segments:
        p = probes[s.source]
        if s.center:
            center, how = s.center, "plan"
        else:
            center, how = speaker_center(faces.get(s.source) or {}, s.start, s.end)
        framing.append(how)
        crops.append(crop_for(p["width"], p["height"], s.zoom, center))
        if p["height"] / s.zoom < OUT_H * 0.98:
            soft.append(s.id)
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
    caps = plan.get("captions") or {}
    ass_name = None
    if caps.get("enabled", True):
        if caps.get("words_per_card"):
            preset = {**preset, "captions": {**(preset.get("captions") or {}), "words_per_card": caps["words_per_card"]}}
        mode = caption_mode(plan, project.brief().get("speech_language"), project.brief().get("caption_mode"))
        ass = build_ass(segments, load_words(project), overrides_map(plan), preset, platform, mode=mode,
                        y_offset=int(patch.get("caption_y_px", 0)),
                        glossary=tuple(str(g) for g in project.brief().get("glossary") or []),
                        backing=bool(patch.get("caption_backing")),
                        quiet=_quiet_windows(caps, preset, result.inserts),
                        emphasis=set(caps.get("emphasis") or []) or None)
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
    graph.write_text(filtergraph(segments, crops, ass_name, fonts_rel, loudnorm, result.inserts, pushes,
                                 mix_for(len(segments) + len(result.inserts))), encoding="utf-8")

    nvenc = _nvenc_available(repo)
    max_mbps = int(((platform.get("output") or {}).get("bitrate_mbps") or [8, 16])[-1])
    tmp_out = work / "out.mp4"
    run([tool("ffmpeg"), "-y", "-hide_banner", "-nostats", "-v", "error", *inputs, *insert_inputs, *audio_inputs,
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
