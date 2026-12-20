"""Caption impact (Phase 16.5, from the gate review of real-nasa, 2026-12-12).

A caption that only lights the word being spoken adds nothing the viewer did not already hear: it reads as the source
video's own captions. Impact comes from PICKING OUT the few words the idea turns on: a different colour, a bigger and
serif-italic word, in the places the speaker leans on them. This module chooses those words; the renderer styles them.

Code measures, Claude judges: the draft takes the Story Graph's emphasis (itself from prosody stress), numbers and
glossary names; Claude may edit `captions.emphasis` in the plan. Density is capped so a reel never has a coloured
word in every card (then nothing stands out).
"""
from __future__ import annotations

MIN_GAP_WORDS = 4          # at least four kept words between two picked words: one per caption card at most
TARGET_PER_10S = 3.5       # a picked word about every three seconds; more reads as decoration
FUNCTION_WORDS = {"a", "an", "the", "in", "on", "at", "of", "to", "for", "by", "as", "is", "are", "was", "were", "be", "been", "am",
                  "do", "does", "did", "can", "could", "will", "would", "should", "may", "might", "must", "have", "has", "had",
                  "it", "its", "i", "we", "you", "he", "she", "they", "me", "my", "our", "your", "and", "or", "but", "so", "if",
                  "not", "no", "like", "just", "that", "this", "with", "from", "then", "than", "up", "out", "all", "very"}
TELUGU_FUNCTION = {"మీరు", "మీకు", "అది", "ఇది", "అని", "కానీ", "ఇలా", "అలా", "దానికి", "దాన్ని", "చేసి", "చాలా", "ఉంటుంది", "అయితే",
                   "ఎందుకంటే", "కాబట్టి", "మరియు", "ఏమైనప్పటికీ", "ఉన్న", "ఇతర", "తర్వాత", "మనకు", "నేను", "వచ్చేసి", "ఇచ్చేసి", "అయిందో"}
SCORES = {"story": 3.0, "number": 3.0, "glossary": 2.5, "stress": 2.0, "loanword": 1.5, "long": 0.5}


def _signals(w, shown: str, node_emph: set[str], pros: dict, gloss: set[str]) -> list[str]:
    from reels.render.captions_ass import NUMBER_WORDS, WEAK_ENDINGS, is_telugu
    plain = shown.lower().strip(".,!?\"'")
    out = []
    if is_telugu(w.text) and (len(plain) < 4 or plain in TELUGU_FUNCTION):
        return out                                  # Telugu particles and pronouns (ఈ, గా, ఇలా, మీరు) carry no point
    if plain in FUNCTION_WORDS and not any(ch.isdigit() for ch in plain):
        return out                                  # a stressed "in" or "can" is rhythm, not a point to pick out
    if w.id in node_emph:
        out.append("story")
    if any(ch.isdigit() for ch in plain) or plain in NUMBER_WORDS:
        out.append("number")
    if plain in gloss:
        out.append("glossary")
    if (pros.get(w.id) or {}).get("stress"):
        out.append("stress")
    if is_telugu(w.text) is False and is_telugu(getattr(w, "raw", w.text)):
        out.append("loanword")                    # English word inside Telugu speech
    if not is_telugu(w.text) and len(plain) >= 7 and plain not in WEAK_ENDINGS:
        out.append("long")
    return out


def plan(words: list, segments: list, overrides: dict | None, glossary: tuple, story: dict,
         prosody: dict | None = None) -> dict:
    """{captions: {display, highlight, emphasis_style, emphasis_scale, emphasis: [ids]}, picks: [{id, text, why}]}"""
    from reels.plan.inserts import output_times
    from reels.plan.prosody import by_id
    from reels.render.loanwords import to_english

    overrides = overrides or {}
    by_word = {w.id: w for w in words}
    kept = [by_word[wid] for s in segments for wid in s.word_ids if wid in by_word]
    if not kept:
        return {"captions": {}, "picks": []}
    times = output_times(segments, words)
    pros = by_id(prosody)
    gloss = {g.lower() for g in glossary}
    node_emph = {e for n in story.get("nodes") or [] for e in n.get("emphasis") or []}
    from reels.plan.story import in_slip

    slipped = in_slip(story)                 # a corrected slip is never picked out: its value is not the fact

    def shown(w) -> str:
        return (overrides.get(w.id) or to_english(w.text, glossary) or w.text).strip(".,!?\"'")

    cands = []
    for k, w in enumerate(kept):
        if slipped(w.id) or overrides.get(w.id) == "":     # a hidden word (or an uncaptioned segment) shows nothing
            continue
        sig = _signals(w, shown(w), node_emph, pros, gloss)
        if sig:
            score = sum(SCORES[s] for s in sig) + min(float((pros.get(w.id) or {}).get("rel_db", 0)), 6.0) / 6.0
            cands.append((score, k, w, sig))
    total = max(times[kept[-1].id][1], 1.0)
    budget = max(int(total / 10 * TARGET_PER_10S + 0.5), 1)
    chosen: list[tuple[float, int, object, list[str]]] = []
    for c in sorted(cands, key=lambda c: -c[0]):
        if len(chosen) >= budget:
            break
        if all(abs(c[1] - o[1]) >= MIN_GAP_WORDS for o in chosen):
            chosen.append(c)
    chosen.sort(key=lambda c: c[1])
    # The hook's own stressed word always counts: the first seconds decide whether the viewer stays.
    picks = [{"id": w.id, "text": shown(w), "at": round(times[w.id][0], 2), "why": "+".join(sig)} for _, _, w, sig in chosen]
    return {"captions": {"display": "hybrid", "highlight": "keywords", "emphasis_style": "auto", "emphasis_scale": 1.15,
                         "emphasis": [p["id"] for p in picks]},
            "picks": picks}


def check(caps: dict, kept_words: int) -> list[str]:
    """Warnings about a plan's caption impact (Phase 19 turns these into QA failures)."""
    out = []
    if (caps.get("highlight") or "active") == "active" and not caps.get("emphasis"):
        out.append("captions only follow the speech (no `emphasis`, highlight 'active'): nothing is picked out for the viewer")
    emph = caps.get("emphasis") or []
    if kept_words and len(emph) > max(kept_words / 3, 1):
        out.append("captions emphasise more than one word in three: nothing will stand out")
    return out
