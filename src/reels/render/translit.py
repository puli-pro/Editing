"""Telugu script -> Tenglish, the way people type Telugu in Latin letters.

Written letter by letter from the Telugu block (no IAST step, so no diacritics to strip), in the spelling Telugu
viewers already read in comments and captions:

    నేను వస్తున్నాను   -> nenu vasthunnanu        dental త is "th", retroflex ట is "t"
    వెళ్తున్నా          -> velthunna               ళ is "l"; a long final vowel is written short
    మీకు తెలుసా        -> meeku thelusa           ఈ is "ee", ఊ is "oo"
    కొత్త / వచ్చింది    -> kottha / vacchindi      a doubled aspirate keeps one "h"
    నా / రా            -> naa / raa               one-syllable words keep the long "aa", so నా is not న

Deterministic: the same word always comes out the same way, in every caption track and every video. English
loanwords spoken in Telugu (మీటింగ్) come out phonetic here ("meeting" is restored by render/loanwords.py first);
anything still wrong is fixed with word_overrides in the plan.
"""

from __future__ import annotations

import re
import unicodedata

VIRAMA = "\u0c4d"
ANUSVARA, VISARGA, CHANDRABINDU = "\u0c02", "\u0c03", "\u0c01"
ZW = ("\u200c", "\u200d")              # zero-width (non-)joiners shape the script; they have no sound

VOWELS = {"అ": "a", "ఆ": "aa", "ఇ": "i", "ఈ": "ee", "ఉ": "u", "ఊ": "oo", "ఋ": "ru", "ౠ": "roo", "ఌ": "lu",
          "ఎ": "e", "ఏ": "e", "ఐ": "ai", "ఒ": "o", "ఓ": "o", "ఔ": "au"}
SIGNS = {"ా": "aa", "ి": "i", "ీ": "ee", "ు": "u", "ూ": "oo", "ృ": "ru", "ౄ": "roo", "ె": "e", "ే": "e",
         "ై": "ai", "ొ": "o", "ో": "o", "ౌ": "au", "ౖ": "ai"}
CONSONANTS = {
    "క": "k", "ఖ": "kh", "గ": "g", "ఘ": "gh", "ఙ": "n",
    "చ": "ch", "ఛ": "chh", "జ": "j", "ఝ": "jh", "ఞ": "n",
    "ట": "t", "ఠ": "t", "డ": "d", "ఢ": "d", "ణ": "n",
    "త": "th", "థ": "th", "ద": "d", "ధ": "dh", "న": "n",
    "ప": "p", "ఫ": "ph", "బ": "b", "భ": "bh", "మ": "m",
    "య": "y", "ర": "r", "ఱ": "r", "ల": "l", "ళ": "l", "వ": "v",
    "శ": "sh", "ష": "sh", "స": "s", "హ": "h", "ౘ": "ts", "ౙ": "dz",
}
DIGITS = {chr(0x0C66 + i): str(i) for i in range(10)}
LABIALS = set("పఫబభమ")
# High-frequency everyday spoken forms whose typed Tenglish differs from letter-by-letter output
# (e.g. ఏమి చేస్తున్నావు? -> em chesthunnav?, భోజనం చేశావా? -> bhojanam chesava?).
SPOKEN_FORMS = {"ఏమి": "em", "చేశావా": "chesava"}


def is_telugu(text: str) -> bool:
    return any("ఀ" <= ch <= "౿" for ch in text)


def _long_a(v: str, syllables: int) -> str:
    """A long "aa" is written short in a word of two or more syllables (వస్తున్నాను -> vasthunnanu, వెళ్తున్నా ->
    velthunna, the way Telugu is typed); a one-syllable word keeps it (నా -> naa) so it does not read as another word.
    ee and oo stay long: meeru, neeku, pooja."""
    return "a" if v == "aa" and syllables > 1 else v


def _word(w: str) -> str:
    """One Telugu word (no spaces) in Latin letters."""
    clean = w.replace("\u200c", "").replace("\u200d", "")
    if clean in SPOKEN_FORMS:
        return SPOKEN_FORMS[clean]
    out: list[str] = []
    n = len(w)
    vowels_said = sum(1 for k, ch in enumerate(w) if ch in VOWELS or ch in SIGNS
                      or (ch in CONSONANTS and (k + 1 >= n or (w[k + 1] not in SIGNS and w[k + 1] != VIRAMA))))
    i = 0
    while i < n:
        ch = w[i]
        nxt = w[i + 1] if i + 1 < n else ""
        if ch in ZW:
            i += 1
            continue
        if ch in CONSONANTS:
            lat = CONSONANTS[ch]
            # A doubled consonant: కొత్త -> kottha, వచ్చింది -> vacchindi, అమ్మ -> amma.
            if nxt == VIRAMA and i + 2 < n and w[i + 2] == ch:
                out.append(lat[0] if len(lat) > 1 else lat)
                i += 2
                continue
            out.append(lat)
            if nxt == VIRAMA:
                i += 2
                continue
            if nxt in SIGNS:
                out.append(_long_a(SIGNS[nxt], vowels_said))
                i += 2
                continue
            out.append("a")                       # the inherent vowel
            i += 1
            continue
        if ch in VOWELS:
            out.append(_long_a(VOWELS[ch], vowels_said))
            i += 1
            continue
        if ch == ANUSVARA:
            # The nasal of the next consonant's class: పంపు -> pampu, అంతే -> anthe; at the end, "m" (కళ్యాణం).
            nxt_c = nxt if nxt in CONSONANTS else ""
            out.append("m" if (not nxt_c or nxt_c in LABIALS) else "n")
            i += 1
            continue
        if ch == CHANDRABINDU:
            out.append("n")
            i += 1
            continue
        if ch == VISARGA:
            out.append("h")
            i += 1
            continue
        if ch in DIGITS:
            out.append(DIGITS[ch])
            i += 1
            continue
        if ch in SIGNS:                            # a stray sign (bad input): its vowel
            out.append(SIGNS[ch])
            i += 1
            continue
        if ch == VIRAMA or unicodedata.combining(ch):
            i += 1
            continue
        out.append(ch)                             # Latin letters, digits, punctuation pass through
        i += 1
    res = "".join(out)
    # In spoken Telugu verbs of 3+ syllables ending in -ావు (వెళ్తున్నావు, చేస్తున్నావు), the final 'u' is dropped:
    # velthunnav, chesthunnav. Short 2-syllable words (నువ్వు) stay nuvvu.
    if vowels_said >= 3 and clean.endswith("ావు") and res.endswith("avu"):
        res = res[:-1]
    return res


_RUN = re.compile(r"[\u0c00-\u0c7f\u200c\u200d]+")


def to_tenglish(text: str) -> str:
    """Telugu runs in `text` written in Latin letters; anything already Latin (an English loanword the caption
    restored, punctuation) is left as it is."""
    if not is_telugu(text):
        return text
    text = unicodedata.normalize("NFC", text)
    return _RUN.sub(lambda m: _word(m.group(0)), text)
