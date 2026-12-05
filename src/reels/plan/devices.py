"""`reels devices <slug>`: which editorial devices the words earn, and where (library/devices.yaml).

An editor reads the script and sees the graphics in it: "volume full" wants a filling bar, "turn off Wi-Fi and
Bluetooth" wants two switches flipping, "open settings, search accessibility, enable mono audio" wants the screen
itself. This module finds those moments in the kept transcript, as the viewer reads it (caption fixes and English
loanwords recovered from Telugu script), and suggests word windows. It never writes the plan: Claude chooses, fills
each device's data and checks it against the global rules in the library.
"""

from __future__ import annotations

import re
from pathlib import Path

from reels.paths import find_repo_root
from reels.project import load_yaml

NUMBER_WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
                "ten": 10, "ఒకటి": 1, "రెండు": 2, "మూడు": 3, "నాలుగు": 4, "ఐదు": 5,
                # English numbers as Telugu speakers say them, in Telugu script ("ఈ త్రీ సెట్టింగ్స్")
                "వన్": 1, "టూ": 2, "త్రీ": 3, "ఫోర్": 4, "ఫైవ్": 5, "సిక్స్": 6, "సెవెన్": 7, "ఎయిట్": 8, "నైన్": 9,
                "టెన్": 10}


def library(repo: Path | None = None) -> dict:
    return load_yaml((repo or find_repo_root()) / "library" / "devices.yaml") or {}


def _number(token: str) -> int | None:
    t = token.strip(".,!?").lower()
    if t.isdigit():
        return int(t)
    return NUMBER_WORDS.get(t)


UNIT_WORDS = {"second", "seconds", "minute", "minutes", "hour", "hours", "time", "times", "day", "days", "class",
              "half", "hand"}
PERCENT_WORDS = {"percent", "%", "శాతం", "పర్సెంట్"}
METRIC_MIN = 10            # a count-up only earns its place on a real metric: counting to 3 says nothing


def metric_at(tokens: list[str], i: int) -> int | None:
    """A metric worth animating at token i: a number of 10 or more, or any number beside a percent word."""
    n = _number(tokens[i])
    if n is None:
        return None
    if n >= METRIC_MIN:
        return n
    near = tokens[max(0, i - 1):i + 3]
    return n if any(t in PERCENT_WORDS for t in near) else None


def _match(cue: str, tokens: list[str], i: int) -> int:
    """Length in tokens if `cue` matches at i (each cue word may carry up to 3 extra letters: settings/setting)."""
    parts = cue.lower().split()
    if i + len(parts) > len(tokens):
        return 0
    ok = all(re.fullmatch(re.escape(p) + r"\w{0,3}", tokens[i + j]) for j, p in enumerate(parts))
    return len(parts) if ok else 0


