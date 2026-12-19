"""How the Story Graph draft reads ideas against each other (2026-12-19 refinement).

A part of `plan/story.py`'s draft, not a second story layer: it only fills the draft's optional fields (links, role
fixes, importance, viewer effect, sections, uncertain) and every value it writes is a guess the review confirms.

It reads CONTEXT, not single keywords: a cue only counts together with what it does to the idea before it.
  correction   a repair cue ("sorry", "I mean", "no wait") AND the idea replaces a value for the same thing (a shared
               frame: "30 grams" fixes "20 grams", up to three ideas back) or repeats the idea just before, with no
               sign of an intended change ("was 99, now 49" is an offer, not a slip); a bare "sorry, 49" fixes only
               the value just said
  qualification  "but only / unless / except / as long as" limits the idea before it: not a contradiction
  refinement   "more precisely / specifically / to be exact" narrows the idea before it
  contradiction  a turn cue at the start that overturns ("but actually", "the truth is"), not a limit or a repair
  example      "for example / for instance / like when / imagine" names a case of the nearest earlier point
  explanation  "because / which means / the reason" gives the why of the idea before it
  evidence     a number, a study or a result after a point proves it (after a step it is that step's result)
  restatement  says an earlier idea again: most of its word stems were said before, or "in other words / again"
  payoff       a late idea that returns to the hook's meaning: shared word stems ("lost" ~ "losing"), a shared
               phrase, or a conclusion cue ("that's why", "in the end") with at least one shared stem
Sections: a topic change is read from the whole reel, not from a pause: the vocabulary on both sides of a boundary
must barely overlap, what follows must be new to the reel so far, and the ideas across it must not link.
A hook-like question alone ("did you know...", "what if...") opens a section only when the talk after it leaves the
old topic's words behind.
Telugu cue words are mapped to the same English cues (beats.cue_of plus the table below).
"""
from __future__ import annotations

import re

# Telugu cue words the beat planner does not map (prefix -> English cue).
TE_RELATION = {"ఎందుకంటే": "because", "ఉదాహరణ": "example", "సారీ": "sorry", "కానీ": "but", "అంటే": "means",
               "ముఖ్యంగా": "specifically", "మళ్ళీ": "again", "అందుకే": "that's_why", "చివరికి": "in_the_end",
               "ఇంకొక": "another", "రెండవ": "second"}
IRREGULAR = {"lost": "lose", "won": "win", "made": "make", "did": "do", "done": "do", "went": "go", "gone": "go",
             "saw": "see", "seen": "see", "found": "find", "got": "get", "felt": "feel", "took": "take",
             "taken": "take", "gave": "give", "given": "give", "bought": "buy", "thought": "think", "taught": "teach",
             "built": "build", "paid": "pay", "kept": "keep", "left": "leave", "began": "begin", "spent": "spend",
             "sold": "sell", "told": "tell", "wrote": "write", "written": "write", "ran": "run", "grew": "grow",
             "knew": "know", "came": "come", "became": "become", "broke": "break", "chose": "choose", "fell": "fall"}
STOP = frozenset({"this", "that", "with", "have", "your", "from", "they", "them", "then", "than", "what", "when",
                  "will", "just", "only", "very", "more", "most", "some", "much", "every", "been", "were", "here",
                  "there", "into", "about", "because", "would", "could", "should", "their", "which", "where", "also",
                  "really", "actually", "basically", "like", "know", "mean", "sorry", "thing", "things", "people"})
NUM_WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
             "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40,
             "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100, "thousand": 1000}

REPAIR = ("sorry", "oops", "i mean", "no wait", "wait no", "or rather", "correction", "my bad", "let me correct",
          "i meant", "కాదు కాదు")
CHANGE = ("was", "now", "from", "down to", "dropped", "reduced", "increased", "instead of", "used to", "earlier",
          "before", "after", "new price", "offer", "sale")
QUALIFY = ("but only", "only if", "only when", "unless", "except", "as long as", "at least", "but not", "not always",
           "but if", "but just", "of course", "that said", "although", "though", "provided")
REFINE = ("more precisely", "to be exact", "to be precise", "specifically", "more specifically", "in particular",
          "precisely", "exactly", "well more", "to be clear")
CONTRADICT = ("but actually", "actually", "but the truth", "the truth is", "in reality", "but really", "wrong",
              "instead", "however", "but here", "the real", "but that", "but")
EXAMPLE = ("for example", "for instance", "example", "like when", "imagine", "take my", "say you", "e.g", "case in point")
EXPLAIN = ("because", "the reason", "which means", "this means", "that means", "means", "so that", "that's because")
RESTATE = ("in other words", "again", "remember", "like i said", "as i said", "once more")
EVIDENCE = ("studies", "study", "research", "data", "i tested", "we tested", "survey", "according", "proof", "results")
CONCLUDE = ("that's why", "that is why", "that's how", "that is how", "and that's", "turns out", "in the end",
            "which is why", "so that's", "and that is", "finally", "that's_why", "in_the_end")
