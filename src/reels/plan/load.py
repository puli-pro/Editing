"""Load a project's plan with everything validation needs."""

from __future__ import annotations

import json

from reels.asr.base import Word
from reels.paths import find_repo_root
from reels.plan.qa_patch import apply_to_plan, load_patch
from reels.plan.schema import Validation, validate
from reels.project import Project, ProjectError, load_yaml


def load_words(project: Project) -> list[Word]:
    if not project.words_path.exists():
        raise ProjectError(f"No {project.words_path.relative_to(project.root)}. Run `uv run reels ingest {project.slug}`.")
    data = project.read_json(project.words_path)
    return [Word(**w) for w in data["words"]]


def keep_pauses_in_moments(plan: dict, words: list) -> dict:
    """Segments holding a moment whose recipe says `tighten: false` (a secret, a deliberate pause) keep their pauses:
    the silence before a secret is the tension, tightening would cut it."""
    from reels.plan.moments import library

    lib = library()
    keep = {m.get("from_word") for m in plan.get("moments") or [] if lib.get(m.get("type"), {}).get("tighten") is False}
    if not keep:
        return plan
    order = {w.id: i for i, w in enumerate(words)}
    segs = []
    for s in plan.get("segments") or []:
        a, b = order.get(s.get("from_word"), -1), order.get(s.get("to_word"), -1)
        hit = any(a <= order.get(w, -2) <= b for w in keep)
        segs.append({**s, "tighten": False} if hit and "tighten" not in s else s)
    return {**plan, "segments": segs}


def drop_holds_broken_by_inserts(warnings: list[str], segments: list, inserts: list) -> list[str]:
    """A long-hold pacing warning is moot when an insert (card, chip, behind text) appears or leaves inside it:
    the viewer sees a change. QA's retention check measures the same thing on the render."""
    import re

    spans, t = {}, 0.0
    for s in segments:
        spans[s.id] = (t, t + s.duration)
        t += s.duration
    moments = [x for i in inserts for x in (i.start, i.end)]
    kept = []
    for w in warnings:
        m = re.match(r"pacing: (\S+) holds", w)
        if m:
            ids = [i for i in m.group(1).split("+") if i in spans]
            if ids:
                a, b = spans[ids[0]][0], spans[ids[-1]][1]
                # the longest unchanged stretch once insert moments are counted as changes
                cuts = sorted([a, *[x for x in moments if a < x < b], b])
                longest = max(y - x for x, y in zip(cuts, cuts[1:]))
                limit = float(re.search(r"limit ([\d.]+) s", w).group(1)) if re.search(r"limit ([\d.]+) s", w) else 8
                if longest <= limit:
                    continue
        kept.append(w)
    return kept


def tighten_setting(project: Project, plan: dict, preset: dict) -> tuple[int | None, str | None]:
    """Pause tightening ("cut every breath"): the plan's `tighten_pauses_ms` (a number, or false) wins; else the
    preset's `pacing.auto_tighten` with its `cut_pauses_longer_than_ms` floor. Never automatic on a music bed:
    cutting the pauses would chop the music (the creator's first clip)."""
    if "tighten_pauses_ms" in plan:
        value = plan["tighten_pauses_ms"]
        return (int(value) if value else None), None
    pacing = preset.get("pacing") or {}
    if not pacing.get("auto_tighten"):
        return None, None
    floor = pacing.get("cut_pauses_longer_than_ms") or [250]
    diag = project.analysis / "diagnostics.json"
    if diag.exists():
        sources = (project.read_json(diag).get("sources") or {}).values()
        if any(s.get("music_bed") for s in sources):
            return None, ("tightening off: music bed under the voice (cuts would chop the music); "
                          "set \"tighten_pauses_ms\" in the plan to force it")
    return int(floor[0] if isinstance(floor, list) else floor), None


def _shots(project: Project) -> dict:
    from reels.ingest import shots as shots_mod

    return shots_mod.load(project)


