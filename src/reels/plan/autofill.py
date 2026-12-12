"""Slot auto-fill (Phase 16.6): replace the '?' a data block would ask the creator for with words the speaker said.

A '?' used to mean "ask the creator". The transcript almost always has the answer: the timeline step label is what is said
after the step word, the notification text is the line around the alert word, a UI row is the UI word being tapped.
Everything filled here is listed under `auto_filled` (with the source words) so the creator can veto it; what the transcript
cannot answer stays '?' and is asked once. Pure functions over (word id, shown word, raw word) tokens.
"""
from __future__ import annotations

import copy
import re

STOP = {"the", "a", "an", "and", "or", "to", "of", "in", "on", "at", "for", "with", "is", "are", "it", "this", "that", "you", "your",
        "then", "now", "just", "can", "will", "మీ", "ఈ", "ఆ", "అని", "చేసి", "గా"}


def _after(toks: list, wid: str, n: int, stop_at: str | None = None) -> list[str]:
    """Up to `n` words after `wid`, skipping filler, stopping at the word `stop_at`."""
    out, seen = [], False
    for i, t, _ in toks:
        if i == wid:
            seen = True
            continue
        if not seen:
            continue
        if stop_at and i == stop_at:
            break
        if t in STOP or len(t) < 2:
            continue
        out.append(t)
        if len(out) >= n:
            break
    return out


def _before_noun(toks: list, wid: str, taken: set[str], reach: int = 4) -> str:
    """The nearest Latin-letter noun within `reach` words before `wid` that is not filler, not an instruction and
    not already a row. Latin only: Telugu-script words are the language around the noun, not a label to draw."""
    prior = [(i, t) for i, t, _ in toks]
    k = next((n for n, (i, _) in enumerate(prior) if i == wid), None)
    if k is None:
        return ""
    for _, word in reversed(prior[max(0, k - reach):k]):
        if re.fullmatch(r"[a-z][a-z'-]{2,}", word) and word not in STOP and word not in taken:
            return word.capitalize()
    return ""


def _cap(words: list[str]) -> str:
    s = " ".join(words).strip()
    return s[:1].upper() + s[1:] if s else ""


TE_VERB_ENDINGS = ("ండి", "కోండి", "కొని", "ుకొని", "చేసి", "చేయండి", "ంచండి", "ేయండి", "ిస్తే", "చేస్తే", "ేసి", "ుకుని")


def _is_verb(word: str) -> bool:
    """Telugu imperative / conjunctive endings: such a word is an instruction, never a row label."""
    return any(word.endswith(e) for e in TE_VERB_ENDINGS)


def complete(prim: str, data: dict, toks: list) -> tuple[dict, list[str], list[str]]:
    """(data with '?' filled where the words allow, `auto_filled` notes, questions still open)."""
    data = copy.deepcopy(data)
    notes: list[str] = []
    if prim == "timeline":
        items = data.get("items") or []
        for k, it in enumerate(items):
            if it.get("label") == "?":
                nxt = items[k + 1]["at"] if k + 1 < len(items) else None
                words = _after(toks, it["at"], 3, nxt)
                if words:
                    it["label"] = _cap(words)
                    notes.append(f"timeline step {k + 1} labelled '{it['label']}' from the words after {it['at']}")
    elif prim == "notification":
        at = data.get("at")
        words = _after(toks, at, 7) if at else []
        if data.get("body") == "?" and words:
            data["body"] = _cap(words)[:78]
            notes.append(f"notification body '{data['body']}' from the speech after {at}")
        if data.get("title") == "?":
            data["title"] = "New notification"
            notes.append("notification title left generic ('New notification')")
        if data.get("app") == "?":
            data["app"] = ""
    elif prim == "ui_mockup":
        taps = data.get("taps") or []
        rows = data.get("rows") or []
        for tap in taps:
            if tap.get("row") == "?":
                words = _after(toks, tap["at"], 1) or [t for i, t, _ in toks if i == tap["at"]]
                if words and not _is_verb(words[-1]):       # a settings row is a thing, not an instruction: "Simple" yes, "చేసుకోండి" no
                    tap["row"] = _cap(words)
                    notes.append(f"tap row '{tap['row']}' from the word at {tap['at']}")
                    continue
                # Nothing to tap after the cue ("... details ఇక్కడ enter చేయండి"): the thing entered is the spoken noun
                # just before it, unless it is already a row of its own.
                named = {r.lower() for r in rows if r != "?"} | {str(x.get("row", "")).lower() for x in taps}
                before = _before_noun(toks, tap["at"], named)
                if before:
                    tap["row"] = before
                    notes.append(f"tap row '{before}' from the noun spoken just before {tap['at']}")
        data["rows"] = list(dict.fromkeys([t["row"] for t in taps if t.get("row") and t["row"] != "?"] + [r for r in rows if r != "?"]))
    elif prim == "definition_card":
        at = data.get("at")
        before = [t for i, t, _ in toks if i < (at or "") and t not in STOP][-2:]
        after = _after(toks, at, 9) if at else []
        if data.get("term") == "?" and before:
            data["term"] = _cap(before)
            notes.append(f"term '{data['term']}' from the words before the defining word")
        if data.get("meaning") == "?" and after:
            data["meaning"] = _cap(after)[:88]
            notes.append(f"meaning '{data['meaning']}' from the words after it")
    open_q = [f"{k}" for k, v in _walk(data) if v == "?"]
    return data, notes, open_q


def _walk(d, path=""):
    if isinstance(d, dict):
        for k, v in d.items():
            yield from _walk(v, f"{path}.{k}" if path else k)
    elif isinstance(d, list):
        for i, v in enumerate(d):
            yield from _walk(v, f"{path}[{i}]")
    else:
        yield path, d
