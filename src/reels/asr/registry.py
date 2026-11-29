"""Speech-to-text engines available to `reels asr`. Imports are lazy so a missing
optional dependency only matters when that engine is used."""

from __future__ import annotations


def _faster_whisper(**kw):
    from reels.asr.faster_whisper import FasterWhisperEngine

    return FasterWhisperEngine(**kw)


ENGINES = {
    "faster-whisper": _faster_whisper,
}


def create(name: str, **kwargs):
    try:
        factory = ENGINES[name]
    except KeyError:
        raise SystemExit(f"Unknown engine {name!r}. Available: {', '.join(sorted(ENGINES))}") from None
    return factory(**{k: v for k, v in kwargs.items() if v is not None})
