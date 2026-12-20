"""`reels captions <slug>`: every caption word in the planned reel, with the facts needed to fix it.

The transcript is what viewers read, and on the creator's first clip about 9 of 141 words were
misheard (English tech words in Telugu script, like ఫసరింగ్ for "first setting"). Claude is good
at spotting those from context; this command gives it word IDs, timings and flags so it can
propose word_overrides for the user to confirm. Writes analysis/caption_review.md.

Flags: LOW = model confidence < 0.6; LONG = word stretched over missed speech; EN = shown in
English in te-mixed mode; FIXED = already overridden in the plan.
"""

from __future__ import annotations

from pathlib import Path

from reels.ingest.diagnose import swallowed
from reels.plan.load import load_and_validate, load_words
from reels.plan.schema import caption_mode, overrides_map
from reels.project import Project
from reels.render.captions_ass import caption_text

from reels.plan.wordplay import UNSURE_CONF as LOW_CONF   # one threshold for "the transcript is not sure"


def review(slug: str) -> Path:
    project = Project.open(slug)
    plan, result, _, _ = load_and_validate(project)
    words = {w.id: w for w in load_words(project)}
    brief = project.brief()
    mode = caption_mode(plan, brief.get("speech_language"), brief.get("caption_mode"))
    from reels.learn.glossary import english_terms, known_fixes

    glossary = tuple(dict.fromkeys([*(str(g) for g in brief.get("glossary") or []), *english_terms()]))
    known = known_fixes()
    overrides = overrides_map(plan)
    kept = [words[wid] for seg in result.segments for wid in seg.word_ids]
    spans = swallowed(kept)
    long_ids = {w.id for w in kept for a, _ in spans if w.start < a <= w.end}

    lines = [f"# Caption review: {slug}", "",
             f"Caption mode `{mode}`. {len(kept)} words in the planned reel. Flags: LOW confidence < {LOW_CONF}, "
             "LONG = stretched over speech the model missed, EN = shown in English, FIXED = override in the plan, "
             "KNOWN = fixed the same way on an earlier reel (propose it; the creator confirms).",
             "Propose fixes as word_overrides `{\"w_0042\": {\"text\": \"...\", \"was\": \"...\"}}` and ask the user "
             "to confirm them before writing them into edit_plan.json.", ""]
    for seg in result.segments:
        lines.append(f"## {seg.id}")
        for wid in seg.word_ids:
            w = words[wid]
            shown = overrides.get(wid) or caption_text(w.text, mode, glossary)
            flags = []
            if w.conf is not None and w.conf < LOW_CONF:
                flags.append("LOW")
            if wid in long_ids:
                flags.append("LONG")
            if wid in overrides:
                flags.append("FIXED")
            elif w.text in known:
                # The creator fixed this exact transcript word on an earlier reel: propose the same fix.
                k = known[w.text]
                shown = k["text"]
                flags.append(f"KNOWN x{k.get('count', 1)} from {', '.join(k.get('projects', [])[:2])}")
            elif shown != w.text:
                flags.append("EN")
            arrow = f" -> {shown}" if shown != w.text else ""
            conf = f"{w.conf:.2f}" if w.conf is not None else "  - "
            lines.append(f"{wid} {w.start:6.2f} {conf} {w.text}{arrow}" + (f"  [{' '.join(flags)}]" if flags else ""))
        lines.append("")
    out = project.analysis / "caption_review.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def formats_report(slug: str) -> Path:
    """`reels captions <slug> --formats`: a preview of the planned reel's captions in every format of its speech, card
    by card, so the creator can choose one. The video uses only the chosen one. Writes analysis/caption_formats.md."""
    from reels.learn.glossary import english_terms
    from reels.render import caption_formats as cf

    project = Project.open(slug)
    plan, result, _, preset = load_and_validate(project)
    words = load_words(project)
    brief = project.brief()
    burned = caption_mode(plan, brief.get("speech_language"), brief.get("caption_mode"))
    glossary = tuple(dict.fromkeys([*(str(g) for g in brief.get("glossary") or []), *english_terms()]))
    modes = cf.formats_for(brief.get("speech_language"), words)
    wpc = (plan.get("captions") or {}).get("words_per_card") or (preset.get("captions") or {}).get("words_per_card") or 3
    tracks = cf.tracks(result.segments, words, plan, modes, glossary, int(wpc[-1] if isinstance(wpc, list) else wpc))
    lines = [f"# Caption formats: {slug}", "",
             f"This video uses **{cf.NAMES.get(burned, burned)}** (`{burned}`), burned in and written as "
             f"`<render>.{cf.FILE_TAG.get(burned, burned)}.srt`. One format per video; the others below are a preview "
             "for choosing, never shipped.",
             "Choose another with `caption_mode` in brief.yaml (`telugu`, `mix`, `tenglish`; blank = Tenglish for "
             "Telugu speech) or `captions.mode` in edit_plan.json.", ""]
    problems = cf.consistency(tracks)
    lines += [f"- problem: {p}" for p in problems] or ["All formats have the same cards on the same frames.", ""]
    lines += ["", cf.table(tracks)]
    out = project.analysis / "caption_formats.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    return out
