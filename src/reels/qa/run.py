"""`reels qa <slug> [--fix] [--render PATH] [--no-drift]`.

Runs every deterministic check on a render and writes qa/qa_report.json and qa/sheet.jpg.
With --fix: applies whitelisted fixes to qa_patch.json, re-renders the draft and checks again,
at most MAX_FIX_LOOPS times. Problems that need a creative change (caption over a face, drift)
are reported for the plan, never patched.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from reels.paths import find_repo_root
from reels.plan.load import load_and_validate
from reels.plan.qa_patch import LIMITS, load_patch, save_patch
from reels.project import Project
from reels.qa.checks import (Finding, check_captions, check_contrast, check_loudness, check_behind, check_retention,
                             check_sfx_timing, check_spec, check_uncaptioned, parse_ass_events)
from reels.qa.drift import check_drift, latest_render
from reels.qa.sheet import build_sheet
from reels.render.run import fonts_dir_for

MAX_FIX_LOOPS = 2


def run_checks(slug: str, render: Path | None = None, drift: bool = True) -> dict:
    project = Project.open(slug)
    plan, result, platform, _ = load_and_validate(project)
    render = render or latest_render(project)
    info_path = render.with_name(render.stem + ".render.json")
    info = json.loads(info_path.read_text(encoding="utf-8")) if info_path.exists() else None

    findings: list[Finding] = []
    findings += check_spec(render, platform)
    findings += check_loudness(render, platform)
    if info:
        probes = project.read_json(project.analysis / "probe.json")
        faces_path = project.analysis / "faces.json"
        faces = project.read_json(faces_path) if faces_path.exists() else {}
        work = Path(info["work_dir"]) if info.get("work_dir") else project.renders
        findings += check_captions(info, platform, faces, probes, fonts_dir_for(work, find_repo_root() / "fonts"))
        from reels.plan.load import load_words
        from reels.plan.schema import overrides_map
        from reels.render.captions_ass import timeline_words

        timed = timeline_words(result.segments, load_words(project), overrides_map(plan))
        findings += check_uncaptioned(render, timed, work)
        findings += check_sfx_timing(info)
        findings += check_behind(info)
        preset = load_and_validate(project)[3]
        hold = float((preset.get("pacing") or {}).get("allow_hold_up_to_s", 8))
        ass = info.get("captions_ass")
        starts = [s for s, _ in parse_ass_events(Path(ass))] if ass and Path(ass).exists() else []
        findings += check_retention(info, hold, starts)
        from reels.qa.framecheck import check_frames
        from reels.qa.readcheck import check_opening_frame, check_overlay_clipping, check_reading_hold

        findings += check_reading_hold(info, plan.get("inserts") or [])
        findings += check_opening_frame(render)
        findings += check_overlay_clipping(info, project.root)
        findings += check_frames(render, info)
        if info.get("captions_ass") and Path(info["captions_ass"]).exists():
            from reels.render.run import resolve_look

            accent = ((resolve_look(project, load_and_validate(project)[3]).get("captions") or {}).get("accent")) or "#FFD400"
            findings += check_contrast(render, Path(info["captions_ass"]),
                                       fonts_dir_for(work, find_repo_root() / "fonts"), accent,
                                       bool((info.get("qa_patch") or {}).get("caption_backing")) or bool(info.get("halo")))
    else:
        findings.append(Finding("captions", "warn", "render has no .render.json; caption checks skipped"))
    if drift:
        d = check_drift(slug, render)
        level = "pass" if d.get("pass") else "fail"
        msg = (f"caption sync offset {d['mean_signed_ms']:+d} ms, median {d['median_abs_ms']} ms"
               if "median_abs_ms" in d else d.get("reason", "drift not measured"))
        findings.append(Finding("caption sync", level, msg, {k: d[k] for k in d if k != "worst"}))
        if d.get("jitter_warning"):
            findings.append(Finding("caption sync", "warn", "some words differ >100 ms between transcriptions; "
                                    "listen to: " + ", ".join(f"{w['word']} @{w['at']}s" for w in d.get("worst", [])[:3])))

    sheet = build_sheet(project, render, info, platform)
    fails = [f for f in findings if f.level == "fail"]
    report = {
        "render": str(render),
        "checked_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "pass": not fails,
        "qa_patch": load_patch(project.root, plan) or None,
        "sheet": str(sheet) if sheet else None,
        "findings": [asdict(f) for f in findings],
    }
    project.write_json(project.root / "qa" / "qa_report.json", report)
    return report


def run_fix_loop(slug: str, drift: bool = True, log=print) -> dict:
    """Check, patch what is mechanically fixable, re-render the draft; at most MAX_FIX_LOOPS times."""
    from reels.render.run import run_render

    project = Project.open(slug)
    plan, _, _, _ = load_and_validate(project, with_patch=False)
    report = run_checks(slug, drift=drift)
    for loop in range(1, MAX_FIX_LOOPS + 1):
        fixes = [f for f in report["findings"] if f["level"] == "fail" and f.get("fix")]
        if report["pass"] or not fixes:
            break
        patch = load_patch(project.root, plan)
        reasons = list(patch.get("reasons", []))
        applied = []
        for f in fixes:
            change = dict(f["fix"])
            if "gain_db_delta" in change:
                total = round(patch.get("gain_db", 0.0) + change.pop("gain_db_delta"), 1)
                if abs(total) > LIMITS["gain_db"]:
                    log(f"fix loop {loop}: loudness needs {total:+.1f} dB in total, beyond the "
                        f"+/-{LIMITS['gain_db']} dB patch limit; re-render or fix the source audio")
                    continue
                change["gain_db"] = total
            patch.update(change)
            applied.append(f)
            reasons.append(f"loop {loop}: {f['message']} -> {change}")
        if not applied:
            break
        patch["reasons"] = reasons
        save_patch(project.root, patch, plan)
        log(f"fix loop {loop}: " + "; ".join(f"{f['check']} -> {f['fix']}" for f in fixes))
        run_render(slug, final=False, log=log)
        report = run_checks(slug, drift=drift)
    return report


def rebuild_sheet(slug: str, render: Path | None = None) -> Path:
    """`reels sheet`: only the contact sheet, for re-reviewing frames without a full QA run."""
    project = Project.open(slug)
    _, _, platform, _ = load_and_validate(project)
    render = render or latest_render(project)
    info_path = render.with_name(render.stem + ".render.json")
    info = json.loads(info_path.read_text(encoding="utf-8")) if info_path.exists() else None
    return build_sheet(project, render, info, platform)
