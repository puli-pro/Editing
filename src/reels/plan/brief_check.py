"""The brief as a check, not only a note: lines marked `must_keep` must survive the cut.

Pipeline audit 2026-12-13, finding 6: "A line you mark 'must keep' can be cut with no warning." Here each must_keep
entry is found in the transcript (by its words, in order, allowing a misheard word or two), and validation fails when
most of it is outside every kept segment. An entry the transcript does not contain is a warning: it may be misheard,
or describe a moment rather than quote it.
"""
from __future__ import annotations

import re

FOUND_SHARE = 0.6        # this share of the entry's words, in order, inside one window of the transcript = found
KEPT_SHARE = 0.8         # this share of the found window must be in the cut


def _norm(text: str) -> str:
    return re.sub(r"[^\w]+", "", str(text).lower())


def _tokens(text: str) -> list[str]:
    return [t for t in (_norm(x) for x in str(text).split()) if t]


def locate(entry: str, words: list) -> tuple[int, int] | None:
    """(first, last) index into `words` of the best in-order match of the entry's words, or None."""
    from reels.render.loanwords import to_english

    want = _tokens(entry)
    if not want:
        return None
    seen = [{_norm(w.text), _norm(to_english(w.text) or "")} - {""} for w in words]
    best = None
    span = max(len(want) * 2, len(want) + 3)
    for i, forms in enumerate(seen):
        if want[0] not in forms and (len(want) < 2 or want[1] not in forms):
            continue
        k, last, hits = 0, i, 0
        for j in range(i, min(len(words), i + span)):
            if k + 1 < len(want) and want[k] not in seen[j] and want[k + 1] in seen[j]:
                k += 1                                       # a word of the entry was misheard or dropped: skip it
            if want[k] in seen[j]:
                hits, last, k = hits + 1, j, k + 1
            if k >= len(want):
                break
        if hits / len(want) >= FOUND_SHARE and (best is None or hits > best[2]):
            best = (i, last, hits)
    return (best[0], best[1]) if best else None


def must_keep_check(brief: dict, words: list, segments: list) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    entries = [str(x) for x in (brief or {}).get("must_keep") or [] if str(x).strip()]
    if not entries or not words:
        return errors, warnings
    kept = {wid for s in segments or [] for wid in getattr(s, "word_ids", [])}
    for entry in entries:
        where = locate(entry, words)
        if where is None:
            warnings.append(f"brief must_keep {entry!r}: not found in the transcript (misheard, or not a quote); "
                            "check by ear that it is in the cut")
            continue
        ids = [w.id for w in words[where[0]:where[1] + 1]]
        share = sum(1 for i in ids if i in kept) / len(ids)
        if share < KEPT_SHARE:
            errors.append(f"brief must_keep {entry!r} ({ids[0]}-{ids[-1]}): only {share:.0%} of it is in the cut; "
                          "keep those words or remove the line from must_keep")
    return errors, warnings
