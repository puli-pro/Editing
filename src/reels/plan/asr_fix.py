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
# Native question and address words open on a long ఏ with an anusvara (ఏంటి, ఏంట్రా, ఏండ్రా: "what, man"). English
# loans open on a short ఎ (ఎంట్రీ, ఎంటర్), so a long-ఏం opening is never a loanword (first movie clip, 2026-12-20:
# ఏండ్రై was turned into "entry").
NATIVE_OPENINGS = ("ఏం",)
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
    if not is_telugu(word) or word in NATIVE or word.startswith(NATIVE_OPENINGS):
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


JOIN_GAP_S = 0.15       # the two halves of one hyphenated word touch: no pause between them


def split_compound(prev, w) -> list[dict] | None:
    """The recogniser split one hyphenated word ("plus" + "-size"): show it once ("plus-size"), hide the second
    half. Sure when the second piece starts with a hyphen, follows straight on in the same line and take, and the first
    ends in a letter. Two fixes (both `auto`), or None."""
    t = (w.text or "").strip()
    p = (prev.text or "").strip()
    if not (len(t) > 1 and t[0] == "-" and t[1].isalpha() and p and p[-1].isalpha()):
        return None
    if prev.source != w.source or getattr(prev, "segment", None) != getattr(w, "segment", None) \
            or w.start - prev.end > JOIN_GAP_S:
        return None
    joined = p + t
    common = {"score": 1.0, "runner_up": "two words", "level": "auto", "kind": "join"}
    return [{"id": prev.id, "text": joined, "was": prev.text, **common},
            {"id": w.id, "text": "", "was": w.text, **common}]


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
        k0 = kept_ids.index(wid)
        prev = by_id.get(kept_ids[k0 - 1]) if k0 else None
        join = split_compound(prev, w) if prev is not None and prev.id not in overrides else None
        if join:
            out = [f for f in out if f["id"] != prev.id]
            out += [{**f, "source": by_id[f["id"]].source, "source_s": round(by_id[f["id"]].start, 2),
                     "context": f"{prev.text} {w.text}"} for f in join]
            continue
        hit = near_miss(w.text, glossary, context)
        if hit:
            k = kept_ids.index(wid)
            around = [by_id[i].text for i in kept_ids[max(0, k - 2):k + 3] if i in by_id]
            out.append({"id": wid, **hit, "source": w.source, "source_s": round(w.start, 2),
                        "context": " ".join(around)})
    return out


def _strings(value) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for k, v in value.items() if k not in ("at", "effect") for s in _strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in _strings(v)]
    return []


def _shows(text: str, word: str) -> bool:
    """`word` appears in `text`: as a whole word for Latin spellings (so "app" is not found in "apply"), as a run of
    characters for Telugu script (case endings attach to the word)."""
    word = word.strip(".,!?\"' ")
    if len(word) < 2:
        return False
    if word.isascii():
        return re.search(rf"(?<![A-Za-z0-9]){re.escape(word)}(?![A-Za-z0-9])", text, re.IGNORECASE) is not None
    return word in text


def on_screen(inserts: list[dict], fixes: list[dict]) -> list[dict]:
    """Graphics that would show a misheard word nobody has answered yet: [{insert, word, was, text, level}].
    A graphic carries its words as text (titles, rows, labels), so the heard spelling is looked for in that text."""
    hits = []
    for ins in inserts:
        if not ins.get("template"):
            continue
        shown = _strings({"text": ins.get("text"), "data": ins.get("data")})
        for f in fixes:
            if any(_shows(s, f["was"]) for s in shown):
                hits.append({"insert": ins.get("id"), "word": f["id"], "was": f["was"], "text": f["text"],
                             "level": f["level"]})
    return hits


def unconfirmed_on_screen(project, plan: dict, segments: list, words: list) -> list[dict]:
    """on_screen() for a project, each hit with a message: what the graphic shows, and how to settle it."""
    from reels.plan.schema import caption_mode
    from reels.render.run import _glossary

    kept = [wid for s in segments for wid in s.word_ids]
    fixes = propose(words, kept, plan.get("word_overrides") or {}, _glossary(project))
    brief = project.brief()
    if caption_mode(plan, brief.get("speech_language"), brief.get("caption_mode")) == "te-script":
        for f in fixes:
            f["level"] = "ask"
    # A word fixed after its graphic was planned: the caption is right, the graphic still shows the old spelling.
    from reels.plan.schema import overrides_map

    by_id = {w.id: w for w in words}
    kept_set = set(kept)
    fixed = [{"id": wid, "was": by_id[wid].text, "text": text, "level": "fixed"}
             for wid, text in overrides_map(plan).items()
             if wid in by_id and wid in kept_set and text and by_id[wid].text.strip().lower() != text.strip().lower()
             and len(by_id[wid].text.strip()) >= 3]
    out = []
    for h in on_screen(plan.get("inserts") or [], fixed):
        out.append({**h, "message": f"insert {h['insert']} still shows \"{h['was']}\" ({h['word']}), which the "
                                    f"captions now spell \"{h['text']}\": change the graphic's text"})
    for h in on_screen(plan.get("inserts") or [], fixes):
        how = (f"run `uv run reels asr-fix {project.slug} --apply`" if h["level"] == "auto"
               else f"answer it in word_overrides (likely \"{h['text']}\"), or change the graphic's text")
        out.append({**h, "message": f"insert {h['insert']} shows \"{h['was']}\" ({h['word']}), a word the speech "
                                    f"engine probably misheard and nobody has confirmed: {how}"})
    return out
