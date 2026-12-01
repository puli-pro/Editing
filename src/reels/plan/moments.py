"""Moments: coordinated beats across every channel (zoom, music, sound, captions, pacing), from library/moments.yaml.

A human editor does not fire isolated rules (card here, punch-in there). When the speaker says "can I tell you a
secret?", the music drops out, the picture eases closer, sounds go quiet and the type softens, all at once. A plan
lists those beats on words:

    "moments": [
      {"id": "m1", "type": "secret", "from_word": "w_0040", "to_word": "w_0046", "reason": "the lean-in line"},
      {"id": "m2", "type": "reveal", "from_word": "w_0050", "to_word": "w_0052", "reason": "the payoff",
       "zoom": {"kind": "snap", "to": 1.15}}
    ]

`reels moments <slug>` suggests candidates from the transcript (English, Telugu, Tenglish cue words, questions,
numbers); Claude chooses in the plan. This module resolves them to output times and hands each channel its part:
zoom factors per segment, a music volume envelope, sound cues and quiet windows, caption style windows.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from reels.paths import find_repo_root

FPS = 30
RETURN_FRAMES = 9               # the eased return after a moment: 0.3 s, so the picture settles instead of snapping


@dataclass
class Moment:
    id: str
    type: str
    start: float                 # output timeline
    end: float
    recipe: dict = field(default_factory=dict)
    reason: str = ""


def library(repo: Path | None = None) -> dict:
    p = (repo or find_repo_root()) / "library" / "moments.yaml"
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {} if p.exists() else {}


def _merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in over.items():
        out[k] = {**out[k], **v} if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def resolve(plan: dict, segments: list, words: list, lib: dict | None = None) -> tuple[list[Moment], list[str], list[str]]:
    from reels.plan.inserts import output_times

    lib = library() if lib is None else lib
    times = output_times(segments, words)
    errors: list[str] = []
    warnings: list[str] = []
    out: list[Moment] = []
    for k, m in enumerate(plan.get("moments") or [], 1):
        label = f"moment {k} ({m.get('id', '?')})"
        t = m.get("type")
        if t not in lib:
            errors.append(f"{label}: type {t!r} not in library/moments.yaml (have: {', '.join(sorted(lib))})")
            continue
        a, b = m.get("from_word"), m.get("to_word", m.get("from_word"))
        if a not in times or b not in times:
            errors.append(f"{label}: from_word/to_word must be words kept in the reel")
            continue
        if not str(m.get("reason", "")).strip():
            errors.append(f"{label}: give a reason for this moment")
        recipe = _merge(lib[t], {k2: v for k2, v in m.items() if k2 in ("zoom", "music", "sfx", "captions")})
        out.append(Moment(m.get("id") or f"m{k}", t, round(times[a][0], 3), round(times[b][1], 3), recipe,
                          m.get("reason", "")))
    out.sort(key=lambda x: x.start)
    for p, q in zip(out, out[1:]):
        if q.start < p.end:
            warnings.append(f"moments {p.id} and {q.id} overlap; the later one wins where they meet")
    return out, errors, warnings


# --- zoom ------------------------------------------------------------------------------


def zoom_factors(moments: list[Moment], segments: list) -> dict[int, list[str]]:
    """Per segment, zoompan factor expressions (segment-local frame `on`) for each moment's zoom."""
    from reels.render.graph import eased

    out: dict[int, list[str]] = {}
    t = 0.0
    starts = []
    for s in segments:
        starts.append(t)
        t += s.duration
    for m in moments:
        z = m.recipe.get("zoom") or {}
        to = float(z.get("to", 1.0))
        if to <= 1.0:
            continue
        for k, s in enumerate(segments):
            s0, s1 = starts[k], starts[k] + s.duration
            if m.end <= s0 or m.start >= s1:
                continue
            n = s.frames or round(s.duration * FPS)
            a = max(0, round((m.start - s0) * FPS))
            b = min(n, round((m.end - s0) * FPS))
            ret = min(n, b + RETURN_FRAMES)
            if z.get("kind") == "snap":
                up = min(a + 2, b)
                rise = f"{to - 1:.4f}*{eased(f'(on-{a})/{max(up - a, 1)}')}"
            else:
                up = b
                rise = f"{to - 1:.4f}*{eased(f'(on-{a})/{max(b - a, 1)}')}"
            fall = f"{to - 1:.4f}*(1-{eased(f'(on-{b})/{max(ret - b, 1)}')})"
            expr = (f"1+if(lt(on,{a}),0,if(lt(on,{up}),{rise},if(lt(on,{b}),{to - 1:.4f},"
                    f"if(lt(on,{ret}),{fall},0))))")
            out.setdefault(k, []).append(expr)
    return out


# --- music ------------------------------------------------------------------------------


