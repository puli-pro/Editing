"""`reels asr-fix <slug>`: English loanwords the speech engine misheard, fixed before the first draft.

Creator, 2026-12-10: "డౌనైలేట్", "సెలెట్", "అమ్మోన్", "కంప్టైట్" were English words (download, select, amount,
complete) misheard into Telugu script; the reel shipped with them because only confirmed overrides were applied.
New rule (the creator's own): a high-confidence near miss is applied automatically into edit_plan.json
`word_overrides` (marked "auto", listed in plan.md so the creator can veto it); an ambiguous one is asked.

How a near miss is scored (loanwords.to_english already handles exact sound matches; this is the next step):
- only words shaped like a loanword: Telugu script ending in a virama or a long vowel (after a case ending is
  removed); native words end in a short vowel or an anusvara (మీకు, చేయండి, విషయం) and are never touched;
- the romanised word and each English candidate become rough sound strings (c/k, tion/shan, vowels folded), then
  compared twice: the whole string, and the consonant frame with voicing pairs merged (t~d, k~g, p~b);
- both must start the same way (a vowel, or the same consonant);
- auto: score >= 0.85 with a clear margin over the runner-up, or >= 0.78 with a wide margin; ask: >= 0.72.
Words the plan already overrides, Latin words and words to_english already recovers are left alone.
"""
from __future__ import annotations

import difflib
import re

from reels.render.loanwords import COMMON, NATIVE, SUFFIXES, is_telugu, to_english, to_tenglish

# Tutorial words often misheard that the shared list lacks; extend through the brief's glossary.
EXTRA = ("next", "previous", "back", "done", "confirm", "verify", "proceed", "submit", "receive", "send", "pay",
         "plus", "minus", "total", "offer", "cashback", "limit", "statement", "screen", "tap", "swipe", "entry",
         "continue", "direct", "directly", "first", "last", "charges", "option", "options")
AUTO, AUTO_WIDE, ASK = 0.85, 0.78, 0.72
MARGIN, MARGIN_WIDE = 0.06, 0.15
LONG_ENDINGS = "ీూేైోౌ"         # English words that end in a vowel end in a long one in Telugu (బ్యాటరీ)
VIRAMA = "్"
# Native conditional / emphatic endings that also end in a long vowel: ఉంటే, ఇతే, ముందే, అప్పుడే.
NATIVE_LONG = ("తే", "టే", "దే", "డే", "నే", "లే", "రే", "ండే")
CONTEXT_BONUS = 0.05             # a word this reel already uses correctly elsewhere is the likelier reading
LOOSE = str.maketrans({"d": "t", "g": "k", "b": "p", "z": "s", "j": "C", "v": "f", "m": "n"})


def sound(s: str) -> str:
    """Rough sound string: English spelling and romanised Telugu meet in the middle."""
    s = s.lower()
    s = re.sub(r"[iue]r(?=[^aeiou])", "a", s)          # first / turn / service: Telugu writes the vowel as "a"
    for a, b in (("tion", "shan"), ("sion", "shan"), ("ture", "char"), ("ph", "f"), ("ck", "k"), ("qu", "kv"),
                 ("x", "ks"), ("th", "t"), ("dh", "d"), ("kh", "k"), ("gh", "g"), ("bh", "b"), ("w", "v"),
                 ("ou", "au"), ("ow", "au"), ("sh", "S"), ("ch", "C")):
        s = s.replace(a, b)
    s = re.sub(r"c(?=[eiy])", "s", s).replace("c", "k")
    s = re.sub(r"e$", "", s) if len(s) > 3 else s
    s = re.sub(r"y$", "i", s)
    s = re.sub(r"(.)\1+", r"\1", s)
    s = re.sub(r"[aou]+", "a", s)
    return re.sub(r"[eiy]+", "i", s)


def score(te_latin: str, en: str) -> float:
    a, b = sound(te_latin), sound(en)
    if not a or not b or (a[0] in "ai") != (b[0] in "ai") or (a[0] not in "ai" and a[0].translate(LOOSE) != b[0].translate(LOOSE)):
        return 0.0
    ca, cb = re.sub(r"[ai]", "", a).translate(LOOSE), re.sub(r"[ai]", "", b).translate(LOOSE)
    if not ca or not cb:
        return 0.0
    return 0.4 * difflib.SequenceMatcher(None, a, b).ratio() + 0.6 * difflib.SequenceMatcher(None, ca, cb).ratio()


def loanword_shaped(word: str) -> tuple[str, str] | None:
    """(stem, case ending) when the word looks like an English word in Telugu script, else None."""
    if not is_telugu(word) or word in NATIVE:
        return None
    stem, ending = word, ""
    for suf in SUFFIXES:
        if word.endswith(suf) and len(word) > len(suf) + 2:
            stem, ending = word[: -len(suf)], suf
            break
    # Loanword shape: ends in a virama (consonant ending) or a long vowel. An inherent "a" (మన, మీద, అక్కడ), a
    # short vowel (మీకు, చేయండి) or an anusvara (విషయం) is a native ending.
    if not (stem.endswith(VIRAMA) or stem[-1] in LONG_ENDINGS) or stem.endswith(NATIVE_LONG):
        return None
    if len(to_tenglish(stem)) < 3:
        return None
    return stem, ending


def near_miss(word: str, glossary: tuple[str, ...] = (), context: frozenset = frozenset()) -> dict | None:
    """{text, was, score, runner_up, level: auto|ask} for a misheard loanword, else None."""
    shaped = loanword_shaped(word)
    if not shaped or to_english(word, glossary):
        return None
    stem, ending = shaped
    latin = to_tenglish(stem)
    vocab = dict.fromkeys([*COMMON, *EXTRA, *glossary])
    ranked = sorted(((score(latin, c) + (CONTEXT_BONUS if c in context else 0.0), c) for c in vocab),
                    reverse=True)[:2]
    if not ranked or ranked[0][0] < ASK:
        return None
    (s1, best), (s2, second) = ranked[0], ranked[1] if len(ranked) > 1 else (0.0, "")
    margin = s1 - s2
    level = "auto" if (s1 >= AUTO and margin >= MARGIN) or (s1 >= AUTO_WIDE and margin >= MARGIN_WIDE) else "ask"
    return {"text": f"{best} {ending}".strip(), "was": word, "score": round(min(s1, 1.0), 2),
            "runner_up": second, "level": level}


def propose(words: list, kept_ids: list[str], overrides: dict, glossary: tuple[str, ...] = ()) -> list[dict]:
    """Near misses among the kept words (each with its word ID), in reel order."""
    by_id = {w.id: w for w in words}
    # English words this reel already says clearly (recovered exactly): the likelier reading of a near miss.
    context = frozenset((to_english(by_id[i].text, glossary) or "").split(" ")[0] for i in kept_ids if i in by_id) - {""}
    out = []
    for wid in kept_ids:
        w = by_id.get(wid)
        if w is None or wid in overrides:
            continue
        hit = near_miss(w.text, glossary, context)
        if hit:
            k = kept_ids.index(wid)
            around = [by_id[i].text for i in kept_ids[max(0, k - 2):k + 3] if i in by_id]
            out.append({"id": wid, **hit, "source": w.source, "source_s": round(w.start, 2),
                        "context": " ".join(around)})
    return out