def load_and_validate(project: Project, with_patch: bool = True) -> tuple[dict, Validation, dict, dict]:
    """Returns (plan, validation, platform spec, preset).

    With `with_patch`, qa_patch.json's whitelisted changes (cut padding, words per card) are
    applied to an in-memory copy before resolving; the file on disk, and its hash, never change.
    """
    if not project.plan_path.exists():
        raise ProjectError(f"No edit_plan.json in {project.root}. The reels-plan skill writes it.")
    try:
        plan = json.loads(project.plan_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ProjectError(f"edit_plan.json is not valid JSON: {exc}") from None

    repo = find_repo_root()
    presets = {p.stem: p for p in (repo / "presets").glob("*.yaml")}
    from reels.plan import style as sty

    # The plan's `style` block (reels style: decided from this video's content) is merged over the preset here, so
    # validation, the render, QA and every planner read one effective look.
    name = "editorial" if plan.get("preset") in (None, "", "auto") else plan["preset"]
    preset = sty.effective(load_yaml(presets[name]) if name in presets else {}, plan)
    platform_file = repo / "platforms" / f"{plan.get('platform')}.yaml"
    platform = load_yaml(platform_file) if platform_file.exists() else {}
    probes = project.read_json(project.analysis / "probe.json")
    durations = {name: p["duration"] for name, p in probes.items()}
    max_zoom = float((preset.get("punch_in") or {}).get("max_zoom_from_4k", 2.0))

    brief = project.brief()
    speech_language = project.speech_language()
    rendered_plan = apply_to_plan(plan, load_patch(project.root, plan)) if with_patch else plan
    max_hold = float((preset.get("pacing") or {}).get("allow_hold_up_to_s", 8))
    words = load_words(project)
    font_errors = []
    for key in ("font_latin", "font_telugu"):
        spec = (preset.get("captions") or {}).get(key)
        if isinstance(spec, dict) and not (repo / "fonts" / str(spec.get("file", ""))).is_file():
            # libass would silently fall back to another font: fail loudly instead.
            font_errors.append(f"preset {plan.get('preset')}: captions.{key} file fonts/{spec.get('file')} is missing")
    rendered_plan = keep_pauses_in_moments(rendered_plan, words)
    tighten_ms, tighten_note = tighten_setting(project, rendered_plan, preset)
    result = validate(rendered_plan, words, durations, platform, max_zoom, set(presets),
                      speech_language, max_hold, brief.get("caption_mode"), brief.get("target_seconds"),
                      tighten_ms, shots=_shots(project))
    if tighten_note:
        result.warnings.append(tighten_note)
    lang_warn = project.language_confirmation_needed()
    if lang_warn:
        from reels.ingest.run import confirmation_hint

        result.warnings.append(confirmation_hint(project.slug, lang_warn["chosen"], lang_warn["reasons"]))
    for s in result.segments:                            # a framed card takes the source's own shape (render/layout.py)
        if isinstance(s.layout, dict) and s.layout.get("mode") == "framed" and s.source in probes:
            p = probes[s.source]
            s.layout = {**s.layout, "aspect": round(p["height"] / max(p["width"], 1), 4)}
    result.errors += font_errors
    result.errors += sty.validate(plan.get("style"), repo)
    from reels.plan.speech_design import check as speech_check

    result.errors += speech_check(plan)
    from reels.plan.brief_check import must_keep_check

    if result.segments:                                  # a line the creator marked must_keep is in the cut
        mk_errors, mk_warnings = must_keep_check(brief, words, result.segments)
        result.errors += mk_errors
        result.warnings += mk_warnings
    from reels.plan.fingerprints import transcript_check

    t_errors, t_warnings = transcript_check(project, plan)
    result.errors += t_errors
    result.warnings += t_warnings
    if result.segments and rendered_plan.get("inserts"):
        from reels.plan import inserts as ins

        resolved, errors, warnings = ins.resolve(rendered_plan, result.segments, words, result.duration)
        from reels.render.captions_ass import caption_zone

        cz = caption_zone(platform)
        file_errors, file_warnings = ins.check_files(project.root, resolved,
                                                     {**(platform.get("safe_zone") or {"x": [65, 1015], "y": [270, 1250]}),
                                                      "band_top": cz["band_top"], "band_bottom": cz["y"][1]})
        result.inserts = resolved
        result.errors += errors + file_errors
        from reels.plan.fingerprints import check_inserts, contexts_for

        stale, unstamped = check_inserts(project.root, plan, contexts_for(project.root, plan, resolved, result.segments, words))
        result.errors += [f"insert {i}: the graphic is out of date ({what} changed after it was drawn); "
                          f"run `uv run reels insert {project.slug} {i}`" for i, what in stale]
        result.warnings += [f"insert {i}: drawn before graphics were fingerprinted, so a change to it cannot be seen; "
                            f"run `uv run reels insert {project.slug} {i}` once to stamp it" for i in unstamped]
        from reels.plan.asr_fix import unconfirmed_on_screen

        for hit in unconfirmed_on_screen(project, plan, result.segments, words):
            result.warnings.append(hit["message"] + "; the draft and the final refuse to render it until it is answered")
        result.warnings = drop_holds_broken_by_inserts(result.warnings, result.segments, resolved)
        result.warnings += warnings + file_warnings
    if result.segments and rendered_plan.get("moments"):
        from reels.plan import moments as mo

        result.moments, errors, warnings = mo.resolve(rendered_plan, result.segments, words)
        result.errors += errors
        result.warnings += warnings
    if result.segments:
        from reels.plan import music as mus
        from reels.plan import sfx

        cfg = preset.get("sfx") if isinstance(preset.get("sfx"), dict) else {}
        moment_sounds = any((m.recipe.get("sfx") or {}).get(k) for m in result.moments for k in ("before", "land"))
        needs_kit = bool(rendered_plan.get("sfx")) or moment_sounds or (rendered_plan.get("sfx_auto", True) and any(
            v and v != "none" for v in (cfg.get("auto") or {}).values()))
        kit = None
        if needs_kit:
            try:
                kit = sfx.load_kit(str(cfg.get("kit", "crisp")), repo)
            except FileNotFoundError as exc:
                result.errors.append(f"sfx: {exc}")
        if kit is not None:
            cues, errors, warnings = sfx.resolve(rendered_plan, result.segments, words, result.inserts, preset, kit,
                                                 result.moments)
            result.sfx = cues
            result.errors += errors
            result.warnings += warnings
        result.music, errors, warnings = mus.resolve(rendered_plan, platform, result.duration, repo)
        result.errors += errors
        result.warnings += warnings
    return plan, result, platform, preset
