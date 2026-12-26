"""The speech languages reels can transcribe, and the names a creator may write for them.

One list for the brief, `reels ingest --language` and the question ingest asks, so a plain word ("telugu") means the
same everywhere and a language we cannot transcribe is refused instead of being heard as English.
"""
from __future__ import annotations

SPEECH_LANGUAGES = ("te-en", "te", "tenglish", "en", "hi-en")
ALIASES = {"telugu": "te-en", "telugu-english": "te-en", "telugu+english": "te-en", "telglish": "te-en",
           "english": "en", "en-in": "en", "en-us": "en", "en-gb": "en",
           "hindi": "hi-en", "hi": "hi-en", "hinglish": "hi-en", "hindi-english": "hi-en"}


def canonical_language(name: str | None) -> str:
    """The code for a language name or code ("Telugu" -> "te-en"). Blank stays blank; an unknown name comes back as
    written (lower case), so the caller can refuse it by name."""
    n = "-".join(str(name or "").strip().lower().replace("_", "-").split())
    n = n.replace("-+-", "+")
    return ALIASES.get(n, n)


def is_supported(name: str | None) -> bool:
    return canonical_language(name) in SPEECH_LANGUAGES


def choices() -> str:
    return "te-en (Telugu, with or without English), te, tenglish, en (English), hi-en (Hindi / Hinglish)"