# Ordinals alone ("second step") count steps inside one topic, so only phrases that name a new item start a section.
NEW_TOPIC = ("next tip", "another tip", "another thing", "another way", "another trick", "another mistake", "secondly",
             "second tip", "third tip", "moving on", "now let's", "tip number", "part two", "bonus tip", "bonus",
             "one more thing", "one more tip", "next thing", "next trick", "next topic", "next mistake")
CLOSE = ("complete", "completed", "done", "that's it", "that is it", "finished", "thats all", "that's all")
PROMISE = ("i will show", "i'll show", "let me show", "here's how", "here is how", "you'll learn", "how i", "how to",
           "i'm going to show", "watch till", "by the end")

SLIP_REACH = 3                 # a late repair reaches at most this many ideas back
SECTION_MIN_NODES = 6          # shorter reels are one topic: no sections
SECTION_MIN_S = 25.0
SECTION_SIM = 0.2              # at most this share of shared stems across a boundary
SECTION_LOOKAHEAD = 3          # a rehook's section must not return to the old topic within this many ideas
SECTION_NOVEL = 0.5            # at least this share of what follows is new to the reel so far
REHOOK = ("if your", "if you", "why", "how", "what if", "did you know", "have you", "do you", "here's how",
          "here is how", "ever wondered", "the problem")
TE_CONDITIONAL = ("తే", "టే")  # Telugu "if": a verb ending, as in "పోతుంటే" (if it keeps draining)


def stem(token: str) -> str:
    """A crude English stem so 'lost', 'losing' and 'lose' meet; non-Latin words are left as they are."""
    t = token.lower().strip(".,!?\"'()")
    if not t.isascii() or not t.isalpha():
        return t
    t = IRREGULAR.get(t, t)
    for suf in ("ing", "ed", "es", "ly", "er", "s"):
        if t.endswith(suf) and len(t) - len(suf) >= 3:
            t = t[: -len(suf)]
            if len(t) >= 3 and t[-1] == t[-2] and t[-1] not in "ls":
                t = t[:-1]                                     # stopped -> stopp -> stop
            break
    return t.rstrip("e") if len(t) > 3 else t


def words(text: str) -> list[str]:
    """Lower-case tokens with Telugu cue words mapped to their English cue."""
    from reels.plan.beats import cue_of

    out = []
    for raw in str(text).lower().split():
        tok = cue_of(raw.strip(".,!?\"'()"))
        hit = max((k for k in TE_RELATION if tok.startswith(k)), key=len, default=None)
        out.append(TE_RELATION[hit] if hit else tok)
    return out


def stems(text: str) -> set[str]:
    return {stem(t) for t in words(text) if len(t) > 3 and t not in STOP}


def _opens(toks: list[str], phrases, within: int = 3) -> str | None:
    """The first phrase that starts within the first `within` tokens."""
    for p in phrases:
        for k in range(min(within, len(toks))):
            if " ".join(toks[k:k + len(p.split())]) == p:
                return p
    return None


def _has(toks: list[str], phrases) -> bool:
    joined = " " + " ".join(toks) + " "
    return any(f" {p} " in joined for p in phrases)


def values(toks: list[str]) -> set[str]:
    """Numbers said in an idea (digits or number words), as strings."""
    out = set()
    for t in toks:
        d = t.replace(",", "").replace("%", "").lstrip("$₹")
        if d.replace(".", "", 1).isdigit():
            out.add(d)
        elif t in NUM_WORDS:
            out.add(str(NUM_WORDS[t]))
    return out


def repair_split(toks: list[str]) -> bool:
    """Inside one breath: a value, a repair cue, then another value ("20 grams, sorry, 30") is a slip and its fix."""
    for k, t in enumerate(toks):
        if t in ("sorry", "oops") or (t == "mean" and k and toks[k - 1] == "i"):
            return bool(values(toks[:k])) and bool(values(toks[k + 1:k + 6]))
    return False


