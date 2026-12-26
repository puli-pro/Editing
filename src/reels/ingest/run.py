"""`reels ingest <slug>`: raw takes -> analysis/, with no tokens spent.

Writes analysis/probe.json, audio/*.wav, words.json, silence.json, faces.json,
takes_packed.md and manifest.json. A second run with unchanged takes and settings is a
cache hit and does nothing (use --force to redo).
"""

from __future__ import annotations

import time
from pathlib import Path

from reels.ff import probe_media
from reels.ingest.audio import detect_silences, extract_speech_wav
from reels.ingest.diagnose import audio_profile, detect_hallucination, probe_language, untranscribed_speech
from reels.ingest.faces import detect_faces
from reels.ingest.pack import pack
from reels.ingest.transcribe import asr_settings, transcribe_sources
from reels.plan.approval import is_interactive_console
from reels.project import Project, sha256_file

INGEST_VERSION = 4   # 3: all faces + jawOpen; 4: audio diagnostics + language probe (shots.json is added
                     # when missing by `reels plan build`, so older projects need no re-ingest)
OUTPUTS = ("probe.json", "words.json", "silence.json", "faces.json", "diagnostics.json", "takes_packed.md")


def _manifest(project: Project, sources: list[Path], settings: dict) -> dict:
    return {
        "ingest_version": INGEST_VERSION,
        "asr": {k: settings.get(k) for k in ("engine", "model", "language", "speech_language", "glossary", "batched", "chunk_length", "windowed")},
        "sources": {p.name: {"size": p.stat().st_size, "sha256": sha256_file(p)} for p in sources},
    }


def refresh_faces(slug: str, log=print) -> Path:
    """Re-run only face detection (no speech-to-text): adds eye points to a project ingested before they existed."""
    project = Project.open(slug)
    probe_p = project.analysis / "probe.json"
    if not probe_p.exists():
        raise FileNotFoundError(f"No analysis/probe.json: run `reels ingest {slug}` first")
    probes = project.read_json(probe_p)
    faces = {}
    for src in project.sources():
        if src.name not in probes:                       # a take added after ingest: `reels ingest` first, not a crash here
            log(f"faces  {src.name}: not in analysis/probe.json (added after ingest), skipped")
            continue
        p = probes[src.name]
        faces[src.name] = detect_faces(src, p["width"], p["height"], p["video_offset"])
        f = faces[src.name]
        log(f"faces  {src.name}: " + (f"{f['coverage']:.0%} of sampled frames" if f.get("available")
                                       else f.get("reason", "skipped")))
    out = project.analysis / "faces.json"
    project.write_json(out, faces)
    return out


def confirmation_hint(slug: str, chosen: str, reasons: list[str]) -> str:
    why = "; ".join(reasons) if reasons else "language detection was not confident"
    return (
        f"ACTION REQUIRED ({slug}): {why}.\n"
        f"  Current guess: {chosen!r}. Please confirm the speech language and caption format:\n"
        f"    reels ingest {slug} --language te-en --caption-mode tenglish --force    # Telugu (Romanized, default)\n"
        f"    reels ingest {slug} --language te-en --caption-mode te-mixed --force    # Telugu + English mix\n"
        f"    reels ingest {slug} --language te-en --caption-mode te-script --force   # Telugu script\n"
        f"    reels ingest {slug} --language en --force                               # English\n"
        f"    reels ingest {slug} --language hi-en --force                            # Hindi / Hinglish"
    )


