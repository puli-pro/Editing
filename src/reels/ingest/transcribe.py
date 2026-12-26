"""Transcribe every take with one engine load and merge into one project words.json.

Word IDs are numbered across the whole project in take order, so `w_0042` names exactly one
spoken word. Times are in each source's FFmpeg timeline (wav time + audio offset).
"""

from __future__ import annotations

import sys
from pathlib import Path

from reels.asr import registry
from reels.asr.base import Segment, Transcript, Word, segment_id, word_id
from reels.asr.refine import silent_spans, snap_words

from reels.languages import canonical_language
from reels.paths import find_repo_root

DEFAULT_ASR = {
    "en": {"engine": "faster-whisper", "model": "large-v3-turbo", "language": "en"},
    "te": {"engine": "faster-whisper", "model": "large-v3-turbo", "language": "te"},
    "te-en": {"engine": "faster-whisper", "model": "large-v3-turbo", "language": "te"},
    # Tenglish: Telugu-English speech, captioned in Latin letters (same engine as te-en).
    "tenglish": {"engine": "faster-whisper", "model": "large-v3-turbo", "language": "te"},
    "hi-en": {"engine": "faster-whisper", "model": "large-v3-turbo", "language": "hi"},
}

# Telugu default, decided on the creator's own Telugu-English speech (docs/decisions/0001):
# IndicWhisper medium in 10 s chunks gave 129 coherent words on a 64 s clip, where vasista22
# (the FLEURS winner, CER 9.9% on read speech) dropped most sentences (39-86 words) and stock
# turbo looped. It is also lighter: 2.5 GB vs 4.1 GB of GPU memory.
# Overlapping 10 s windows (not VAD chunks): with music under the voice there are no pauses, so
# VAD chunks were cut mid-word; windows recovered 129 -> 141 words and removed broken characters.
TELUGU_FINETUNE = {"model": "models/ct2/indicwhisper-te-medium", "windowed": True, "chunk_length": 10}


def asr_settings(brief: dict) -> dict:
    """Engine settings for the brief. A blank or "auto" speech_language returns "auto"; ingest
    then probes the audio and calls this again with the detected language."""
    lang = canonical_language(brief.get("speech_language")) or "auto"
    if lang == "auto":
        return {"engine": "faster-whisper", "model": "large-v3-turbo", "language": None,
                "speech_language": "auto", "glossary": [str(g) for g in (brief.get("glossary") or [])]}
    settings = dict(DEFAULT_ASR.get(lang, DEFAULT_ASR["en"]))
    if lang.startswith("te") and (find_repo_root() / TELUGU_FINETUNE["model"]).is_dir():
        settings.update(TELUGU_FINETUNE)
    settings.update({k: v for k, v in (brief.get("asr") or {}).items() if v is not None})
    settings["speech_language"] = lang
    settings["glossary"] = [str(g) for g in (brief.get("glossary") or []) if str(g).strip()]
    model = str(settings.get("model", ""))
    if model.startswith("models/"):  # local converted model: absolute path for faster-whisper
        settings["model_path"] = str(find_repo_root() / model)
    return settings


def is_stock_whisper_for_telugu(settings: dict) -> bool:
    return str(settings.get("speech_language") or "").strip().lower().startswith("te") and not str(settings.get("model", "")).startswith("models/")


def transcribe_sources(items: list[tuple[str, Path, float]], settings: dict) -> Transcript:
    """items: (source file name, speech wav, audio offset)."""
    if is_stock_whisper_for_telugu(settings):
        print("warning: Telugu with stock Whisper is unreliable (CER ~33% on FLEURS). Run "
              "scripts/fetch_bakeoff_assets.py and scripts/convert_to_ct2.py to get the Telugu "
              "fine-tune.", file=sys.stderr)

    # Glossary names only. A punctuated style hint was tested and inserted a word that was
    # never spoken, so casing is handled in the caption layer instead.
    glossary = settings.get("glossary") or []
    engine = registry.create(settings["engine"], model=settings.get("model_path") or settings.get("model"),
                             hotwords=", ".join(glossary) if glossary else None,
                             batched=settings.get("batched"), chunk_length=settings.get("chunk_length"),
                             windowed=settings.get("windowed"))
    engine.load()
    words: list[Word] = []
    segments: list[Segment] = []
    total = 0.0
    try:
        for name, wav, offset in items:
            t = engine.transcribe(wav, settings.get("language"))
            # Words after a pause start ~360 ms early in raw Whisper output; snapping to the
            # waveform brings them to ~20 ms (docs/measurements.md). Done in wav time.
            t.words, _ = snap_words(t.words, silent_spans(wav))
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
                      word_timestamps="native+snapped", meta={"sources": [i[0] for i in items]})