def read_relation(n: dict, prev: dict | None, earlier: list[dict], toks: list[str]) -> tuple[dict | None, str | None]:
    """(link to an earlier idea or None, the role this idea should have or None to keep it) from context."""
    if prev is None:
        return None, None
    mine = stems(n.get("claim", ""))
    # Correction: a repair cue, and it replaces a value or repeats the frame; an intended change is not a slip.
    if _opens(toks, REPAIR) and not _has(toks, CHANGE):
        slip, why = _slip_of(toks, mine, prev, earlier)
        if slip is not None:
            return ({"type": "corrects", "to": slip["id"], "why": why},
                    "claim" if n["role"] in ("turn", "proof") else None)
    if (q := _opens(toks, QUALIFY)) is not None:
        return {"type": "qualifies", "to": prev["id"], "why": f"'{q}' limits the idea before it"}, \
            "claim" if n["role"] == "turn" else None
    if (r := _opens(toks, REFINE)) is not None:
        return {"type": "refines", "to": prev["id"], "why": f"'{r}' narrows the idea before it"}, \
            "claim" if n["role"] == "turn" else None
    if (e := _opens(toks, EXAMPLE)) is not None:
        target = _nearest_point(n, earlier) or prev
        return {"type": "exemplifies", "to": target["id"], "why": f"'{e}' names a case of that point"}, None
    if (e := _opens(toks, EXPLAIN, within=2)) is not None:
        return {"type": "explains", "to": prev["id"], "why": f"'{e}' gives the why of the idea before it"}, None
    if (e := _opens(toks, RESTATE)) is not None:
        target = max(earlier, key=lambda m: len(mine & stems(m.get("claim", ""))), default=prev)
        return {"type": "restates", "to": target["id"], "why": f"'{e}' returns to it"}, None
    if (c := _opens(toks, CONTRADICT, within=2)) is not None and n["role"] == "turn":
        return {"type": "contradicts", "to": prev["id"], "why": f"opens on '{c}' and overturns the idea before it"}, None
    if n["role"] == "proof" or _opens(toks, EVIDENCE):
        if prev["role"] == "step":
            return {"type": "results_from", "to": prev["id"], "why": "a result right after a step"}, None
        target = _nearest_point(n, earlier) or prev
        if target.get("role") in ("claim", "turn", "setup", "hook", "payoff"):
            return {"type": "proves", "to": target["id"], "why": "a number, study or result after the point"}, \
                "proof" if n["role"] == "claim" else None
    return None, None


def _slip_of(toks: list[str], mine: set[str], prev: dict, earlier: list[dict]) -> tuple[dict | None, str]:
    """The idea a repair corrects. It must share the frame of the fix (the unit or thing: "grams", "salt", "monday"):
    a different number alone is not enough, or "stir for one minute. Sorry, 30 grams" would mark the stirring as the
    slip. A bare fix ("sorry, 49") has no frame and can only mean the idea just before, if that one said a value.
    The slip may sit a few ideas back when the speaker noticed late ("20 grams of salt. Stir it. Sorry, 30 grams")."""
    vals = values(toks)
    mine = {t for t in mine if t not in NUM_WORDS and not t.replace(".", "", 1).isdigit()}   # the frame, not the number
    if not mine:
        if vals and values(words(prev.get("claim", ""))):
            return prev, "a bare repair cue and a new value right after a value"
        return None, ""
    for m in reversed(earlier[-SLIP_REACH:]):
        theirs = values(words(m.get("claim", "")))
        frame = mine & {t for t in stems(m.get("claim", "")) if t not in NUM_WORDS}
        if not frame:
            continue
        if vals and theirs and vals != theirs:
            return m, f"a repair cue, then a different value for the same {sorted(frame)[0]}"
        if m is prev:
            return m, "a repair cue, then the same point said again"
    return None, ""


def _nearest_point(n: dict, earlier: list[dict]) -> dict | None:
    """The earlier idea this one most plausibly serves: the latest point (claim, turn, setup, hook, step) sharing a
    stem with it, else the latest point at all. An example or an explanation serves a point; it is not one."""
    mine = stems(n.get("claim", ""))
    points = [m for m in earlier if m.get("role") in ("claim", "turn", "setup", "hook", "step")
              and not any(x.get("type") in ("exemplifies", "explains", "corrects") for x in m.get("links") or [])]
    for m in reversed(points):
        if mine & stems(m.get("claim", "")):
            return m
    return points[-1] if points else None