def _prompt_language_and_format(slug: str, chosen: str, reasons: list[str],
                                caption_mode: str | None) -> tuple[str, str | None]:
    """Ask the user interactively when language detection is uncertain."""
    why = "; ".join(reasons) if reasons else "low confidence"
    print(f"\nLanguage detection for '{slug}' needs confirmation ({why}).")
    print("Choose speech language:")
    print(f"  1) Telugu / Telugu-English (te-en){'  [recommended]' if chosen == 'te-en' else ''}")
    print(f"  2) English (en){'  [recommended]' if chosen == 'en' else ''}")
    print(f"  3) Hindi / Hinglish (hi-en){'  [recommended]' if chosen == 'hi-en' else ''}")
    print(f"  Enter) Keep detected guess ({chosen})")
    pick = input("Language [1/2/3/Enter]: ").strip().lower()
    lang = {"1": "te-en", "te": "te-en", "te-en": "te-en",
            "2": "en", "en": "en",
            "3": "hi-en", "hi": "hi-en", "hi-en": "hi-en"}.get(pick, chosen)
    cap = caption_mode
    if lang.startswith("te") and not cap:
        print("Choose Telugu caption format:")
        print("  1) Tenglish (Romanized Telugu, default)")
        print("  2) Telugu + English (te-mixed)")
        print("  3) Telugu script (te-script)")
        cp = input("Caption format [1/2/3/Enter]: ").strip().lower()
        cap = {"1": "tenglish", "tenglish": "tenglish",
               "2": "te-mixed", "mix": "te-mixed", "te-mixed": "te-mixed",
               "3": "te-script", "telugu": "te-script", "te-script": "te-script"}.get(cp, "tenglish")
    return lang, cap