def music_envelope(moments: list[Moment]) -> str | None:
    """volume= expression (dB -> linear) over output time t: each moment's duck with eased ramps."""
    parts = []
    for m in moments:
        mu = m.recipe.get("music") or {}
        db = float(mu.get("duck_db", 0))
        if db >= 0:
            continue
        r = float(mu.get("ramp_s", 0.3))
        a, b = m.start - r, m.end + r
        depth = 1 - 10 ** (db / 20)                         # how much of the bed to take away (1 = all)
        # 0 outside, ramps to depth across r at both ends
        shape = (f"if(between(t,{a:.3f},{b:.3f}),{depth:.4f}*min(1,min((t-{a:.3f})/{r:.3f},({b:.3f}-t)/{r:.3f})),0)")
        parts.append(shape)
    if not parts:
        return None
    deepest = parts[0]
    for p in parts[1:]:                                  # FFmpeg's max() takes two arguments: nest them
        deepest = f"max({deepest},{p})"
    return f"max(0,1-{deepest})"


# --- sound and captions -------------------------------------------------------------------


def quiet_windows(moments: list[Moment]) -> list[tuple[float, float]]:
    return [(m.start - 0.1, m.end + 0.1) for m in moments if (m.recipe.get("sfx") or {}).get("quiet")]


def sfx_cues(moments: list[Moment]) -> list[dict]:
    """Moment sounds as plan-style cues placed on output times (resolved by plan.sfx)."""
    out = []
    for m in moments:
        sx = m.recipe.get("sfx") or {}
        if sx.get("before"):
            # the lift peaks 150 ms before the word, so it never collapses into the landing sound
            out.append({"id": f"{m.id}-before", "sound": sx["before"], "at_time": round(m.start - 0.15, 3),
                        "gain_db": -2, "reason": f"moment {m.id} ({m.type}): lift into it"})
        if sx.get("land"):
            out.append({"id": f"{m.id}-land", "sound": sx["land"], "at_time": m.start, "gain_db": 0,
                        "reason": f"moment {m.id} ({m.type}): land it"})
    return out


def caption_styles(moments: list[Moment]) -> list[tuple[float, float, str]]:
    return [(m.start, m.end, m.recipe.get("captions", "normal")) for m in moments
            if m.recipe.get("captions", "normal") != "normal"]


# --- suggestions ---------------------------------------------------------------------------


def suggest(words: list, segments: list, lib: dict | None = None, overrides: dict | None = None,
            glossary: tuple = ()) -> list[dict]:
    """Candidate moments from cue words in the kept transcript (and questions). Claude decides; nothing is applied.

    Matches what the viewer reads, not only the raw transcript: the creator's caption fixes and English loanwords
    recovered from Telugu script (సెకండ్ -> second). On the first clip the raw text alone missed every
    "first / second / third setting".
    """
    from reels.render.loanwords import to_english

    lib = library() if lib is None else lib
    overrides = overrides or {}
    by_id = {w.id: w for w in words}
    kept = [by_id[wid] for s in segments for wid in s.word_ids if wid in by_id]
    kept_ids = [w.id for w in kept]

    def shown(w) -> str:
        t = overrides.get(w.id) or to_english(w.text, glossary) or w.text
        return t.lower().strip(".,!?\"'")
    text = [shown(w) for w in kept]
    # multi-word overrides ("first setting") count as their words
    flat, flat_ids = [], []
    for wid, t in zip(kept_ids, text):
        for part in t.split() or [t]:
            flat.append(part)
            flat_ids.append(wid)
    text, kept_ids_flat = flat, flat_ids
    out = []
    for t, recipe in lib.items():
        for cue in recipe.get("cues") or []:
            cue_l = cue.lower()
            if cue_l == "?":
                for i, w in enumerate(kept):
                    if w.text.endswith("?"):
                        a = max(0, i - 4)
                        out.append({"type": t, "from_word": kept_ids[a], "to_word": kept_ids[i], "cue": "?",
                                    "text": " ".join(x.text for x in kept[a:i + 1])})
                continue
            parts = cue_l.split()
            for i in range(len(text) - len(parts) + 1):
                if all(re.fullmatch(re.escape(p) + r"\w{0,3}", text[i + j]) for j, p in enumerate(parts)):
                    a = kept_ids.index(kept_ids_flat[i])
                    b = min(len(kept) - 1, kept_ids.index(kept_ids_flat[min(i + len(parts) - 1, len(text) - 1)]) + 2)
                    out.append({"type": t, "from_word": kept_ids[a], "to_word": kept_ids[b], "cue": cue,
                                "text": " ".join(shown(x) for x in kept[a:b + 1])})
    seen, uniq = set(), []
    for c in sorted(out, key=lambda c: kept_ids.index(c["from_word"])):
        key = (c["type"], c["from_word"])
        if key not in seen:
            seen.add(key)
            uniq.append(c)
    return uniq
