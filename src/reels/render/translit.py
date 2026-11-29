"""Telugu script -> casual Tenglish, the way people type Telugu in Latin letters.

IAST (via indic-transliteration, MIT) is exact but full of diacritics; captions need what a
viewer reads naturally: నమస్కారం -> namaskaaram, క్షమించండి -> kshaminchandi.
It is an approximation. English loanwords come out phonetic (అప్లై -> aplai); fix those with
word_overrides in the plan.
"""

from __future__ import annotations

import re
import unicodedata

from indic_transliteration import sanscript

# Anusvara (ṃ) is pronounced as the nasal of the next consonant's class.
_ANUSVARA = [
    (re.compile(r"ṃ(?=[kg])"), "n"),
    (re.compile(r"ṃ(?=[cj])"), "n"),
    (re.compile(r"ṃ(?=[ṭḍtdn])"), "n"),
    (re.compile(r"ṃ(?=[pbm])"), "m"),
    (re.compile(r"ṃ"), "m"),
]
# Order matters: multi-letter sequences first.
_MAP = [
    ("jñ", "gn"), ("ch", "chh"), ("c", "ch"), ("kṣ", "ksh"), ("ś", "sh"), ("ṣ", "sh"),
    ("ā", "aa"), ("ī", "ee"), ("ū", "oo"), ("ē", "e"), ("ō", "o"), ("è", "e"), ("ò", "o"),
    ("ṭ", "t"), ("ḍ", "d"), ("ṇ", "n"), ("ñ", "n"), ("ṅ", "n"), ("ḷ", "l"), ("r̥", "ru"),
    ("ṛ", "ru"), ("ḥ", "h"), ("ṁ", "m"),
]


def is_telugu(text: str) -> bool:
    return any("ఀ" <= ch <= "౿" for ch in text)


def to_tenglish(text: str) -> str:
    if not is_telugu(text):
        return text
    s = sanscript.transliterate(unicodedata.normalize("NFC", text), sanscript.TELUGU, sanscript.IAST)
    s = unicodedata.normalize("NFC", s)
    for pattern, repl in _ANUSVARA:
        s = pattern.sub(repl, s)
    for a, b in _MAP:
        s = s.replace(a, b)
    # Anything left with a combining mark: strip the mark rather than show a broken glyph.
    s = "".join(ch for ch in unicodedata.normalize("NFD", s) if not unicodedata.combining(ch))
    return s
