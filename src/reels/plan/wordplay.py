"""Words as the picture: where no graphic is on screen, the spoken phrase is DESIGNED instead of subtitled.

An editor does not only type out the speech. On the moments the face carries, the thing being named ("vivo",
"emergency", "battery") goes up large above the head, led by the words just before it, and swaps as the speaker names the
next one. The graphic carries those words, so the subtitle steps aside (`captions.display: hybrid`).

Only English terms the captions themselves would write in English are used (an override, a recognised loanword, or a
word already in Latin letters), never a word the pipeline is unsure how to spell: a wrong word this large is worse than
none. Nothing is placed over another graphic, and the same word is never shown twice.
"""
from __future__ import annotations

import re

MIN_S, MAX_S = 1.3, 2.8      # how long one moment reads
GAP_S = 0.6                  # quiet time between two moments
HANDOFF_S = 0.05             # a moment may hand straight over to a graphic: that is a cut, not a pile-up
SWAP_WITHIN_S = 2.5          # a second term this close swaps in place instead of starting a new moment
LEAD_WORDS, LEAD_CHARS = 2, 16
UNSURE_CONF = 0.6            # below this the transcript is not sure of a word (the caption review's LOW flag)

# English words that name nothing a viewer needs to see: actions, fillers, order words.
STOP = frozenset("""
about add all and are but call can change check click close come complete data done enable enter fill first follow from
full get give going have help here how install just keep know like make more must need next not now off okay one only
open our out please save search see select set share show simple simply some start stop subscribe support switch take
tap team tell test than that the then there these thing this three mobile phone time tip tips today try two type update use useful
user very want was what when where which who why will with work you your
""".split())


# Spoken fillers that would read as noise when set above the head.
FILLER = frozenset({"నే", "సో", "ఇక", "ఆ", "అన్", "అంటే", "అయితే", "so", "um", "uh"})


def _term(token: str) -> str | None:
    """The word to set large, or None. `token` is what the captions would write."""
    head = token.split()[0] if token else ""
    head = re.sub(r"(?:'s)$", "", head.strip(".,!?\"'").lower())
    return head if re.fullmatch(r"[a-z][a-z-]{2,}", head) and head not in STOP else None


def _stem(t: str) -> str:
    return t[:-1] if t.endswith("s") and len(t) > 3 else t


def meant_words(meaning: dict | None) -> set[str] | None:
    """The words an idea's meaning names (analysis/semantics.json), stemmed; None when the idea has no meaning entry."""
    if not meaning:
        return None
    text = " ".join([str(meaning.get("why") or ""), *map(str, meaning.get("entities") or []),
                     *map(str, meaning.get("key_items") or []),
                     *(str(s.get("label", "")) for s in meaning.get("ui_steps") or [])])
    return {_stem(w) for w in re.findall(r"[a-z][a-z-]{2,}", text.lower())}


def moments(toks_by_node: list[tuple[str, list]], times: dict, segment_of: dict,
            busy: list[tuple[float, float]], meant: dict[str, set[str] | None] | None = None,
            unsure: set[str] | None = None, held: set[str] | None = None) -> list[dict]:
    """Word moments as persistent-style entries [{id, template, data, from_word, to_word, reason}].

    `toks_by_node`: [(node id, [(word id, shown token, raw)])] in reel order; `times`: word id -> (start, end) on the
    output; `segment_of`: word id -> segment id; `busy`: output spans another picture already holds.
    `unsure`: word ids whose spelling the transcript is not sure of (low confidence, or stretched over missed speech)
    and no override confirmed: never set large. `held`: idea ids the creator held on the face (visual_overrides.json
    `use: face`): nothing, not even words, competes with the face there.
    """
    unsure, held = unsure or set(), held or set()
    toks_by_node = [(nid, tt) for nid, tt in toks_by_node if nid not in held]
    toks = [(nid, wid, shown) for nid, tt in toks_by_node for wid, shown, _ in tt if wid in times]
    first: dict[str, int] = {}                                   # word id -> its first token
    for k, (_, wid, _) in enumerate(toks):
        first.setdefault(wid, k)
    words = [toks[k] for k in sorted(first.values())]
    # In the order spoken: a list ("vivo ... any brand") starts at its first name, and the hook gets the first say.
    # Meaning first: where an idea has a meaning entry, only the words it names go up large ("credit card details",
    # never "process"); ideas without one keep the keyword reading.
    meant = meant or {}
    ok = lambda nid, t: meant.get(nid) is None or _stem(t) in meant[nid]
    cands = [(i, t) for i, (nid, wid, shown) in enumerate(words)
             if wid not in unsure and (t := _term(shown)) and ok(nid, t)]

    def free(a: float, b: float, taken) -> bool:
        return (all(b + HANDOFF_S <= x or a >= y + HANDOFF_S for x, y in busy)
                and all(b + GAP_S <= x or a >= y + GAP_S for x, y in taken))

    out, spans, used = [], [], set()
    for i, term in cands:
        if _stem(term) in used:
            continue
        nid, wid, _ = words[i]
        seg = segment_of.get(wid)
        lead: list[int] = []                                     # the words that run into the term, same shot
        for j in range(i - 1, max(i - 1 - LEAD_WORDS, -1), -1):
            w = words[j][1]
            size = len(" ".join(words[k][2] for k in [j, *lead]))
            if segment_of.get(w) != seg or size > LEAD_CHARS or times[wid][0] - times[w][0] > 1.4:
                break
            if words[j][2] in FILLER:
                break
            lead.insert(0, j)
        start = times[words[lead[0]][1] if lead else wid][0]
        swaps = [(wid, term)]
        for j in range(i + 1, len(words)):
            w, t = words[j][1], _term(words[j][2])
            if segment_of.get(w) != seg or times[w][0] - times[wid][0] > SWAP_WITHIN_S or times[w][1] - start > MAX_S:
                break
            if t and w not in unsure and _stem(t) not in used and _stem(t) != _stem(term) and ok(words[j][0], t):
                swaps.append((w, t))
                break
        last = i
        want = max(times[swaps[-1][0]][1] + 0.5, start + MIN_S)
        while last + 1 < len(words) and segment_of.get(words[last + 1][1]) == seg and times[words[last][1]][1] < want:
            if times[words[last + 1][1]][1] - start > MAX_S:
                break
            last += 1
        nxt = min((x for x, _ in busy if x > start), default=None)
        while last > i and nxt is not None and times[words[last][1]][1] + HANDOFF_S > nxt:
            last -= 1                                            # end before the next picture enters
        end = times[words[last][1]][1]
        swaps = [(w, t) for w, t in swaps if times[w][0] < end]
        if end - start < MIN_S * 0.7 or not free(start, end, spans):
            continue
        lead_text = " ".join(words[k][2] for k in lead)
        from_word = words[lead[0]][1] if lead else wid
        out.append({"id": f"{nid}-{from_word.replace('_', '')}-word", "template": "word-swap",
                    "data": {"lead": lead_text, "words": [{"text": t, "at": w} for w, t in swaps]},
                    "from_word": from_word, "to_word": words[last][1], "at_s": round(start, 2),
                    "reason": f"the words are the picture: '{' / '.join(t for _, t in swaps)}' set large as it is said"})
        spans.append((start, end))
        used.update(_stem(t) for _, t in swaps)
    return sorted(out, key=lambda m: m["at_s"])
