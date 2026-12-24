"""Which typed transition each cut earns (render/transitions.py builds them).

The pacing planner (plan/pacing.py) decides WHERE the picture may change and how strongly (ease, cut or a flash on a
surprise). This pass decides HOW a meaningful cut looks, from what the cut means:

  a warning ("careful", జాగ్రత్త)            glitch, channel split, shake
  a surprise (story effect, pacing flash)    flash, shake, white flash, light burn
  a new section of the video                 whip / zoom blur (energetic), dip to black / focus pull (calm)
  time or place moves on in a story          dip to black, colour bloom
  a payoff, a result, a reveal               crash zoom, whip up, light burn, iris
  a turn ("but", కానీ)                       channel split, whip right
  a new idea                                 whip left / zoom blur / crash zoom by energy; a focus pull when calm

The cues, the menu and the transitions themselves live in library/creative/transitions.yaml.
Everything else keeps its hard cut or glide: rules.yaml says a transition must say something, so most cuts stay plain.
A budget keeps it that way (one typed transition per ~7 s at most, loud ones at most twice a reel, never the same one
twice in a row, a dwell between them), and variety comes from picking the least-used fitting option. The Compatibility
Engine can still veto one whose technique does not fit this video (Engine.transition_fits).
"""
from __future__ import annotations

import re

from reels.render.transitions import CATALOG, get, library

def _menu() -> dict:
    """What each meaning reaches for, most fitting first, by energy (calm < 0.4 <= mid < 0.62 <= high): the library's
    menu, then every library transition that says it `means` that, in catalogue order. New transitions join here
    without code (library/creative/transitions.yaml)."""
    lib = library()
    menu = {m: {bd: list(opts or []) for bd, opts in (bands or {}).items()} for m, bands in (lib.get("menu") or {}).items()}
    for t in CATALOG.values():
        for m, bands in (t.means or {}).items():
            for bd in bands or []:
                opts = menu.setdefault(m, {}).setdefault(bd, [])
                if t.id not in opts:
                    opts.append(t.id)
    return menu


# Words that say what a cut means (English, Telugu script, Tenglish), from the library.
CUES = {k: tuple(str(x) for x in v or []) for k, v in (library().get("cues") or {}).items()}
MENU = _menu()

STORY_FORMATS = ("personal-story", "kinetic-quote", "film-clip", "podcast-interview-clip")
SECONDS_PER_TYPED = 7.0
MIN_GAP_S = 3.0
MOOD_STEPS = 2.0            # how many places up a meaning's menu a perfectly suited transition may climb


def _band(e: float) -> str:
    return "high" if e >= 0.62 else ("mid" if e >= 0.4 else "low")


def _cue(text: str, kind: str) -> bool:
    low = text.lower()
    for c in CUES.get(kind, ()):
        if re.search(r"[a-z]", c):
            if re.search(rf"(?<![a-z']){re.escape(c)}(?![a-z'])", low):
                return True
        elif c in text:
            return True
    return False


def meaning(p: dict, opening_text: str, story_like: bool) -> list[str]:
    """What this cut means, strongest first (empty: nothing to say, keep the plain cut or glide)."""
    out = []
    entering = p.get("role") is not None
    if entering and _cue(opening_text, "warning"):
        out.append("warning")
    if p.get("transition") == "flash" or (entering and p.get("effect") == "surprise"):
        out.append("surprise")
    if p.get("shift") == "section":
        out.append("time" if story_like else "section")
    if entering and story_like and _cue(opening_text, "time"):
        out.append("time")
    if entering and (p.get("role") in ("payoff", "proof") or _cue(opening_text, "reveal")):
        out.append("reveal")
    if entering and (p.get("role") == "turn" or _cue(opening_text, "contrast")):
        out.append("contrast")
    if p.get("shift") == "idea":
        out.append("idea")
    if p.get("kind") == "jump":
        out.append("jump")
    return list(dict.fromkeys(out))


def assign(prop: dict, segments: list, words: list, *, signals: dict | None = None, fmt: str | None = None,
           fits=None, mood: dict | None = None) -> dict:
    """The pacing proposal with typed transitions on the cuts that mean something. `fits(tid) -> (ok, why)` is the
    Compatibility Engine's veto (Engine.transition_fits); None allows everything. `mood` (the plan's style.art.mood)
    reorders what a meaning offers: a cinematic scene reaches for light and dips, a driving list for whips."""
    from reels.plan.art_direction import transition_affinity
    signals = signals or {}
    by_id = {w.id: w for w in words}
    seg_by = {s.id: s for s in segments}
    story_like = fmt in STORY_FORMATS or "story" in signals
    total = sum(float(getattr(s, "duration", 0) or 0) for s in segments)
    max_typed = max(1, int(total // SECONDS_PER_TYPED))
    max_loud = 1 if total < 30 or float(prop.get("energy", 0.5)) < 0.4 else 2
    gap = max(MIN_GAP_S, 0.8 * float(prop.get("dwell_s") or MIN_GAP_S))
    used: dict[str, int] = {}
    last_t, last_id, loud, typed = -99.0, None, 0, 0
    out = []
    for k, p in enumerate(prop["segments"]):
        p = dict(p)
        s = seg_by.get(p["id"])
        base = p.get("transition", "ease")
        if k == 0 or s is None or getattr(s, "tight", False) or (base == "cut" and p.get("effect") == "urgency"):
            out.append(p)
            continue
        opening = " ".join(by_id[i].text for i in list(s.word_ids)[:8] if i in by_id)
        meanings = meaning(p, opening, story_like)
        at = float(p.get("at", 0.0))
        pick, because = None, ""
        if meanings and typed < max_typed and at - last_t >= gap:
            band = _band(float(p.get("energy", prop.get("energy", 0.5))))
            for m in meanings:
                options = [t for t in MENU.get(m, {}).get(band, []) if t != last_id and t in CATALOG]
                options = [t for t in options if not (CATALOG[t].loud and loud >= max_loud)]
                if fits is not None:
                    options = [t for t in options if fits(t)[0]]
                if options:
                    # The most fitting option, unless it has been used more than the next one: variety without
                    # giving up the meaning (the menu's order is the meaning's order).
                    pick = min(options, key=lambda t: (used.get(t, 0), options.index(t) - MOOD_STEPS * transition_affinity(mood, CATALOG[t].family),
                                                      options.index(t)))
                    because = m
                    break
        if pick is None:
            out.append(p)
            continue
        t = get(pick)
        used[pick] = used.get(pick, 0) + 1
        typed += 1
        loud += 1 if t.loud else 0
        last_t, last_id = at, pick
        p["transition"] = pick
        p["reason"] = f"{p.get('reason', '')}; {because}: {t.name.lower()} ({t.intent})"
        out.append(p)
    return {**prop, "segments": out, "typed": {k: v for k, v in sorted(used.items())}}