def suggest(words: list, segments: list, lib: dict | None = None, overrides: dict | None = None,
            glossary: tuple = (), brief: dict | None = None, plan: dict | None = None) -> list[dict]:
    """Candidate devices with word windows. Each: device, template, family, zone, from_word, to_word, cues, text,
    and a note when something is missing (a brief field) or a rule applies."""
    from reels.plan.inserts import output_times
    from reels.plan.schema import caption_mode
    from reels.render.loanwords import to_english

    lib = library() if lib is None else lib
    overrides, brief = overrides or {}, brief or {}
    # The plan's caption mode wins over the brief's (the same rule the render and the profile use), so the
    # script guard never disagrees with what the captions will actually show.
    mode = caption_mode(plan or {}, brief.get("speech_language"), brief.get("caption_mode"))
    latin_script = mode in ("english", "tenglish")
    by_id = {w.id: w for w in words}
    kept = [by_id[wid] for s in segments for wid in s.word_ids if wid in by_id]
    if not kept:
        return []
    times = output_times(segments, words)
    total = sum(s.duration for s in segments)

    def shown(w) -> str:
        return (overrides.get(w.id) or to_english(w.text, glossary) or w.text).lower().strip(".,!?\"'")

    # Flatten multi-word overrides ("first setting") into tokens that remember their word ID.
    tokens, ids = [], []
    for w in kept:
        for part in shown(w).split() or [shown(w)]:
            tokens.append(part)
            ids.append(w.id)

    def t_of(wid: str) -> float:
        return times[wid][0]

    def window(a: int, b: int, pad: int = 2) -> tuple[str, str, str]:
        ka = max(0, [w.id for w in kept].index(ids[a]) - 0)
        kb = min(len(kept) - 1, [w.id for w in kept].index(ids[b]) + pad)
        return kept[ka].id, kept[kb].id, " ".join(shown(x) for x in kept[ka:kb + 1])

    hits_by: dict[str, list[tuple[int, int, str]]] = {}
    for name, d in lib.items():
        found = []
        for cue in d.get("cues") or []:
            for i in range(len(tokens)):
                n = _match(cue, tokens, i)
                if n:
                    found.append((i, i + n - 1, cue))
        if d.get("needs_metric"):
            # The number itself is the cue ("50 off", "zero percent fee"); unit words alone are not enough.
            found = [(i, i, f"metric {metric_at(tokens, i)}") for i in range(len(tokens)) if metric_at(tokens, i) is not None]
        if name == "chapter_card":
            # An ordinal is a chapter only as itself and not before a unit: "first two seconds" and "seconds" are
            # not chapters (the cue's 3-letter tolerance had matched "seconds" to "second").
            found = [h for h in found if tokens[h[0]] == h[2].split()[0].lower()
                     and (h[1] + 1 >= len(tokens) or tokens[h[1] + 1] not in UNIT_WORDS)
                     and (h[0] + 1 >= len(tokens) or _number(tokens[h[0] + 1]) is None)]
        hits_by[name] = sorted(set(found))

    chapter_hits = len({ids[i] for i, _, _ in hits_by.get("chapter_card", [])})
    out = []
    for name, d in lib.items():
        base = {"device": name, "template": d.get("template"), "family": d.get("family"), "zone": d.get("zone"),
                **({"effect": d["effect"]} if d.get("effect") else {})}
        if d.get("latin_only") and not latin_script:
            continue
        if d.get("needs_brief") and not brief.get(d["needs_brief"]):
            if hits_by.get(name) or d.get("whole_reel"):
                out.append({**base, "from_word": None, "to_word": None, "cues": [], "text": "",
                            "note": f"needs brief.{d['needs_brief']}"})
            continue
        if d.get("whole_reel"):
            out.append({**base, "from_word": kept[0].id, "to_word": kept[-1].id, "cues": [], "text": "whole reel",
                        "note": d.get("rules", "")})
            continue
        hits = hits_by.get(name) or []
        if not hits:
            continue
        if d.get("needs_chapters") and chapter_hits < int(d["needs_chapters"]):
            continue
        if d.get("hook_only"):
            hits = [h for h in hits if t_of(ids[h[0]]) <= max(8.0, 0.15 * total)]
        if d.get("tail_share"):
            hits = [h for h in hits if t_of(ids[h[0]]) >= total * (1 - float(d["tail_share"]))]
        if d.get("needs_number"):
            hits = [h for h in hits if any(_number(tokens[j]) for j in range(max(0, h[0] - 2), h[0]))]
        if not hits:
            continue
        span = float(d.get("window_s", 4.0))
        need = int(d.get("min_hits", 1))
        chapter_starts = sorted(t_of(ids[a]) for a, _, _ in hits_by.get("chapter_card", []))
        if name == "chapter_card":
            # Each ordinal is its own chapter: one card per distinct word, in order.
            seen = set()
            for a, b, cue in hits:
                if ids[a] in seen:
                    continue
                seen.add(ids[a])
                fw, tw, text = window(a, b, pad=3)
                out.append({**base, "from_word": fw, "to_word": tw, "cues": [cue], "text": text,
                            "note": f"chapter {len(seen)} of {chapter_hits}"})
            if len(seen) < need:
                out = [o for o in out if o["device"] != name]
            continue
        # Cluster hits that sit within `span` seconds: one suggestion per cluster.
        # A cluster grows while hits keep coming (each within span/2 of the last, inside span overall) and never
        # crosses a chapter start: a demo or a prop belongs to one idea (the first draft merged the end of chapter 1
        # with the start of chapter 2 into one "demo").
        clusters: list[list[tuple[int, int, str]]] = []
        for h in hits:
            t = t_of(ids[h[0]])
            if clusters:
                first, last = t_of(ids[clusters[-1][0][0]]), t_of(ids[clusters[-1][-1][0]])
                crosses = any(last < c <= t for c in chapter_starts)
                if not crosses and t - last <= span / 2 and t - first <= span:
                    clusters[-1].append(h)
                    continue
            clusters.append([h])
        for c in clusters:
            distinct = {ids[h[0]] for h in c}
            if len(distinct) < need:
                continue
            fw, tw, text = window(c[0][0], c[-1][1])
            if d.get("latin_only") and re.search(r"[\u0C00-\u0C7F]", text):
                continue
            note = d.get("rules", "")
            if name == "title_header":
                num = next(_number(tokens[j]) for j in range(max(0, c[0][0] - 2), c[0][0]) if _number(tokens[j]))
                note = f"suggested text: '{num} {tokens[c[0][0]]}'. " + note
            out.append({**base, "from_word": fw, "to_word": tw, "cues": sorted({h[2] for h in c}), "text": text,
                        "note": note})
    order = {w.id: k for k, w in enumerate(kept)}
    return sorted(out, key=lambda o: (order.get(o["from_word"], -1), o["device"]))