def find_payoff(nodes: list[dict], total_s: float) -> tuple[dict | None, str]:
    """The later idea that pays the hook, read by meaning: shared stems, a shared two-word phrase, or a conclusion
    cue with a shared stem; only in the second half of the reel, never a step or the cta. (node, link type)."""
    if len(nodes) < 3 or nodes[0].get("role") != "hook":
        return None, "answers"
    hook = nodes[0]
    htoks = words(hook.get("claim", ""))
    hs = stems(hook.get("claim", ""))
    pairs = {(stem(a), stem(b)) for a, b in zip(htoks, htoks[1:]) if len(a) > 2 and len(b) > 3}
    kind = "delivers" if _has(htoks, PROMISE) else "answers"
    best, best_score = None, 0.0
    for n in nodes[2:]:
        if n.get("role") in ("step", "cta", "hook") or float(n.get("start", 0)) < 0.4 * total_s:
            continue
        toks = words(n.get("claim", ""))
        if _opens(toks, RESTATE) or _opens(toks, REPAIR):
            continue                                            # "in other words" / "sorry, 30": a summary or a fix, not the answer
        shared = len(hs & stems(n.get("claim", "")))
        phrase = any((stem(a), stem(b)) in pairs for a, b in zip(toks, toks[1:]))
        concl = bool(_opens(toks, CONCLUDE, within=2))
        if not (shared >= 2 or (shared >= 1 and (phrase or concl))):
            continue
        score = shared + phrase + 0.5 * concl
        if score >= best_score:                                 # ties: the later idea closes the loop
            best, best_score = n, score
    return best, kind


def _rehook(toks: list[str]) -> bool:
    """The idea opens a new problem or promise the way a hook does ("if your battery drains...")."""
    return bool(_opens(toks, REHOOK + PROMISE, within=2)) or any(
        not t.isascii() and t.endswith(TE_CONDITIONAL) for t in toks[:6])


def draft_sections(nodes: list[dict], total_s: float) -> list[str] | None:
    """A section name per node when the reel covers more than one topic, else None. A boundary needs a structural
    sign that a new topic starts (a new-topic cue, a closing line before it, or a new problem opened like a hook)
    AND the vocabulary to change (little shared across it, mostly new after it) AND no link across it. Low word
    overlap alone never makes a section (short ideas rarely share words), and neither does a pause."""
    if len(nodes) < SECTION_MIN_NODES or total_s < SECTION_MIN_S:
        return None
    st = [stems(n.get("claim", "")) for n in nodes]
    ids = [n["id"] for n in nodes]
    cuts = []
    for i in range(2, len(nodes) - 2):
        left, right = st[i - 2] | st[i - 1], st[i] | st[i + 1]
        if not left or not right:
            continue
        sim = len(left & right) / min(len(left), len(right))
        seen = set().union(*st[:i])
        novel = len(right - seen) / len(right)
        linked = any(x.get("to") in ids[:i] for m in nodes[i:] for x in m.get("links") or []
                     if x.get("type") in ("restates", "explains", "exemplifies", "proves", "qualifies", "refines",
                                          "corrects", "results_from"))
        toks = words(nodes[i].get("claim", ""))
        named = bool(_opens(toks, NEW_TOPIC)) or _has(words(nodes[i - 1].get("claim", "")), CLOSE)
        if linked or not (named or _rehook(toks)):
            continue
        if not named and _returns(st, cuts[-1] if cuts else 0, i):
            continue                    # a hook-like question inside the topic ("did you know..."): the talk comes back
        if sim <= SECTION_SIM and novel >= SECTION_NOVEL:
            if not cuts or i - cuts[-1] >= 2:
                cuts.append(i)
    if not cuts:
        return None
    names, bounds = [], [0, *cuts, len(nodes)]
    for a, z in zip(bounds, bounds[1:]):
        names.append(_section_name([n.get("claim", "") for n in nodes[a:z]], len(names) + 1))
    out = []
    for k, (a, z) in enumerate(zip(bounds, bounds[1:])):
        out += [names[k]] * (z - a)
    return out


def _returns(st: list[set[str]], start: int, i: int) -> bool:
    """True when the ideas right after `i` come back to the topic words of the part before it (a stem said in two or
    more of its ideas). A question opened like a hook only starts a new section when the talk does not return."""
    counts: dict[str, int] = {}
    for s in st[start:i]:
        for t in s:
            counts[t] = counts.get(t, 0) + 1
    topic = {t for t, c in counts.items() if c >= 2 and t not in NUM_WORDS}
    return bool(topic & set().union(*st[i:i + SECTION_LOOKAHEAD]))


def _section_name(claims: list[str], k: int) -> str:
    """The section's most repeated meaningful words (Latin words: Telugu reels name things in English); actions and
    order words ("enter", "next") name no topic."""
    from reels.plan.beats import STEP_WORDS, UI_VERBS

    skip = STOP | STEP_WORDS | UI_VERBS | set(NUM_WORDS)
    counts: dict[str, int] = {}
    first: dict[str, int] = {}
    for i, t in enumerate(t for c in claims for t in words(c)):
        t = re.sub(r"[^\w']+", "", t)
        if len(t) > 3 and t not in skip and t.isascii() and t.isalpha():
            counts[t] = counts.get(t, 0) + 1
            first.setdefault(t, i)
    if not counts:
        return f"part {k}"
    top = sorted(counts, key=lambda t: (-counts[t], first[t]))[:2]
    return " ".join(sorted(top, key=lambda t: first[t]))
