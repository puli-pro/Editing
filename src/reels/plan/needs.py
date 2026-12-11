"""Need detection (Phase 16.6): what each idea NEEDS the viewer to see, read from the content, not from a template name.

Signals, strongest evidence first (each need records its evidence so the plan can say why):
  - structure: the idea runs long on the face with nothing changing (attention_reset), the topic changes (little word
    overlap with the previous idea), a question is asked (open loop), a promise is made ("3 settings")
  - delivery: stressed words and loud passages (energy_peak), a pause before the point (prosody)
  - content shape: numbers (quantity), contrast words (comparison), ordinals and steps (sequence), UI verbs
    (demonstration), on/off words (state_change), a defining phrase (definition), a new term (key_term)

The word lists are supporting evidence in several languages (beats.py cue sets), not the only trigger: a long face stretch
or a topic shift needs no vocabulary at all. Matching to a picture is capabilities.py's job; this module only says what is needed.
"""
from __future__ import annotations

import re

from reels.plan import beats as B

STATIC_FACE_S = 6.0            # a face-only idea this long, with no stress peak, is a stretch the viewer's attention leaves
TOPIC_OVERLAP = 0.08           # content-word overlap with the previous idea below this: the subject changed
STRESS_DENSE = 2               # this many stressed words in one idea is a delivery peak
CONTRAST = {"instead", "than", "versus", "vs", "unlike", "rather", "but", "however"}
QUESTION_START = {"what", "why", "how", "when", "where", "who", "which", "do", "does", "did", "can", "is", "are", "ఎందుకు", "ఏమిటి", "ఎలా"}
OFF_ON = {"off", "disable", "disabled", "enable", "enabled", "ఆఫ్", "ఆన్"}
_NUMBER_WORDS = {"one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "hundred", "thousand", "million"}
STOP = {"the", "a", "an", "and", "or", "to", "of", "in", "on", "at", "for", "with", "is", "are", "was", "it", "this", "that", "you", "your",
        "we", "i", "so", "then", "now", "just", "very", "can", "will", "have", "has", "be", "by", "as", "if", "but"}


def _content(tokens: list[str]) -> set[str]:
    return {t for t in tokens if len(t) > 3 and t not in STOP}


def detect(items: list[dict], tokens_of: dict[str, list[tuple[str, str, str]]], story: dict, prosody_by_id: dict) -> dict[str, list[dict]]:
    """{node id: [{kind, strength 0-1, evidence}]} for every idea of the story."""
    out: dict[str, list[dict]] = {}
    prev_words: set[str] = set()
    prev_role = ""
    by_item = {i["node"]: i for i in items}
    for n in story.get("nodes") or []:
        nid = n["id"]
        toks = tokens_of.get(nid, [])
        words = [t for _, t, _ in toks]
        cues = {B.cue_of(t) for t in words} | set(words)
        item = by_item.get(nid, {})
        dur = float(item.get("end", 0)) - float(item.get("start", 0))
        needs: list[dict] = []

        def add(kind: str, strength: float, why: str) -> None:
            needs.append({"kind": kind, "strength": round(min(strength, 1.0), 2), "evidence": why})

        stressed = [i for i, _, _ in toks if (prosody_by_id.get(i) or {}).get("stress")]
        face = item.get("choice", {}).get("type", "face") == "face"
        if face and dur >= STATIC_FACE_S and n["role"] not in ("hook", "cta"):
            add("attention_reset", 0.4 + 0.1 * (dur - STATIC_FACE_S), f"{dur:.1f} s on the face with nothing changing")
        cw = _content(words)
        if (prev_words and len(cw) >= 3 and len(prev_words) >= 3 and n["role"] not in ("hook", "cta")
                and len(cw & prev_words) / max(len(cw | prev_words), 1) < TOPIC_OVERLAP):
            # Overlap alone is weak (short ideas and ASR noise share nothing): a changed role makes it a real shift.
            add("topic_shift", 0.6 if n["role"] != prev_role else 0.45, "almost no words shared with the previous idea"
                + (f" and the role changed ({prev_role} to {n['role']})" if n["role"] != prev_role else ""))
        if len(stressed) >= STRESS_DENSE:
            add("energy_peak", 0.5 + 0.1 * len(stressed), f"{len(stressed)} stressed words")
        if words and (words[0] in QUESTION_START or any(t.endswith("?") for _, _, t in toks)):
            add("question", 0.5, "the idea asks a question")
        if any(any(ch.isdigit() for ch in t) for t in words) or set(words) & _NUMBER_WORDS:
            add("quantity", 0.7, "a number is said")
        if cues & CONTRAST and len(words) > 5:
            add("comparison", 0.5, "contrast words: " + ", ".join(sorted(cues & CONTRAST)))
        if cues & (B.STEP_WORDS):
            add("sequence", 0.5 + 0.1 * len(cues & B.STEP_WORDS), "step words: " + ", ".join(sorted(cues & B.STEP_WORDS)[:3]))
        if cues & (B.UI_VERBS):
            add("demonstration", 0.5 + 0.1 * len(cues & B.UI_VERBS), "UI verbs: " + ", ".join(sorted(cues & B.UI_VERBS)[:3]))
        if cues & OFF_ON:
            add("state_change", 0.5, "on/off words")
        if re.search(r"\b(means|called|stands for|known as|definition)\b", " ".join(words)):
            add("definition", 0.8, "a defining phrase")
        if n.get("need") == "metric" and not any(x["kind"] == "quantity" for x in needs):
            add("quantity", 0.5, "the story marks this idea as a metric")
        if n["role"] == "cta":
            add("call_to_action", 0.8, "the idea is the call to action")
        out[nid] = sorted(needs, key=lambda x: -x["strength"])
        prev_words = cw or prev_words
        prev_role = n["role"]
    return out
