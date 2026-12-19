"""The sources ladder (Phase 16.6): where a picture comes from when no drawn primitive serves a need.

Order: (1) the library (assets/ and the project's own assets/, plan/assets.py) -> (2) a drawn primitive from the capability
registry -> (3) the web: stock footage or images under an open licence, listed as a REQUEST for the creator's approval (every
download needs an OK, a licence check and a LICENSES.csv row; nothing is fetched here) -> (4) generate: a spec for a NEW
HyperFrames template (size, zone, tokens, the data the words give), which Claude authors in the shared shell and must pass
`tests/test_devices` stills before it joins the registry. Manual input (visual_overrides.json) beats every rung.
"""
from __future__ import annotations

import re

OPEN_LICENCES = ("CC0", "Pexels licence", "Pixabay licence", "CC-BY (credit line required)")
STOP = {"the", "that", "this", "with", "have", "your", "they", "them", "then", "what", "when", "there", "just", "like", "very", "about",
        "because", "which", "would", "could"}


# Words that name no picture: fillers, verbs of saying and thinking, quantities. A search for them finds generic mood.
VAGUE = {"actually", "really", "basically", "people", "thing", "things", "something", "anything", "everything", "need",
         "needs", "want", "wants", "know", "think", "make", "makes", "most", "many", "much", "more", "some", "every",
         "going", "doing", "done", "said", "says", "tell", "only", "also", "even", "still", "simple", "simply", "first",
         "next", "then", "here", "today", "now", "will", "should", "these", "those", "their", "into", "onto", "over",
         "from", "than", "where", "while", "after", "before", "again", "right", "good", "great", "best", "better",
         "follow", "comment", "share", "like", "subscribe", "video", "reel", "never", "always", "ever", "whole",
         "single", "full", "each", "everyone", "nobody", "someone", "kind", "sort", "lots", "very", "quite", "away",
         "back", "around", "through", "about", "without", "within", "this", "way", "ways", "thing", "stuff",
         "three", "four", "five", "seven", "eight", "nine", "hundred", "thousand", "lakh", "lakhs", "crore", "million",
         "percent", "first", "second", "third"}


def _content(text: str) -> list[str]:
    """Content words in spoken order (English only: stock sites search English)."""
    out = []
    for w in re.findall(r"[a-z][a-z'-]{2,}", str(text).lower()):
        w = w.strip("'")
        if len(w) > 3 and "'" not in w and w not in STOP and w not in VAGUE and w not in out:
            out.append(w)
    return out


def concept(node: dict, words: list[str]) -> dict:
    """What to look for, from the idea's MEANING first, never from a single transcript word.

    Order of trust: the reviewed meaning (`semantics.json`: stock query, entities, key items), Claude's `broll_query`
    on the story idea, the drafted meaning, then the idea's claim (Claude's words for what is said), then the spoken
    words. Returns {phrase, queries, words, source, sure}: `phrase` is searched as said, `words` are what a candidate's
    tags or title must name, `sure` is False when the concept comes from a draft or the raw words (the pick is then
    marked uncertain for review)."""
    m = node.get("meaning") or {}
    reviewed = m.get("_status") == "reviewed"
    named = [str(x) for x in (m.get("entities") or []) + (m.get("key_items") or []) if str(x).isascii()]
    tiers = [("meaning", str(m.get("stock_query") or ""), reviewed),
             ("broll_query", str(node.get("broll_query") or ""), True),
             ("claim", str(node.get("claim") or "") if str(node.get("claim") or "").isascii() else "", False),
             ("words", " ".join(w for w in words if w.isascii()), False)]
    for source, text, sure in tiers:
        cw = _content(text)
        if not cw:
            continue
        if source in ("meaning", "broll_query"):
            phrase = " ".join(re.findall(r"[a-z0-9'-]+", text.lower()))
        else:
            phrase = " ".join(cw[:3])                 # the first named things, in the order said
        extra = _content(" ".join(named))
        qs = list(dict.fromkeys([phrase] + ([" ".join(cw[:2])] if len(cw) > 2 else [])))
        return {"phrase": phrase, "queries": [q for q in qs if q], "words": list(dict.fromkeys(cw + extra)),
                "source": source, "sure": bool(sure)}
    return {"phrase": "", "queries": [], "words": [], "source": None, "sure": False}


def queries(words: list[str], n: int = 3) -> list[str]:
    """Search phrases from the idea's own content words (longest first, English only: stock sites search English)."""
    cw = [w for w in dict.fromkeys(words) if re.fullmatch(r"[a-z][a-z-]{3,}", w) and w not in STOP]
    cw.sort(key=lambda w: -len(w))
    return cw[:n]


def ladder(gap: dict, words: list[str], library_hits: list) -> dict:
    return {"library": [h.id if hasattr(h, "id") else str(h) for h in library_hits],
            "web": {"status": "needs_approval", "queries": queries(words), "licences": list(OPEN_LICENCES),
                    "rule": "ask before downloading; verify the licence; add a row to assets/LICENSES.csv"} if queries(words) else None,
            "generate": {"status": "proposal", "need": gap["need"], "spec": gap.get("spec"),
                         "rule": "author hyperframes/templates/<name> in the shared shell, add it to library/capabilities.yaml, pass the stills check"}}
