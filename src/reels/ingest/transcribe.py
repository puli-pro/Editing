"""Transcribe every take with one engine load and merge into one project words.json.

Word IDs are numbered across the whole project in take order, so `w_0042` names exactly one
spoken word. Times are in each source's FFmpeg timeline (wav time + audio offset).
"""

from __future__ import annotations

import sys
from pathlib import Path

from reels.asr import registry
from reels.asr.base import Segment, Transcript, Word, segment_id, word_id

# Until the Phase 0 bake-off names a Telugu engine, Telugu uses stock Whisper with a warning.
DEFAULT_ASR = {
    "en": {"engine": "faster-whisper", "model": "large-v3-turbo", "language": "en"},
    "te": {"engine": "faster-whisper", "model": "large-v3-turbo", "language": "te"},
    "te-en": {"engine": "faster-whisper", "model": "large-v3-turbo", "language": "te"},
    "hi-en": {"engine": "faster-whisper", "model": "large-v3-turbo", "language": "hi"},
}


def asr_settings(brief: dict) -> dict:
    lang = str(brief.get("speech_language") or "en")
    settings = dict(DEFAULT_ASR.get(lang, DEFAULT_ASR["en"]))
    settings.update({k: v for k, v in (brief.get("asr") or {}).items() if v})
    settings["speech_language"] = lang
    settings["glossary"] = [str(g) for g in (brief.get("glossary") or []) if str(g).strip()]
    return settings


def transcribe_sources(items: list[tuple[str, Path, float]], settings: dict) -> Transcript:
    """items: (source file name, speech wav, audio offset)."""
    if settings["speech_language"].startswith("te") and settings.get("engine") == "faster-whisper" \
            and "telugu" not in str(settings.get("model", "")).lower():
        print("warning: Telugu is transcribed with stock Whisper until the Phase 0 bake-off picks an "
              "engine; expect caption fixes.", file=sys.stderr)

    # Glossary names only. A punctuated style hint was tested and inserted a word that was
    # never spoken, so casing is handled in the caption layer instead.
    glossary = settings.get("glossary") or []
    engine = registry.create(settings["engine"], model=settings.get("model"),
                             hotwords=", ".join(glossary) if glossary else None)
    engine.load()
    words: list[Word] = []
    segments: list[Segment] = []
    total = 0.0
    try:
        for name, wav, offset in items:
            t = engine.transcribe(wav, settings.get("language"))
            total += t.duration
            seg_map: dict[str, str] = {}
            for seg in t.segments:
                new_id = segment_id(len(segments) + 1)
                seg_map[seg.id] = new_id
                segments.append(Segment(new_id, round(seg.start + offset, 3), round(seg.end + offset, 3),
                                        seg.text, source=name))
            for w in t.words:
                words.append(Word(word_id(len(words) + 1), w.text, round(w.start + offset, 3),
                                  round(w.end + offset, 3), w.conf, seg_map[w.segment], source=name))
    finally:
        engine.unload()
    return Transcript(engine=settings["engine"], model=str(settings.get("model")), language=settings.get("language"),
                      audio="(project)", duration=round(total, 3), words=words, segments=segments,
                      word_timestamps="native", meta={"sources": [i[0] for i in items]})