def run_ingest(slug: str, force: bool = False, language: str | None = None,
               caption_mode: str | None = None, interactive: bool = True, log=print) -> Path:
    project = Project.open(slug)
    if language or caption_mode:
        from reels.render.caption_formats import canonical

        updates = {}
        if language:
            updates["speech_language"] = str(language).strip()
        if caption_mode:
            updates["caption_mode"] = canonical(caption_mode)
        project.set_brief_fields(**updates)
        force = True
    sources = project.sources()
    settings = asr_settings(project.brief())
    manifest = _manifest(project, sources, settings)
    manifest_path = project.analysis / "manifest.json"

    if not force and manifest_path.exists() and all((project.analysis / f).exists() for f in OUTPUTS):
        if project.read_json(manifest_path) == manifest:
            log(f"cache hit: {len(sources)} take(s) unchanged, analysis is current. Use --force to redo.")
            return project.analysis / "takes_packed.md"

    t0 = time.perf_counter()
    probes = {}
    for src in sources:
        probes[src.name] = probe_media(src)
        p = probes[src.name]
        log(f"probe  {src.name}: {p['width']}x{p['height']} {p['fps']:g} fps{' VFR' if p['vfr'] else ''}, "
            f"{p['duration']:.1f} s")
    project.write_json(project.analysis / "probe.json", probes)

    wavs = []
    for src in sources:
        wav = extract_speech_wav(src, project.analysis / "audio" / f"{src.stem}.wav")
        wavs.append((src.name, wav, probes[src.name]["audio_offset"]))
    log(f"audio  {len(wavs)} speech track(s) extracted")

    diagnostics: dict = {"sources": {}}
    auto_lang = settings["speech_language"] == "auto"
    if auto_lang:
        probe = probe_language(wavs[0][1])
        diagnostics["language_probe"] = probe
        chosen = probe["chosen"]
        log(f"lang   detected {chosen} (top guess {probe['top']} {probe['top_prob']:.0%}, "
            f"Telugu {probe['te_prob']:.0%}); set speech_language in brief.yaml to override")
        if probe.get("needs_confirmation"):
            reasons = probe.get("reasons") or []
            if interactive and is_interactive_console():
                chosen, picked_cap = _prompt_language_and_format(slug, chosen, reasons,
                                                                 project.brief().get("caption_mode"))
                project.set_brief_fields(speech_language=chosen, caption_mode=picked_cap)
                probe["chosen"] = chosen
                probe["needs_confirmation"] = False
                probe["confirmed"] = True
                auto_lang = False
                log(f"lang   confirmed {chosen}" + (f", caption_mode={picked_cap}" if picked_cap else "")
                    + " (saved to brief.yaml)")
            else:
                log(confirmation_hint(slug, chosen, reasons))
        elif probe.get("ambiguous"):
            log(f"warning: ambiguous language probe (top={probe['top']} {probe['top_prob']:.0%}, "
                f"falling back to {chosen}); set speech_language explicitly in brief.yaml")
        settings = asr_settings({**project.brief(), "speech_language": chosen})

    log(f"asr    {settings['engine']} {settings['model']} ({settings['language']})")
    transcript = transcribe_sources(wavs, settings)
    transcript.write(project.words_path)
    log(f"asr    {len(transcript.words)} words, {len(transcript.segments)} lines")

    hall = detect_hallucination(transcript.segments, transcript.words)
    diagnostics["hallucination"] = hall
    if hall.get("suspected"):
        log(f"warning: possible ASR hallucination detected ({hall['reason']})")
        if auto_lang:
            lp = diagnostics.setdefault("language_probe", {"chosen": settings["speech_language"], "reasons": []})
            lp["needs_confirmation"] = True
            lp.setdefault("reasons", []).append(f"suspected ASR hallucination: {hall['reason']}")
            log(confirmation_hint(slug, lp.get("chosen", "te-en"), lp["reasons"]))

    silences = {name: detect_silences(wav, offset) for name, wav, offset in wavs}
    project.write_json(project.analysis / "silence.json", silences)

    for name, wav, offset in wavs:
        prof = audio_profile(wav, probes[name]["duration"])
        prof["untranscribed"] = untranscribed_speech(prof, [w for w in transcript.words if w.source == name], offset)
        diagnostics["sources"][name] = prof
        notes = []
        if prof["music_bed"]:
            notes.append(f"music bed under the voice (floor {prof['noise_floor_db']} dB, "
                         f"{prof['silence_share']:.0%} silence)")
        if prof["untranscribed"]:
            notes.append(f"{len(prof['untranscribed'])} stretch(es) of speech with no transcript")
        log(f"audio  {name}: " + ("; ".join(notes) if notes else "clean speech with pauses"))
    project.write_json(project.analysis / "diagnostics.json", diagnostics)

    faces = {}
    for src in sources:
        if src.name not in probes:                       # a take added after ingest: `reels ingest` first, not a crash here
            log(f"faces  {src.name}: not in analysis/probe.json (added after ingest), skipped")
            continue
        p = probes[src.name]
        faces[src.name] = detect_faces(src, p["width"], p["height"], p["video_offset"])
        f = faces[src.name]
        log(f"faces  {src.name}: " + (f"{f['coverage']:.0%} of sampled frames" if f.get("available")
                                       else f.get("reason", "skipped")))
    project.write_json(project.analysis / "faces.json", faces)

    # Cuts already in the footage (an edited drama, a documentary): pacing, the Story Graph and QA read them.
    from reels.ingest import shots as shots_mod

    for name, cuts in shots_mod.measure(project, log)["sources"].items():
        diagnostics["sources"].setdefault(name, {})["shot_cuts"] = cuts
    project.write_json(project.analysis / "diagnostics.json", diagnostics)

    # Misheard English words are reported now, before anything is planned on them (`reels asr-fix` applies them).
    from reels.learn.glossary import english_terms
    from reels.plan.asr_fix import propose

    terms = tuple(dict.fromkeys([*(str(g) for g in project.brief().get("glossary") or []), *english_terms()]))
    fixes = propose(transcript.words, [w.id for w in transcript.words], {}, terms)
    project.write_json(project.analysis / "asr_near_misses.json", fixes)
    if fixes:
        sure = sum(f["level"] == "auto" for f in fixes)
        log(f"asr    {sure} sure and {len(fixes) - sure} doubtful near miss(es): run `uv run reels asr-fix {slug} --apply` "
            "as soon as edit_plan.json has its segments, before any graphic is planned")

    packed = pack(slug, transcript, probes, faces, settings, diagnostics)
    out = project.analysis / "takes_packed.md"
    out.write_text(packed, encoding="utf-8")
    project.write_json(manifest_path, manifest)
    log(f"done   {out} ({len(packed.encode('utf-8')) / 1024:.1f} KB) in {time.perf_counter() - t0:.1f} s")
    return out
