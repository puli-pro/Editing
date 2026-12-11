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
