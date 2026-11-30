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
from reels.ingest.faces import detect_faces
from reels.ingest.pack import pack
from reels.ingest.transcribe import asr_settings, transcribe_sources
from reels.project import Project, sha256_file

INGEST_VERSION = 3   # 2: word edges snapped at pauses; 3: all faces + jawOpen (speaker framing)
OUTPUTS = ("probe.json", "words.json", "silence.json", "faces.json", "takes_packed.md")


def _manifest(project: Project, sources: list[Path], settings: dict) -> dict:
    return {
        "ingest_version": INGEST_VERSION,
        "asr": {k: settings.get(k) for k in ("engine", "model", "language", "speech_language", "glossary", "batched", "chunk_length", "windowed")},
        "sources": {p.name: {"size": p.stat().st_size, "sha256": sha256_file(p)} for p in sources},
    }


def run_ingest(slug: str, force: bool = False, log=print) -> Path:
    project = Project.open(slug)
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

    log(f"asr    {settings['engine']} {settings['model']} ({settings['language']})")
    transcript = transcribe_sources(wavs, settings)
    transcript.write(project.words_path)
    log(f"asr    {len(transcript.words)} words, {len(transcript.segments)} lines")

    silences = {name: detect_silences(wav, offset) for name, wav, offset in wavs}
    project.write_json(project.analysis / "silence.json", silences)

    faces = {}
    for src in sources:
        p = probes[src.name]
        faces[src.name] = detect_faces(src, p["width"], p["height"], p["video_offset"])
        f = faces[src.name]
        log(f"faces  {src.name}: " + (f"{f['coverage']:.0%} of sampled frames" if f.get("available")
                                       else f.get("reason", "skipped")))
    project.write_json(project.analysis / "faces.json", faces)

    packed = pack(slug, transcript, probes, faces, settings)
    out = project.analysis / "takes_packed.md"
    out.write_text(packed, encoding="utf-8")
    project.write_json(manifest_path, manifest)
    log(f"done   {out} ({len(packed.encode('utf-8')) / 1024:.1f} KB) in {time.perf_counter() - t0:.1f} s")
    return out
