"""`reels speech <slug> [--apply]`: Speech Design, every phrase decides its own type, size and place.

The Phrase Map (plan/phrases.py) says what each phrase turns on. This step decides, per phrase, what an editor would do
with it on screen, the way the creator's references do (library/playbook/speech_grammar.yaml):

  voice   which face each tier takes (the reel's type system: render/fonts.py roles), its case, whether the hero
          takes the reel's accent; from what the phrase is about (writing -> handwriting) and what it is for
          (a payoff lands in the loudest face)
  size    the hero's size from the phrase's job (a payoff the largest, an aside the smallest), the small words a
          third of it; then fitted to the room the place leaves, with the real advance widths of the chosen font
  place   where the lockup goes this time: above the head, beside the face, on the chest; from the faces and hands
          on the OUTPUT frame while the phrase is said (the same crop the render uses), the safe zone and every other
          graphic; never the same place three phrases running
  lockup  how the small words sit round the hero: lead-hero-tail, lead-hero, hero-tail, hero

A designed phrase becomes one overlay insert (`source: "speech"`, template `speech-lockup`) sized to its lockup and
timed by word IDs; the running captions step aside while it is on screen. A phrase with no hero, a corrected slip, an
unsure word, a phrase under a picture or in a composed layout, or one that fits nowhere large enough stays in the
caption band, with the reason. Nothing here renders: `reels insert <slug> <id>` builds a lockup's file.

The plan's `speech_design` block: {enabled: auto | true | false, source: auto | manual, phrases: [...decisions]}.
`enabled: false` turns the step off (band captions as before); `source: manual` keeps the creator's decisions.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from reels.paths import find_repo_root
from reels.plan import phrases as PH
from reels.plan.phrases import grammar, plain

SOURCE = "speech"
TEMPLATE = "speech-lockup"
OUT_W, OUT_H = 1080, 1920
PAD = 18                      # air between a lockup's ink and its box edge (shadows and descenders live here)
SPREAD_EM = 0.105          # hyperframes/templates/speech-lockup: a spread hero opens from -.015em to .09em per letter
SLAM_SCALE = 1.12          # render/lockup_html.py slam_scale: a slammed hero lands from this much larger
RUPEE_W = 1.08                # the drawn rupee sign's width, in the face's own zeros (no bundled face has the letter)
WALL_PLACES = ("above_head", "beside_face", "around_head", "behind")     # type here sits on the wall, not on the speaker
GAP_FROM_HEAD = 28            # a lockup never sits tighter than this to the head zone
JOB_SIZE = {"hook": 1.0, "payoff": 1.0, "turn": 0.95, "cta": 0.85, "claim": 0.85, "proof": 0.8, "step": 0.8,
            "setup": 0.72, "aside": 0.62}
ACCEPT = 0.8                  # a place is taken when it holds the hero at this share of its ideal size


def is_speech(entry) -> bool:
    """A plan insert (dict) or a resolved Insert that Speech Design owns."""
    src = entry.get("source") if isinstance(entry, dict) else getattr(entry, "source", "")
    return src == SOURCE


def is_wordplay(i) -> bool:
    """A word set large by plan/wordplay.py (`reels visuals`, only while speech design stands aside)."""
    get = i.get if isinstance(i, dict) else (lambda k, d=None: getattr(i, k, d))
    return get("source") == "auto" and get("template") == "word-swap" and str(get("id") or "").endswith("-word")


def is_speech_fallback(i) -> bool:
    """A speech typography graphic drafted by `visuals` (wordplay or discovered kinetic-text) that yields to Speech Design."""
    get = i.get if isinstance(i, dict) else (lambda k, d=None: getattr(i, k, d))
    return is_wordplay(i) or (get("source") == "auto" and get("template") == "kinetic-text"
                              and str(get("id") or "").endswith("-kinetic-text"))


def others(inserts: list) -> list:
    return [i for i in inserts or [] if not is_speech(i)]


def enabled(plan: dict, brief: dict | None = None) -> bool:
    """On unless the plan or the brief turns it off (`speech_design: false` or `{enabled: false}`)."""
    for src in ((plan or {}).get("speech_design"), (brief or {}).get("speech_design")):
        if src is False or (isinstance(src, dict) and src.get("enabled") is False):
            return False
    return True


def active(plan: dict, brief: dict | None = None) -> bool:
    """Speech design is on AND carried this reel. When it stepped aside (C: too few confident designs), the existing
    captions and edit run as before, word play included."""
    block = (plan or {}).get("speech_design")
    return enabled(plan, brief) and not (isinstance(block, dict) and block.get("stood_aside"))


ENERGY_OF_PRESET = {"calm-story": "low", "high-energy": "high"}


def reel_energy(plan: dict, words: list, prosody: dict | None) -> str:
    """low, mid or high: the creator's preset when it says (calm-story, high-energy), else measured from the speaking
    pace and stress (plan/pacing.py energy)."""
    if plan.get("preset") in ENERGY_OF_PRESET:
        return ENERGY_OF_PRESET[plan["preset"]]
    from reels.plan.pacing import energy
    from reels.plan.prosody import by_id

    e = energy(words, by_id(prosody))
    return "low" if e < 0.35 else "high" if e > 0.65 else "mid"


# --- typesetting with the real font ----------------------------------------------------------------------------------

@lru_cache(maxsize=32)
def _metrics(path: str) -> tuple[dict, int, float, float]:
    """(advance per code point in font units, units per em, ascent, descent as shares of the em)."""
    from fontTools.ttLib import TTFont

    with TTFont(path, lazy=True) as f:
        cmap = f.getBestCmap() or {}
        hmtx = f["hmtx"].metrics
        upem = int(f["head"].unitsPerEm)
        adv = {cp: hmtx[g][0] for cp, g in cmap.items() if g in hmtx}
        hhea = f["hhea"]
        return adv, upem, hhea.ascent / upem, -hhea.descent / upem


def text_width(font_file: str, text: str, px: float, fallback: str | None = None, tracking: float = 0.0) -> float:
    """Width in px of `text` set in `font_file` at `px`: real advance widths; a letter the face lacks takes the
    fallback face's advance (Telugu inside a Latin face), else half an em. Shaping only narrows Telugu (marks carry no
    advance), so the sum is a safe upper bound."""
    repo = find_repo_root() / "fonts"
    adv, upem, _, _ = _metrics(str(repo / font_file))
    fb = _metrics(str(repo / fallback)) if fallback else None
    total = 0.0
    for ch in text:
        cp = ord(ch)
        if cp in adv:
            total += adv[cp] / upem
        elif ch == "₹" and ord("0") in adv:
            total += RUPEE_W * adv[ord("0")] / upem          # drawn by hand to match the face (render/lockup_html.rupee)
        elif fb and cp in fb[0]:
            total += fb[0][cp] / fb[1]
        else:
            total += 0.5
    safety = 1.06 if any("\u0c00" <= ch <= "\u0c7f" for ch in text) else 1.0
    return total * px * safety + max(len(text) - 1, 0) * tracking * px


def _script(text: str) -> str:
    """The script most of the letters are in (a Tenglish line with one Telugu word is still a Latin line)."""
    te = sum("\u0c00" <= ch <= "\u0c7f" for ch in text)
    la = sum(ch.isascii() and ch.isalnum() for ch in text)
    return "telugu" if te > la else "latin"


def face_pair(fonts: dict, role: str, text: str) -> tuple[dict, str]:
    """(the face for this text's main script, the same role's face in the other script) so a mixed line draws every
    letter in a face the reel chose, never the browser's default."""
    face = face_for(fonts, role, text)
    other = face_for(fonts, role, "a" if _script(text) == "telugu" else "తె")
    return face, other["file"]


def face_for(fonts: dict, role: str, text: str) -> dict:
    """The face a role takes for this text's script, from the plan's type system, with a catalogue fallback."""
    script = _script(text)
    face = ((fonts or {}).get(script) or {}).get(role) or ((fonts or {}).get(script) or {}).get("body")
    if not face:
        from reels.render.fonts import type_system

        face = (type_system("editorial").get(script) or {}).get(role) or {}
    return face or {"file": "Inter-SemiBold.ttf", "family": "Inter SemiBold"}


def _cased(text: str, case: str, face: dict) -> str:
    if _script(text) != "latin":
        return text
    if case == "upper" or face.get("case") == "upper":
        return text.upper()
    if case == "title":
        return " ".join(p[:1].upper() + p[1:] if p else p for p in text.split(" "))
    return text


def line_height(text: str, hero: bool) -> float:
    """Line height as a share of the size: display heroes set tight, Telugu needs room above and below its letters."""
    if _script(text) == "telugu":
        return 1.32 if hero else 1.45
    return 1.0 if hero else 1.22


def _wrap(words: list[dict], face: dict, px: float, limit: float, fallback: str) -> list[list[dict]] | None:
    """Greedy lines no wider than `limit`; None when one word alone is wider."""
    lines, cur = [], []
    for w in words:
        trial = cur + [w]
        if text_width(face["file"], " ".join(x["text"] for x in trial), px, fallback) <= limit:
            cur = trial
            continue
        if not cur:
            return None
        lines.append(cur)
        cur = [w]
        if text_width(face["file"], w["text"], px, fallback) > limit:
            return None
    if cur:
        lines.append(cur)
    return lines


def typeset(phrase: dict, voice: dict, fonts: dict, hero_px: float, room_w: float, g: dict,
            arrangement: str = "stack", hero_pad_em: float = 0.0) -> dict | None:
    """The lockup at one hero size: every line with its face, size and box (x, y, w) inside the lockup, and the
    lockup's width and height. None when it cannot fit `room_w`.

    stack  small lead above the hero (flush left), small tail below it (flush right): the references' usual lockup
    side   the small words in a column beside the hero, centred on it: for a wide, short room (the chest of a close-up)
    inline large and small words on one baseline, when small words stand between large ones: a quiet line, a short room

    Any number of words may be large (`hero_words`); each run of them is a line of its own, the small words between."""
    sizes, tiers = g.get("sizes") or {}, g.get("tiers") or {}
    rows = [r for r in phrase["words"] if r["tier"] != "drop"]
    hero_ids = phrase.get("hero_words") or [phrase["hero"]]
    hi = [k for k, r in enumerate(rows) if r["id"] in hero_ids]
    if not hi:
        return None
    lead, hero, tail = rows[:hi[0]], [rows[k] for k in hi], rows[hi[-1] + 1:]
    # The large words stand in runs; the words between two runs stay small, on their own line between them (2026-12-26:
    # they used to be blown up with the pair around them, so "of" was as loud as the words it joined).
    runs: list[tuple[bool, list[dict]]] = []
    for k in range(hi[0], hi[-1] + 1):
        big = k in hi
        if runs and runs[-1][0] == big:
            runs[-1][1].append(rows[k])
        else:
            runs.append((big, [rows[k]]))
    if arrangement == "side" and (not (lead or tail) or len(runs) > 1):
        return None
    if arrangement == "inline" and len(runs) < 2:
        return None
    hero_text = " ".join(r["text"] for r in hero)
    hface, hfb = face_pair(fonts, voice["hero"], hero_text)
    limit = room_w - 2 * PAD
    hscale = float(hface.get("scale") or 1.0)
    small = max(float(sizes.get("small_min_px", 40)), min(float(sizes.get("small_max_px", 72)),
                                                       hero_px * float(tiers.get("support", 0.34))))
    gap = float(sizes.get("line_gap", 0.04)) * hero_px

    # The hero's motion is part of its size: a drawn-out hero opens its letter spacing while held and a slam lands
    # from larger (render/lockup_html.py), so the room must hold the widest frame, not the first (2026-12-21, Nani:
    # "GANG LEADER" spread past its box and was cut to "GANG LEADEI").
    spread_em = SPREAD_EM if "drawn_out" in (phrase.get("form") or []) else 0.0
    grow = SLAM_SCALE if voice.get("slam") or voice.get("press") else 1.0

    def make(words: list[dict], face: dict, fb: str, px: float, role: str, is_hero: bool, align: str) -> dict:
        text = " ".join(w["text"] for w in words)
        lh = line_height(text, is_hero)
        pad = 2 * hero_pad_em * px * len(words) if is_hero else 0.0       # a chip's padding is part of its width
        width = text_width(face["file"], text, px, fb) + pad
        if is_hero:
            width = (width + spread_em * px * len(text)) * grow
        return {"role": role, "face": face, "fallback": fb, "px": round(px), "align": align, "words": words,
                "hero": is_hero, "width": width, "lh": lh, "height": px * lh}

    small_case = voice.get("small_case") or ("as-spoken" if voice["small"] in ("key", "note") else voice["case"])

    def smalls(part: list[dict], width: float, align: str) -> list[dict] | None:
        if not part:
            return []
        sface, sfb = face_pair(fonts, voice["small"], " ".join(r["text"] for r in part))
        sscale = float(sface.get("scale") or 1.0)
        ws = [{"id": r["id"], "text": _cased(r["text"], small_case, sface), **({"whisper": True} if r["tier"] == "whisper" else {})}
              for r in part]
        wrapped = _wrap(ws, sface, small * sscale, width, sfb)
        if wrapped is None or len(wrapped) > (2 if arrangement == "stack" else 3):
            return None
        return [make(ln, sface, sfb, small * sscale, voice["small"], False, align) for ln in wrapped]

    # A: the large words take the accent; when the whole line is large, only its last full word does, or nothing in it
    # would stand out (a punchline's accent sits on its last word)
    shape = phrase.get("emphasis") or "hero"
    if shape == "line":
        carry = [next((r["id"] for r in reversed(hero) if r["tier"] != "whisper"), hero[-1]["id"])]
    else:
        carry = [r["id"] for r in hero]
    hero_words = [{"id": r["id"], "text": _cased(r["text"], voice["case"], hface), **({} if r["id"] in carry else {"quiet": True})}
                  for r in hero]
    if arrangement == "stack":
        by_id = {w["id"]: w for w in hero_words}
        most = max(2, -(-len(hero_words) // 2))            # large words read in lines of two or so, never a tall column
        hl = []
        for big, part in runs:
            if big:
                got = _wrap([by_id[r["id"]] for r in part], hface, hero_px * hscale, limit, hfb)
                if got is None or len(got) > most:
                    return None
                hl += [make(ln, hface, hfb, hero_px * hscale, voice["hero"], True, "center") for ln in got]
            else:
                between = smalls(part, limit, "center")
                if between is None:
                    return None
                hl += between
        if max(ln["width"] for ln in hl) > limit:
            return None
        top, bottom = smalls(lead, limit, "left" if tail else "center"), smalls(tail, limit, "right" if lead else "center")
        if top is None or bottom is None:
            return None
        lines = top + hl + bottom
        inner = max(ln["width"] for ln in lines)
        y = PAD
        for ln in lines:
            ln.update({"x": PAD, "y": y, "w": inner})
            y += ln["height"] + gap
        w, h = inner + 2 * PAD, y - gap + PAD
        kind = "lead-hero-tail" if lead and tail else "lead-hero" if lead else "hero-tail" if tail else "hero"
        if len(runs) > 1:
            kind = "stacked"
    elif arrangement == "inline":
        # one line, read left to right: the large words and the small ones between them share a baseline
        by_id = {w["id"]: w for w in hero_words}
        lines, x, sep = [], float(PAD), 0.14 * hero_px
        for big, part in ([(False, lead)] if lead else []) + runs + ([(False, tail)] if tail else []):
            if big:
                ln = make([by_id[r["id"]] for r in part], hface, hfb, hero_px * hscale, voice["hero"], True, "center")
            else:
                got = smalls(part, limit, "center")
                if got is None or len(got) != 1:
                    return None
                ln = got[0]
            ln.update({"x": x, "w": ln["width"]})
            x += ln["width"] + sep
            lines.append(ln)
        big_h = max(ln["height"] for ln in lines if ln["hero"])
        for ln in lines:
            ln["y"] = PAD if ln["hero"] else PAD + 0.86 * big_h - ln["height"] + 0.1 * small
        w, h = x - sep + PAD, big_h + 2 * PAD
        if w - 2 * PAD > limit:
            return None
        kind = "inline"
    else:
        h0 = make(hero_words, hface, hfb, hero_px * hscale, voice["hero"], True, "center")
        if h0["width"] > limit:
            return None
        col_w = max(limit - h0["width"] - 2 * gap - 24, 0) / (2 if lead and tail else 1)
        if col_w < 120:
            return None
        left, right = smalls(lead, col_w, "right"), smalls(tail, col_w, "left")
        if left is None or right is None:
            return None
        lw = max((ln["width"] for ln in left), default=0.0)
        rw = max((ln["width"] for ln in right), default=0.0)
        sep = 0.12 * hero_px
        # A column hangs from the hero's cap line (lead) or stands on its baseline (tail), the way a typesetter
        # aligns small words to a display word; centring them leaves them floating (still-page review, 2026-12-20).
        cap_top, base = PAD + 0.1 * h0["height"], PAD + 0.86 * h0["height"]

        def column(col: list[dict], x: float, cw: float, hang: bool) -> None:
            ch = sum(ln["height"] for ln in col)
            yy = cap_top - 0.12 * small if hang else base - ch + 0.1 * small
            for ln in col:
                ln.update({"x": x, "y": yy, "w": cw})
                yy += ln["height"]

        column(left, PAD, lw, hang=True)
        hx = PAD + (lw + sep if left else 0)
        h0.update({"x": hx, "y": PAD, "w": h0["width"]})
        rx = hx + h0["width"] + sep
        column(right, rx, rw, hang=False)
        lines = left + [h0] + right
        top_y = min(ln["y"] for ln in lines)
        if top_y < PAD:                                   # a column taller than the hero pushes everything down
            for ln in lines:
                ln["y"] += PAD - top_y
        w = (rx + rw if right else hx + h0["width"]) + PAD
        h = max(ln["y"] + ln["height"] for ln in lines) + PAD
        if w - 2 * PAD > limit:
            return None
        kind = "side-lead" if left and not right else "side-tail" if right and not left else "side"
    return {"lines": lines, "w": w, "h": h, "lockup": kind, "hero_px": round(hero_px)}


# --- voice -----------------------------------------------------------------------------------------------------------

def _matches(when: dict, have: dict) -> bool:
    for key, want in (when or {}).items():
        want = want if isinstance(want, list) else [want]
        if not set(want) & set(have.get(key) or []):
            return False
    return True


def _facts(phrase: dict, **more) -> dict:
    return {"tag": phrase.get("tags") or [], "feeling": [phrase.get("feeling")], "job": [phrase.get("job")],
            "form": phrase.get("form") or [], **{k: [v] for k, v in more.items()}}


KINETIC = ("count", "chip", "write", "echo", "shake")    # render/lockup_html.py draws each


def kinetic_for(phrase: dict, g: dict) -> tuple[str | None, str]:
    """(kinetic form, why) for the hero, or (None, "") when it simply arrives."""
    from reels.render.lockup_html import _count_parts

    hero = " ".join(r["text"] for r in phrase.get("words") or [] if r["id"] in (phrase.get("hero_words") or [phrase.get("hero")]))
    for rule in g.get("kinetic") or []:
        if not _matches(rule.get("when") or {}, _facts(phrase)):
            continue
        if rule.get("needs") == "countable" and not _count_parts(hero):
            continue
        return rule.get("kinetic"), rule.get("why", "")
    return None, ""


def sound_for(phrase: dict, kinetic: str | None, place: str, g: dict) -> str | None:
    """The action sound the hero earns (the first matching rule), or None."""
    for rule in (g.get("sound") or {}).get("rules") or []:
        if _matches(rule.get("when") or {}, _facts(phrase, kinetic=kinetic, place=place)):
            return rule.get("kind")
    return None


def places_for(phrase: dict, g: dict) -> list[str]:
    for rule in g.get("place_rules") or []:
        when = rule.get("when") or {}
        ok = all(set(v if isinstance(v, list) else [v]) & set(
            {"job": [phrase.get("job")], "form": phrase.get("form") or [], "feeling": [phrase.get("feeling")],
             "tag": phrase.get("tags") or []}.get(k, [])) for k, v in when.items())
        if ok:
            return list(rule.get("prefer") or [])
    return ["chest", "above_head", "beside_face"]


# --- the room each place leaves ---------------------------------------------------------------------------------------

def _hits(a: tuple, b: tuple) -> bool:
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


def head_box(faces: list[tuple]) -> tuple | None:
    """The union of every face box on screen while the phrase is said, as the face zone (hair and air included)."""
    from reels.plan.inserts import face_zone

    if not faces:
        return None
    zs = [face_zone(f) for f in faces]
    return (min(z[0] for z in zs), min(z[1] for z in zs), max(z[2] for z in zs), max(z[3] for z in zs))


def room(place: str, head: tuple | None, eye_y: float | None, zone: dict) -> tuple | None:
    """(x0, y0, x1, y1) the place leaves on the frame, or None when it leaves nothing."""
    sx0, sx1 = zone["x"]
    sy0, sy1 = zone["y"]
    if head is None:                                    # no face: the upper and lower thirds of the safe zone
        mid = (sy0 + sy1) / 2
        return {"above_head": (sx0, sy0, sx1, mid - 40), "chest": (sx0, mid + 40, sx1, sy1),
                "beside_face": None}.get(place)
    hx0, hy0, hx1, hy1 = head
    if place == "above_head":
        r = (sx0, sy0, sx1, hy0 - GAP_FROM_HEAD)
    elif place == "chest":
        r = (sx0, hy1 + GAP_FROM_HEAD, sx1, sy1)
    elif place == "beside_face":
        left, right = hx0 - GAP_FROM_HEAD - sx0, sx1 - hx1 - GAP_FROM_HEAD
        cy = eye_y if eye_y is not None else (hy0 + hy1) / 2
        span = 0.55 * (sy1 - sy0)
        y0, y1 = max(sy0, cy - span / 2), min(sy1, cy + span / 2)
        r = (sx0, y0, hx0 - GAP_FROM_HEAD, y1) if left >= right else (hx1 + GAP_FROM_HEAD, y0, sx1, y1)
    else:
        return None
    return r if r[2] - r[0] > 160 and r[3] - r[1] > 120 else None


def position(place: str, r: tuple, w: float, h: float, head: tuple | None, eye_y: float | None) -> tuple[float, float]:
    """Top-left of the lockup inside its room: close to the head it belongs to, centred on the face's axis."""
    cx = (head[0] + head[2]) / 2 if head else (r[0] + r[2]) / 2
    x = min(max(cx - w / 2, r[0]), r[2] - w)
    if place == "above_head":
        y = r[3] - h                                    # it hangs just over the hair
    elif place == "chest":
        y = r[1]                                        # it sits just under the chin
    else:
        x = r[2] - w if r[2] <= (head[0] if head else r[2]) + 1 else r[0]
        cy = eye_y if eye_y is not None else (r[1] + r[3]) / 2
        y = min(max(cy - h / 2, r[1]), r[3] - h)
    return x, y


def planned(phrase: dict, ideal: float, g: dict) -> float:
    """The size this many large words plan for: they share the space one word would have had to itself."""
    extra = float((g.get("emphasis") or {}).get("presence", 0.12))
    return ideal / (1 + extra * (len(phrase.get("hero_words") or [1]) - 1))


def fit(phrase: dict, voice: dict, fonts: dict, place: str, r: tuple, ideal: float, g: dict,
        blocked: list[tuple], head: tuple | None, eye_y: float | None, pad_em: float = 0.0) -> dict | None:
    """The largest lockup (hero from `ideal` down to the minimum) that fits the room clear of hands and graphics."""
    sizes = g.get("sizes") or {}
    lo = float(sizes.get("hero_min_px", 96))
    if len(phrase.get("hero_words") or []) > 1:
        lo = min(lo, float(sizes.get("many_min_px", 72)))
    px = ideal
    while px >= lo:
        for arrangement in ("stack", "side", "inline"):
            t = typeset(phrase, voice, fonts, px, r[2] - r[0], g, arrangement, pad_em)
            if t and t["w"] <= r[2] - r[0] and t["h"] <= r[3] - r[1]:
                x, y = position(place, r, t["w"], t["h"], head, eye_y)
                rect = (x, y, x + t["w"], y + t["h"])
                if not any(_hits(rect, b) for b in blocked):
                    return {**t, "rect": tuple(round(v) for v in rect), "place": place}
        px -= 6
    return None


# --- depth: behind the head, and a word split around it ------------------------------------------------------------

def matte_engine(g: dict, repo: Path | None = None) -> str | None:
    """The first person-matte engine whose model is on disk (cutout/setup.py paths), or None."""
    root = repo or find_repo_root()
    have = {"mediapipe": (root / "models" / "mediapipe" / "selfie_multiclass_256x256.tflite").is_file(),
            "rvm": (root / "models" / "rvm" / "rvm_mobilenetv3_fp16.onnx").is_file()}
    return next((e for e in ((g.get("depth") or {}).get("engine") or ["mediapipe", "rvm"]) if have.get(e)), None)


def depth_on(block: dict | None, g: dict, engine: str | None) -> bool:
    """Behind-the-head text: the plan's `speech_design.depth` (true / false), else the grammar's (auto = a model exists)."""
    want = block.get("depth") if isinstance(block, dict) else None
    if want is None or want == "auto":
        want = (g.get("depth") or {}).get("enabled", "auto")
    return want is not False and engine is not None


def person(face: tuple) -> list[tuple]:
    """What the matte keeps in front of behind-text, from the measured face box: the head with its hair, the neck, and
    the shoulders to the frame floor. Tighter than the placement zone (which keeps type a margin off the face): here
    the person really covers the words, so the estimate is the silhouette, not a safety margin."""
    w, h = face[2] - face[0], face[3] - face[1]
    # hair rises ~0.6 of the face box above it and spreads ~0.15 either side (measured against the MediaPipe matte
    # on two-tutorials: 0.45 / 0.1 left the estimate 8-15 points more optimistic than the real matte)
    return [(face[0] - 0.15 * w, face[1] - 0.6 * h, face[2] + 0.15 * w, face[3]),
            (face[0] + 0.15 * w, face[3], face[2] - 0.15 * w, face[3] + 0.35 * h),
            (face[0] - 0.55 * w, face[3] + 0.35 * h, face[2] + 0.55 * w, OUT_H)]


def _inter(a: tuple, b: tuple) -> float:
    return max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


def ink(ln: dict, x0: float, y0: float) -> tuple:
    """The painted part of a line on the frame: its text width and letter band, not the line box's air."""
    lx = x0 + ln["x"] + {"left": 0.0, "right": ln["w"] - ln["width"], "center": (ln["w"] - ln["width"]) / 2}.get(ln["align"], 0.0)
    top = y0 + ln["y"] + ln["px"] * (0.1 if ln.get("hero") else 0.2)
    return (lx, top, lx + ln["width"], top + ln["px"] * (0.78 if ln.get("hero") else 0.72))


def visible(lines: list[dict], x0: float, y0: float, occluders: list[tuple], cell: float = 8.0) -> tuple[float, float]:
    """(share of the hero's ink left visible, the least visible share of any small line) with the person in front.
    Counted on a coarse grid, so silhouettes that overlap (a face measured at several moments, two people) are never
    counted twice."""
    def share(ls: list[dict]) -> float:
        total = hidden = 0
        for ln in ls:
            r = ink(ln, x0, y0)
            ys = [r[1] + cell * (k + 0.5) for k in range(max(int((r[3] - r[1]) // cell), 1))]
            xs = [r[0] + cell * (k + 0.5) for k in range(max(int((r[2] - r[0]) // cell), 1))]
            hit = [o for o in occluders if _inter(r, o) > 0]
            for y in ys:
                row = [o for o in hit if o[1] <= y <= o[3]]
                total += len(xs)
                if row:
                    hidden += sum(1 for x in xs if any(o[0] <= x <= o[2] for o in row))
        return 1.0 - hidden / total if total else 1.0
    small = [share([ln]) for ln in lines if not ln.get("hero")]
    return share([ln for ln in lines if ln.get("hero")]), min(small, default=1.0)


def fit_behind(phrase: dict, voice: dict, fonts: dict, zone: dict, faces: list[tuple], g: dict, pad_em: float = 0.0) -> dict | None:
    """The largest lockup set across the upper frame BEHIND the head: the head cuts into the hero a little (the
    grammar's `target_overlap`, so it reads as depth, not a sticker) and leaves at least `min_visible` of its ink
    readable. Positions are on the full frame."""
    d = g.get("depth") or {}
    lo = float(d.get("hero_min_px", 150))
    min_vis, target = float(d.get("min_visible", 0.78)), float(d.get("target_overlap", 0.16))
    small_vis = float(d.get("small_visible", 0.97))
    occ = [r for f in faces for r in person(f)]          # every face measured while it is said, each its own person
    head = (min(o[0] for o in occ[::3]), min(o[1] for o in occ[::3]), max(o[2] for o in occ[::3]), max(o[3] for o in occ[::3]))
    room_w = zone["x"][1] - zone["x"][0]
    px = float(d.get("hero_max_px", 330))
    cx = (head[0] + head[2]) / 2
    # Only the hero goes behind the head: the band keeps the sentence under it (the reference look, "LOOK THE
    # SAME."); a small word half hidden behind hair is a word lost (still-page review on two-tutorials).
    keep = set(phrase.get("hero_words") or [phrase.get("hero")])
    alone = {**phrase, "words": [r for r in phrase.get("words") or [] if r["id"] in keep]}
    while px >= lo:
        t = typeset(alone, voice, fonts, px, room_w, g, "stack", pad_em)
        if t:
            x0 = min(max(cx - t["w"] / 2, zone["x"][0]), zone["x"][1] - t["w"])
            best = None
            y = float(zone["y"][0])
            while y + t["h"] <= min(head[3], zone["y"][1]):
                hv, sv = visible(t["lines"], x0, y, occ)
                # only the hero may pass behind the head: a small word half hidden is a word lost (still-page review:
                # "interest rate" set under "5%" vanished behind the face)
                if hv >= min_vis and sv >= small_vis:
                    score = abs((1 - hv) - target)
                    if best is None or score < best[0] - 1e-9:
                        best = (score, y, hv)
                y += 12
            if best:
                return {**t, "rect": (round(x0), round(best[1]), round(x0 + t["w"]), round(best[1] + t["h"])),
                        "place": "behind", "visible": round(best[2], 2)}
        px -= 8
    return None


def _graphemes(text: str) -> list[str]:
    """Letters with their combining marks kept on them (a Telugu vowel sign never splits from its consonant)."""
    import unicodedata

    out: list[str] = []
    for ch in text:
        if out and (unicodedata.category(ch).startswith("M") or ch == "\u200d" or out[-1].endswith("\u0c4d")):
            out[-1] += ch
        else:
            out.append(ch)
    return out


def fit_split(phrase: dict, voice: dict, fonts: dict, zone: dict, head: tuple | None, eye_y: float | None,
              ideal: float, g: dict, blocked: list[tuple]) -> dict | None:
    """A drawn-out word split either side of the head at eye level: two halves, each its own graphic, so neither ever
    touches the face. Only a one-word hero whose other words are grammar (a sentence cut in two would not read)."""
    if head is None or len(phrase.get("hero_words") or [phrase.get("hero")]) != 1:
        return None
    if any(r["tier"] == "support" for r in phrase["words"]):
        return None
    hero = next(r for r in phrase["words"] if r["id"] == phrase["hero"])
    face, fb = face_pair(fonts, voice["hero"], hero["text"])
    text = _cased(hero["text"], voice["case"], face)
    gs = _graphemes(text)
    if len(gs) < 3:
        return None
    k = (len(gs) + 1) // 2
    halves = ["".join(gs[:k]), "".join(gs[k:])]
    cy = eye_y if eye_y is not None else (head[1] + head[3]) / 2
    rooms = [(zone["x"][0], head[0] - GAP_FROM_HEAD), (head[2] + GAP_FROM_HEAD, zone["x"][1])]
    lo = float((g.get("split") or {}).get("min_half_px", 96))
    scale = float(face.get("scale") or 1.0)
    lh = line_height(text, True)
    px = ideal
    while px >= lo:
        widths = [text_width(face["file"], hv, px * scale, fb) for hv in halves]
        hgt = px * scale * lh + 2 * PAD
        if all(w + 2 * PAD <= r[1] - r[0] for w, r in zip(widths, rooms)):
            y0 = min(max(cy - hgt / 2, zone["y"][0]), zone["y"][1] - hgt)
            parts = []
            for side, (hv, w, r) in enumerate(zip(halves, widths, rooms)):
                x0 = r[1] - w - 2 * PAD if side == 0 else r[0]           # each half hugs the head it parts around
                rect = (x0, y0, x0 + w + 2 * PAD, y0 + hgt)
                if any(_hits(rect, b) for b in blocked):
                    break
                line = {"role": voice["hero"], "face": face, "fallback": fb, "px": round(px * scale),
                        "align": "right" if side == 0 else "left", "words": [{"id": hero["id"], "text": hv}], "hero": True,
                        "width": w, "lh": lh, "height": px * scale * lh, "x": PAD, "y": PAD, "w": w}
                parts.append({"lines": [line], "w": w + 2 * PAD, "h": hgt, "rect": tuple(round(v) for v in rect),
                              "side": "left" if side == 0 else "right"})
            else:
                return {"parts": parts, "place": "around_head", "lockup": "split", "hero_px": round(px),
                        "rect": (parts[0]["rect"][0], parts[0]["rect"][1], parts[1]["rect"][2], parts[1]["rect"][3])}
        px -= 6
    return None


# --- the plan ---------------------------------------------------------------------------------------------------------

def arcs(phrases: list[dict], g: dict) -> dict[str, tuple[str, float]]:
    """{phrase id: (arc, position)}: where each phrase sits in the edit's shape. In each idea that carries a peak job
    (payoff, turn), its PEAK is the most strongly delivered phrase (ties: the last, where payoffs land); the phrases
    before it in that idea, and up to three before it from earlier ideas, BUILD toward it (position 0..1 rising);
    the two after it are AFTER; everything else is FLAT."""
    rank = {"soft": 0, "even": 1, "loud": 2}
    out: dict[str, tuple[str, float]] = {p["id"]: ("flat", 0.0) for p in phrases}
    peaks: list[int] = []
    k = 0
    while k < len(phrases):
        p = phrases[k]
        j = k
        while j + 1 < len(phrases) and phrases[j + 1].get("node") == p.get("node"):
            j += 1
        if p.get("job") in PEAK_JOBS:
            run = [i for i in range(k, j + 1) if phrases[i].get("hero")]
            if run:
                peaks.append(max(run, key=lambda i: (rank.get(phrases[i].get("delivery") or "even", 1), i)))
        k = j + 1
    for pk in peaks:
        out[phrases[pk]["id"]] = ("peak", 1.0)
        lo = pk
        while (lo - 1 >= 0 and out[phrases[lo - 1]["id"]][0] != "peak" and pk - (lo - 1) <= 6
               and (pk - (lo - 1) <= 3 or phrases[lo - 1].get("node") == phrases[pk].get("node"))):
            lo -= 1
        build = list(range(lo, pk))
        for n, i in enumerate(build):
            if out[phrases[i]["id"]][0] == "flat":
                out[phrases[i]["id"]] = ("build", (n + 1) / (len(build) + 1))
        for i in range(pk + 1, min(pk + 3, len(phrases))):
            if out[phrases[i]["id"]][0] == "flat":
                out[phrases[i]["id"]] = ("after", 0.0)
    return out


def treatment_for(phrase: dict, g: dict, ctx: dict) -> dict:
    """B: the intent (job, feeling, tags, form, arc) picks the candidate treatments, the context (energy, delivery,
    shot, arc) picks among them. The first rule whose `when` and `fits` both match wins."""
    have = {**_facts(phrase, arc=ctx.get("arc"))}
    context = {k: [v] for k, v in ctx.items()}
    for rule in g.get("treatments") or g.get("voices") or []:
        if _matches(rule.get("when") or {}, have) and _matches(rule.get("fits") or {}, context):
            return {"hero": rule.get("hero", "punch"), "small": rule.get("small", "key"), "case": rule.get("case", "as-spoken"),
                    "accent": bool(rule.get("accent")), "slam": bool(rule.get("slam")), "why": rule.get("why", "")}
    return {"hero": "punch", "small": "key", "case": "upper", "accent": False, "slam": False, "why": "default"}


def voice_for(phrase: dict, g: dict, ctx: dict | None = None) -> dict:
    """The treatment for a phrase with no context known (energy mid, delivery as heard, the job's arc)."""
    arc = "peak" if phrase.get("job") in PEAK_JOBS else "flat"
    return treatment_for(phrase, g, {"energy": "mid", "delivery": phrase.get("delivery") or "even", "shot": "medium",
                                     "arc": arc, **(ctx or {})})


def shot_of(face: tuple | None) -> str:
    """close, medium or wide, from the face's height on the 1920 px frame."""
    if face is None:
        return "medium"
    h = (face[3] - face[1]) / OUT_H
    return "close" if h >= 0.26 else "wide" if h < 0.12 else "medium"


def identity(voices: dict[str, dict], g: dict) -> dict[str, str]:
    """D: one type system. At most `max_hero_roles` display roles carry heroes across the reel; a rarer role takes the
    kept role of its own weight (a quiet serif stays quiet, a heavy face stays heavy). {phrase id: why} of remaps."""
    cap = int((g.get("sequence") or {}).get("max_hero_roles", 2))
    count: dict[str, int] = {}
    for v in voices.values():
        count[v["hero"]] = count.get(v["hero"], 0) + 1
    if len(count) <= cap:
        return {}
    keep = sorted(count, key=lambda r: (-count[r], r))[:cap]
    loud = {"punch", "hook"}
    notes = {}
    for pid, v in voices.items():
        if v["hero"] in keep:
            continue
        same = [r for r in keep if (r in loud) == (v["hero"] in loud)]
        new = same[0] if same else keep[0]
        notes[pid] = f"one type system: {v['hero']} becomes {new} (the reel keeps {' and '.join(keep)})"
        v["hero"] = new
    return notes


def design(phrases: dict, fonts: dict, faces_out: list, hands_out: list, platform: dict, others_t: list[tuple],
           layout_spans: list[tuple], times: dict, plan_block: dict | None = None, repo: Path | None = None,
           shots: list[tuple] | None = None, engine: str | None = None, energy: str = "mid",
           cards: list[tuple] | None = None, caps: dict | None = None, caption_mode: str = "",
           art: dict | None = None, cuts: list[float] | None = None) -> dict:
    """{phrases: [decision], inserts: [plan entries], sequence: {...}}. `others_t` = (start, end, rect or None) of
    every other graphic on the output clock (None = a full-frame picture); `layout_spans` = (start, end) of shots in a
    composed layout; `shots` = (start, end, zoom) of every shot; `engine` = the person matte on disk (None: no text
    behind the head); `energy` = the reel's (low, mid, high); `cuts` = output times where the picture changes shot;
    `art` = the reel's art direction (the plan's `style.art`,
    plan/art_direction.py): palette, ink and how words arrive and leave. None draws the plain house style.

    Three passes, so the reel is designed as one composition (creator, 2026-12-20):
      1. intent and identity: each phrase's arc (build, peak, after), its treatment from intent plus context, one type
         system, each kinetic form kept rare, the hero's ideal size escalating toward each peak;
      2. placement: the room each phrase has, with a confidence (words, face, room, review) and a fallback to the band;
      3. the sequence: a budget per 10 s and a rest between designs, the peaks kept first, nothing before a peak
         outsizing it, no two designs running in the same place and arrangement; too few confident designs in the
         whole reel and speech design steps aside (the existing captions and edit run unchanged)."""
    from reels.render.captions_ass import caption_zone

    g = grammar(repo)
    emph_cfg = g.get("emphasis") or {}
    sizes, budgets = g.get("sizes") or {}, g.get("budgets") or {}
    seq_cfg, conf_cfg = g.get("sequence") or {}, g.get("confidence") or {}
    sequenced = not (isinstance(plan_block, dict) and plan_block.get("sequence") is False)
    zone = {"x": list((platform.get("safe_zone") or {}).get("x") or [65, 1015]),
            "y": [int((platform.get("safe_zone") or {}).get("y", [270, 1250])[0]), caption_zone(platform)["y"][1]]}
    hero_max = float(sizes.get("hero_max_px", 230))
    run, out, inserts = int(budgets.get("same_place_run", 2)), [], []
    hold = float(budgets.get("hold_s", 0.35))
    min_win = float(budgets.get("min_window_s", 0.7))
    recent: list[str] = []
    dcfg = g.get("depth") or {}
    deep = depth_on(plan_block, g, engine)
    last_behind = last_sound = -1e9
    reviewed = phrases.get("status") == "reviewed"
    plist = [p for p in phrases.get("phrases") or [] if p["from_word"] in times and p["to_word"] in times]
    arc_of = arcs(plist, g)
    step = _sample_step(faces_out)

    # --- pass 1: intent, treatment, identity, escalation -----------------------------------------------------------
    pre: dict[str, dict] = {}
    kin_count: dict[str, int] = {}
    last_kin = None
    for p in plist:
        if not p.get("hero") or p.get("slip") or p.get("uncertain"):
            continue
        t0, t1 = times[p["from_word"]][0], times[p["to_word"]][1]
        near = (faces_seen(faces_out, t0, t1, cuts) or []) if cuts else [f for t, f in faces_out if t0 - 0.2 <= t <= t1 + 0.2]
        raw = (min(f[0] for f in near), min(f[1] for f in near), max(f[2] for f in near), max(f[3] for f in near)) if near else None
        arc, pos = arc_of[p["id"]]
        ctx = {"energy": energy, "delivery": p.get("delivery") or "even", "shot": shot_of(raw), "arc": arc}
        voice = treatment_for(p, g, ctx)
        if caption_mode == "tenglish":
            if voice["case"] == "as-spoken":
                voice["case"] = "title"    # every word in Tenglish starts uppercase
            voice["small_case"] = "title"  # small support/whisper words start uppercase too
        if art:
            voice["press"] = "press" in (art.get("hero_enters") or [])
            # The hero is the colour of the reel (every reference does this); a build-up and a soft line keep the plain
            # light ink so the line they lead to is the one that changes. The special ink is for that line and the hook.
            top = voice["accent"] or arc == "peak" or p.get("job") == "hook"
            voice["accent"] = voice["accent"] or (arc != "build" and p.get("feeling") not in ("tenderness", "calm"))
            voice["ink"] = _ink(art, voice, fonts, p) if top else "solid"
        kinetic, k_why = kinetic_for(p, g)
        if kinetic in ("echo", "shake") and p.get("emphasis") in ("several", "line"):
            kinetic, k_why = None, ""                     # one word may echo or shake; a whole line of them is noise
        if kinetic and (kin_count.get(kinetic, 0) >= int(seq_cfg.get("kinetic_each", 2)) or kinetic == last_kin):
            kinetic, k_why = None, ""                     # special stays special: the hero simply arrives
        if kinetic:
            kin_count[kinetic] = kin_count.get(kinetic, 0) + 1
        last_kin = kinetic
        esc = seq_cfg.get("escalate") or {}
        if arc == "peak":
            share = 1.0
        elif arc == "build":
            share = float(esc.get("build_from", 0.72)) + (float(esc.get("build_to", 0.92)) - float(esc.get("build_from", 0.72))) * pos
        elif arc == "after":
            share = float(esc.get("after", 0.7))
        else:
            share = JOB_SIZE.get(p.get("job") or "", 0.78)
        pre[p["id"]] = {"ctx": ctx, "voice": voice, "kinetic": kinetic, "k_why": k_why, "ideal": min(hero_max * share, (caps or {}).get(p["id"], 1e9)),
                        "arc": arc, "near": near, "raw": raw}
    remapped = identity({pid: v["voice"] for pid, v in pre.items()}, g)

    # --- pass 2: placement, with a confidence -----------------------------------------------------------------------
    cands: list[dict] = []
    for p in plist:
        a, b = p["from_word"], p["to_word"]
        t0, t1 = times[a][0], times[b][1]
        tail = min(hold, max((p.get("pause_after") or 0) - 0.05, 0.0))
        dec = {"phrase": p["id"], "from_word": a, "to_word": b, "text": p.get("text", ""),
               "emphasis": p.get("emphasis") or ("hero" if p.get("hero") else "none"), "arc": arc_of[p["id"]][0]}

        def band(why: str) -> None:
            dec.update({"place": "band", "why": why})
            out.append(dec)

        if not p.get("hero"):
            band("no word in it earns emphasis: the caption band carries it")
            continue
        if p.get("slip"):
            band("a corrected slip: never set large")
            continue
        if p.get("uncertain"):
            band("a word the transcript is unsure of: set large it would be a large mistake")
            continue
        if t1 + tail - t0 < min_win:
            band(f"on screen {t1 + tail - t0:.2f} s: too quick to read as a design")
            continue
        if any(s < t1 and t0 < e and rect is None for s, e, rect in others_t):
            band("a full-frame picture holds this moment")
            continue
        if any(s < t1 and t0 < e for s, e in layout_spans):
            band("the shot is in a composed layout: its graphic owns the free space")
            continue
        pp = pre[p["id"]]
        voice, kinetic, k_why, ideal, near, raw_face = pp["voice"], pp["kinetic"], pp["k_why"], pp["ideal"], pp["near"], pp["raw"]
        pad_em = float(g.get("chip_pad_em", 0.22)) if kinetic == "chip" else _ink_pad(voice)
        head = head_box(near)
        card = next((r for s, e, r in cards or [] if s < t1 and t0 < e), None)
        if not near and faces_out and card is None:
            # The reel has a person, but no face was measured while this phrase is said (turned away, cut off by the
            # frame edge): a missing measurement is not free space (still-page review: type landed on a forehead).
            band("no face measured while it is said: not set large where a person may be")
            continue
        if card is not None:
            # A framed card is the picture: type lives on the ground around it, never on the film (2026-12-21, Nani)
            head = card if head is None else (min(head[0], card[0]), min(head[1], card[1]),
                                              max(head[2], card[2]), max(head[3], card[3]))
        eye_y = (sum((f[1] + f[3]) / 2 for f in near) / len(near) - 0.1 * (near[0][3] - near[0][1])) if near else None
        # a gesturing hand is part of the delivery: type never covers it (a resting hand may sit under small words)
        blocked = [h for t, h, *rest in hands_out if t0 - 0.2 <= t <= t1 + 0.2 and (not rest or rest[0])]
        blocked += [rect for s, e, rect in others_t if rect is not None and s < t1 + tail and t0 < e]
        order = places_for(p, g)
        # the rule gives a preference, not a ban: the other open places are tried after it, before the band
        order += [x for x in ("above_head", "chest", "beside_face") if x not in order]
        tired = recent[-1] if len(recent) >= run and len(set(recent[-run:])) == 1 else None
        if card is not None:
            tired = None    # a framed reel has one stage, under the card: the lockup's shape changes, not its place
        if tired:                                         # never three running in one place: the position moves
            order = [x for x in order if x != tired]
        shot = next(((s0, s1, z) for s0, s1, z in shots or [] if s0 - 1e-6 <= t0 and t1 <= s1 + 1e-6), None)
        span = t1 + tail - t0
        win = dcfg.get("window_s") or [1.0, 6.0]
        can_behind = (deep and raw_face is not None and shot is not None and shot[2] <= float(dcfg.get("max_zoom", 1.05))
                      and win[0] + 0.02 <= (t1 - t0) + min(0.3, t0) + min(0.35, max(shot[1] - t1, 0.0)) and span <= win[1] and t0 - last_behind >= float(dcfg.get("every_s", 8.0))
                      and not any(s < t1 + max(tail, 0.35) and t0 < e for s, e, _ in others_t)
                      )
        strong = pp["arc"] == "peak" or p.get("job") == "hook"

        def placed(q: dict) -> dict | None:
            """The best place for the phrase with these words large."""
            # a whole line, or many large words, behind a head loses words to the hair
            deep_ok = can_behind and q.get("emphasis") not in ("line", "several")
            got_best, size = None, planned(q, ideal, g)
            if "around_head" in order and set((g.get("split") or {}).get("forms") or []) & set(q.get("form") or []):
                got_best = fit_split(q, voice, fonts, zone, head, eye_y, ideal, g, blocked)
            if got_best is None and deep_ok and strong:
                got_best = fit_behind(q, voice, fonts, zone, near, g, pad_em)
            for place in ([] if got_best else order):
                r = room(place, head, eye_y, zone)
                if r is None:
                    continue
                got = fit(q, voice, fonts, place, r, size, g, blocked, head, eye_y, pad_em)
                if got and got["hero_px"] >= ACCEPT * size:
                    return got
                if got and (got_best is None or got["hero_px"] > got_best["hero_px"]):
                    got_best = got
            if got_best is None and deep_ok and dcfg.get("rescue", True) and q.get("job") not in ("setup", "aside"):
                got_best = fit_behind(q, voice, fonts, zone, near, g, pad_em)      # a close-up with no room off the face
            return got_best

        # Balance: as many large words as the moment asked for, while they are still large. When they crowd each other
        # under `room_share` of the planned size, the weakest one steps down and the rest grow back.
        share = 0.0 if reviewed else float(emph_cfg.get("room_share", 0.6))
        gain = float(emph_cfg.get("room_gain", 1.25))      # fewer words must earn it with a clearly larger size
        best, asked, q = None, len(p.get("hero_words") or [1]), p
        while q is not None:
            got = placed(q)
            if got and (best is None or got["hero_px"] >= gain * best["hero_px"]):
                best, p = got, q
            if best and best["hero_px"] >= share * planned(p, ideal, g):
                break
            q = PH.step_down(q)
        large = len(p.get("hero_words") or [1])
        dec["emphasis"] = p.get("emphasis") or "hero"
        dec["large"] = [r["text"] for r in p["words"] if r["id"] in (p.get("hero_words") or [p["hero"]])]
        if best is None:
            band(f"only {tired.replace('_', ' ')} is free and the last {run} phrases sat there: the band takes this one so "
                 "the position keeps moving" if tired and fit(p, voice, fonts, tired, room(tired, head, eye_y, zone) or (0, 0, 0, 0),
                                                          ideal, g, blocked, head, eye_y)
                 else "no free place holds the hero at a readable size (face, hands or a graphic in the way)")
            continue
        conf, conf_why = confidence(p, best, planned(p, ideal, g), near, t0, t1, step, reviewed, conf_cfg, bool(faces_out) and card is None)
        if conf < float(conf_cfg.get("min", 0.55)):
            band(f"not sure enough to design ({conf:.2f}: {conf_why}): the existing captions carry it")
            continue
        recent.append(best["place"])
        iid = f"say-{p['id']}"
        x0, y0, x1, y1 = best["rect"]
        w, h = (x1 - x0) // 2 * 2, (y1 - y0) // 2 * 2
        where = {"behind": f"behind the head ({round(100 * best.get('visible', 0))}% of the hero stays visible)",
                 "around_head": "split around the head"}.get(best["place"], f"{best['place'].replace('_', ' ')} is free")
        dec.update({"place": best["place"], "lockup": best["lockup"], "hero_px": best["hero_px"], "confidence": conf,
                    "voice": {k: voice[k] for k in ("hero", "small", "case", "accent")}, "rect": [x0, y0, x0 + w, y0 + h],
                    "insert": iid, "context": pp["ctx"],
                    "why": f"{voice['why']}; {where} ({best['lockup']}, hero {best['hero_px']} px)"
                           + (f"; {large} words large" if large > 1 else "")
                           + (f" ({asked} would have crowded the room)" if large < asked else "")})
        if p["id"] in remapped:
            dec["why"] += f"; {remapped[p['id']]}"
        if best["place"] == "around_head":
            kinetic, k_why = "spread", "a drawn-out word parts around the head"
        if kinetic:
            dec.update({"kinetic": kinetic, "why": dec["why"] + f"; {k_why}"})
        kind = sound_for(p, kinetic, best["place"], g)
        hero_t = times.get(p["hero"], (t0, t1))[0]
        if kind and hero_t - last_sound >= float((g.get("sound") or {}).get("gap_s", 4.0)):
            last_sound = hero_t
            dec["sound"] = kind
        out.append(dec)
        made: list[dict] = []
        if best["place"] == "behind":
            last_behind = t0
            made.append(_behind_entry(iid, p, best, voice, tail, engine, span, float(dcfg.get("drift", 1.04)), t0))
        elif best["place"] == "around_head":
            for part in best["parts"]:
                px0, py0, px1, py1 = part["rect"]
                pw, ph = (px1 - px0) // 2 * 2, (py1 - py0) // 2 * 2
                e = _entry(f"{iid}-{part['side'][0]}", p, {**best, **part, "lockup": "split"}, voice, pw, ph, tail)
                e["data"]["split"] = part["side"]
                made.append(e)
        else:
            made.append(_entry(iid, p, best, voice, w, h, tail))
        if best["place"] == "behind" and voice.get("ink") == "label":
            voice["ink"] = "solid"                         # a head covers letters and they still read; it breaks a bar
        for e in made:
            if kinetic and kinetic != "spread":
                e["data"]["kinetic"] = kinetic
            if art:
                e["data"].update(_paint(art, voice, wall=card is None and best["place"] in WALL_PLACES))
        if dec.get("sound"):                                     # one sound per phrase, on the hero's word
            made[0]["data"]["sound"] = {"at": p["hero"], "kind": dec["sound"]}
        cands.append({"dec": dec, "entries": made, "t0": t0, "t1": t1 + tail, "node": p.get("node"), "p": p,
                      "value": _value(p, pp["arc"], seq_cfg) * conf})

    # --- pass 3: the sequence ---------------------------------------------------------------------------------------
    kept = compose(cands, seq_cfg, energy, float(emph_cfg.get("presence", 0.12))) if sequenced else cands
    note = None
    # C counts CONFIDENT designs (every candidate passed the confidence floor), not the ones the sequence keeps: on a
    # short calm reel the pace budget keeps one design in 10 s, and counting after it made speech design step aside on
    # every such reel (2026-12-21, the Nani clip: four confident lockups, one kept, then none at all).
    # A short clip has few phrases to be sure of: it needs one, not the full count (2026-12-24: a five-phrase film clip
    # lost every line of type because its card left room for one design).
    need = min(int(conf_cfg.get("min_designs", 2)), max(1, -(-len(plist) // int(conf_cfg.get("phrases_per_design", 6)))))
    if sequenced and cands and len(cands) < need:
        note = (f"only {len(cands)} confident design(s) in the whole reel (needs {need}): "
                "speech design steps aside and the existing captions and edit run unchanged")
        kept = []
    keep_ids = {id(c) for c in kept}
    for c in cands:
        if id(c) not in keep_ids:
            d = c["dec"]
            why = note or c.get("dropped") or "the sequence rests here"
            for k in ("lockup", "hero_px", "voice", "rect", "insert", "kinetic", "sound", "confidence", "context", "large"):
                d.pop(k, None)
            d.update({"place": "band", "why": why, **({"peak_px": c["peak_px"]} if c.get("peak_px") else {})})
    travel(sorted(kept, key=lambda c: c["t0"]), g, energy)
    for c in sorted(kept, key=lambda c: c["t0"]):
        inserts += c["entries"]
    if art:
        _arrivals(sorted(kept, key=lambda c: c["t0"]), art)
    # Quiet lines need trustworthy words, not a large design beside them: with no room for a hero anywhere the reel is
    # still set, line by line, in its own type (it used to fall all the way back to plain captions).
    if not note:
        # behind-the-head type needs its full second: the line that follows is set clear of it, not on top of it
        held = [(c["t0"], max(c["t1"], c["t0"] + 1.05), set_rect(e)) for c in kept for e in c["entries"] if e.get("mode") == "behind"]
        inserts += quiet_lines(out, {p["id"]: p for p in plist}, pre, kept, fonts, zone, platform, times, g, hold,
                               faces_out=faces_out, hands_out=hands_out, others_t=others_t + held, cards=cards,
                               caption_mode=caption_mode, art=art, cuts=cuts, reviewed=reviewed)
    settle(inserts, out, times, faces_out, others_t, shots, budgets)
    designed = [c["dec"] for c in kept]
    return {"phrases": out, "inserts": inserts,
            "sequence": {"energy": energy, "designed": len(designed), "candidates": len(cands),
                         "stood_aside": note, "peaks": [d["phrase"] for d in designed if d.get("arc") == "peak"]}}


PEAK_JOBS = ("payoff", "turn")


def _sample_step(faces_out: list) -> float:
    ts = sorted({round(t, 3) for t, _ in faces_out})
    if len(ts) < 2:
        return 0.5
    gaps = sorted(b - a for a, b in zip(ts, ts[1:]) if b > a)
    return max(gaps[len(gaps) // 2], 0.04)


def confidence(p: dict, best: dict, ideal: float, near: list, t0: float, t1: float, step: float, reviewed: bool,
               cfg: dict, has_faces: bool) -> tuple[float, str]:
    """C: (confidence 0..1, the weakest reason). The lowest of: the transcript's confidence in its words, the share of
    the phrase a face was measured over (when the reel has a person), the room the fit had (hero size against ideal);
    times a little less when Claude has not reviewed the Phrase Map."""
    parts = {"the words": float(p["conf"]) if p.get("conf") is not None else 1.0,
             "the room": min(1.0, best["hero_px"] / max(ACCEPT * ideal, 1.0))}
    if has_faces and near is not None:
        expected = max((t1 - t0) / step, 1.0)
        parts["the face"] = min(1.0, len(near) / expected)
    weakest = min(parts, key=parts.get)
    value = parts[weakest] * (1.0 if reviewed else float(cfg.get("draft_factor", 0.92)))
    return round(value, 2), f"weakest is {weakest} at {parts[weakest]:.2f}" + ("" if reviewed else ", Phrase Map not reviewed")


def _value(p: dict, arc: str, cfg: dict) -> float:
    v = cfg.get("value") or {}
    if p.get("job") == "hook":
        return float(v.get("hook", 2.5))
    return float(v.get(arc, 1.0))


def compose(cands: list[dict], cfg: dict, energy: str, extra: float = 0.12) -> list[dict]:
    """D: which designs run. The most valuable first (peaks, the hook), each kept only if the sequence still breathes:
    at most `per_10s` designs in any 10 s, `rest_s` of band captions between two, nothing before a peak in its idea
    larger than that peak, and never two running in the same place and arrangement."""
    cap = int((cfg.get("per_10s") or {}).get(energy, 2))
    rest = float(cfg.get("rest_s", 0.6))
    kept: list[dict] = []
    for c in sorted(cands, key=lambda c: (-c["value"], c["t0"])):
        if any(not (c["t0"] >= k["t1"] + rest or k["t0"] >= c["t1"] + rest) for k in kept):
            c["dropped"] = f"the sequence rests here: under {rest:g} s from the next design, the eye needs a breath"
            continue
        starts = sorted([k["t0"] for k in kept] + [c["t0"]])
        if any(sum(1 for s in starts if a <= s < a + 10.0) > cap for a in starts):
            c["dropped"] = f"the sequence rests here: {cap} design(s) in 10 s is this reel's pace ({energy} energy)"
            continue
        kept.append(c)
    # escalation: a build never outsizes the peak it builds to
    peaks = [k for k in kept if k["dec"].get("arc") == "peak"]
    for k in list(kept):
        if k["dec"].get("arc") != "build":
            continue
        pk = next((q for q in sorted(peaks, key=lambda q: q["t0"]) if q["t0"] > k["t0"]), None)
        # more large words weigh more than one at the same size, so a peak of several is not outsized by a single word
        ks, ps = 1 + extra * (len(k["dec"].get("large") or [1]) - 1), 1 + extra * (len(pk["dec"].get("large") or [1]) - 1) if pk else 1
        if pk and k["dec"]["hero_px"] * ks > pk["dec"]["hero_px"] * ps * (1 + float(cfg.get("escalate_tolerance", 0.0))):
            k["dropped"] = (f"it would outsize the peak it builds to ({k['dec']['hero_px']} px over "
                            f"{pk['dec']['hero_px']} px): the build stays in the band")
            k["peak_px"] = int(pk["dec"]["hero_px"] * ps / ks)
            kept.remove(k)
    # contrast: two designs running never share both place and arrangement
    kept.sort(key=lambda c: c["t0"])
    k = 1
    while k < len(kept):
        a, b = kept[k - 1]["dec"], kept[k]["dec"]
        if a["place"] == b["place"] and a.get("lockup") == b.get("lockup"):
            lose = kept[k] if kept[k]["value"] <= kept[k - 1]["value"] else kept[k - 1]
            lose["dropped"] = f"the design before it sat the same way ({a['place'].replace('_', ' ')}, {a.get('lockup')}): contrast"
            kept.remove(lose)
            continue
        k += 1
    return kept


def travel(kept: list[dict], g: dict, energy: str) -> None:
    """How a kept lockup moves once it is placed (grammar `travel`), written on its entries in time order:
    - a lockup anchored to the head (beside the face, above it, split around it) rides the head (`follow: face`,
      plan/inserts.follow_track), so it never floats off when the speaker leans;
    - any other one may arrive or drift along a path (`move`, library/creative/motion_moves.yaml) when a `paths` rule
      matches its intent, at most one path every `path_gap_s`: a path on every line is noise.
    Text behind the head never moves (its matte is cut frame by frame), and a kinetic hero keeps its own motion."""
    cfg = g.get("travel") or {}
    if cfg.get("enabled") is False:
        return
    anchored = set(cfg.get("follow_places") or [])
    gap = float(cfg.get("path_gap_s", 8.0))
    last_path = -1e9
    for c in kept:
        d, p = c["dec"], c.get("p") or {}
        if d.get("place") == "behind":
            continue
        if d.get("place") in anchored:
            for e in c["entries"]:
                e["follow"] = "face"
            d["travel"] = "follows the face"
            continue
        if d.get("kinetic") or c["t0"] - last_path < gap:
            continue
        have = _facts(p, arc=d.get("arc"), energy=energy, place=d.get("place"))
        rule = next((r for r in cfg.get("paths") or [] if _matches(r.get("when") or {}, have)), None)
        if rule and rule.get("move"):
            for e in c["entries"]:
                e["move"] = str(rule["move"])
            d["travel"] = f"{rule['move']}: {rule.get('why', '')}".rstrip(": ")
            d["why"] = d.get("why", "") + f"; arrives on a path ({rule['move']})"
            last_path = c["t0"]


SAME_SHOT_S = 1.5                # a face reading speaks for its own shot this far either side, never for another shot


def faces_seen(faces_out: list, t0: float, t1: float, cuts: list[float] | None = None) -> list | None:
    """The faces that matter to a line on screen from t0 to t1, or None when part of it plays over a shot in which no face
    was measured. A reading from the next shot says nothing about this one, neither where the person is (a line landed on a
    cheek, still-page review 2026-12-24) nor that the place is taken."""
    edges = [t0] + [c for c in cuts or [] if t0 < c < t1] + [t1]
    got = []
    for a, b in zip(edges, edges[1:]):
        lo = max([c for c in cuts or [] if c <= a + 1e-6], default=float("-inf"))
        hi = min([c for c in cuts or [] if c >= b - 1e-6], default=float("inf"))
        mine = [(t, f) for t, f in faces_out or [] if lo - 0.02 <= t <= hi + 0.02]
        near = [f for t, f in mine if a - 0.2 <= t <= b + 0.2]
        if not near:
            dist = min((max(a - t, t - b) for t, _ in mine), default=9.0)
            near = [f for t, f in mine if max(a - t, t - b) <= dist + 0.2] if dist <= SAME_SHOT_S else []
        if not near and b - a > 0.1:
            return None
        got += near
    return got


QUIET_KEEP = ("not sure enough", "a corrected slip", "unsure of", "a full-frame picture", "composed layout")


def quiet_lines(out: list[dict], by_id: dict, pre: dict, kept: list[dict], fonts: dict, zone: dict, platform: dict,
                times: dict, g: dict, hold: float, faces_out: list | None = None, hands_out: list | None = None,
                others_t: list[tuple] | None = None, cards: list[tuple] | None = None,
                caption_mode: str = "", art: dict | None = None, cuts: list[float] | None = None,
                reviewed: bool = False) -> list[dict]:
    """Every phrase the sequence rests on is still SET, not subtitled (creator, 2026-12-21: "Speech -> Meaning, Emotion,
    Rhythm & Emphasis -> Editorial decisions -> Captions + visual storytelling", never a plain subtitle track under a few
    designs). A resting phrase becomes a quiet line in the caption band: one line, its hero in the reel's hero face at
    the grammar's `quiet` size, the rest small, no accent, no slam: the hierarchy holds while the eye rests. When a face
    or gesturing hand sits in the caption band, the quiet line moves below or above the head inside `zone`, or yields
    to the ASS band if no spot is free (never triggers InsertsOnFaces). The ASS band keeps only what must not be set:
    words the transcript is unsure of, a corrected slip, a moment another picture owns, and a reel speech design stood
    aside from."""
    from reels.plan.inserts import face_zone
    from reels.render.captions_ass import caption_zone

    cfg = g.get("quiet") or {}
    if cfg.get("enabled") is False:
        return []
    band = caption_zone(platform)
    y0, y1 = float(band.get("band_top", zone["y"][1] - 130)), float(zone["y"][1])
    x0, x1 = float(zone["x"][0]), float(zone["x"][1])
    spans = [(c["t0"], c["t1"]) for c in kept]
    made = []
    for d in out:
        p = by_id.get(d["phrase"])
        if d.get("place") != "band" or not p or any(k in d.get("why", "") for k in QUIET_KEEP):
            continue
        if p.get("uncertain") or p.get("slip") or not (p.get("words") or []):
            continue                                       # unsure/slipped words stay in the ASS worst-case fallback
        if any(not str(r.get("text", "")).strip() for r in p.get("words") or []):
            continue                                       # a word that is heard, not read (`captions: false`)
        t0, t1 = times[p["from_word"]][0], times[p["to_word"]][1]
        if any(a < t1 and t0 < b for a, b in spans):
            continue
        tail = min(hold, max((p.get("pause_after") or 0) - 0.05, 0.0))
        near_faces = faces_seen(faces_out, t0, t1 + tail, cuts)
        card = next((r for s, e, r in cards or [] if s < t1 + tail and t0 < e), None)
        if faces_out and card is None and not near_faces:
            continue                                       # missing face reading on a person reel: stay in ASS band
        near_faces = near_faces or []
        head = head_box(near_faces)
        if card is not None:
            head = card if head is None else (min(head[0], card[0]), min(head[1], card[1]),
                                              max(head[2], card[2]), max(head[3], card[3]))
        obstacles = [face_zone(f) for f in near_faces]
        if card is not None:
            obstacles.append(card)
        obstacles += [h_box for t, h_box, *rest in hands_out or []
                      if t0 - 0.2 <= t <= t1 + tail + 0.2 and (not rest or rest[0])]
        obstacles += [rect for s, e, rect in others_t or [] if rect is not None and s < t1 + tail and t0 < e]

        has_hero = bool(p.get("hero"))
        base = (pre.get(p["id"]) or {}).get("voice") or {"hero": "key", "small": "body", "case": "as-spoken"}
        case = "title" if (caption_mode == "tenglish" and base.get("case", "as-spoken") == "as-spoken") else base.get("case", "as-spoken")
        if has_hero:
            voice = {**base, "case": case, **({"small_case": "title"} if caption_mode == "tenglish" else {}),
                     "accent": False, "slam": False}
            q = {**p, "form": [f for f in p.get("form") or [] if f != "drawn_out"]}      # a quiet line never spreads
            start_px, min_px = float(cfg.get("hero_px", 96)), float(cfg.get("min_px", 64))
        else:
            # Confident phrase with no hero: set uniformly in the reel's quiet voice instead of dropping to ASS pills
            voice = {**base, "hero": base.get("small", "body"), "case": case,
                     **({"small_case": "title"} if caption_mode == "tenglish" else {}),
                     "accent": False, "slam": False}
            q = {**p, "hero": p["words"][-1]["id"], "emphasis": "line",
                 "form": [f for f in p.get("form") or [] if f != "drawn_out"]}
            start_px, min_px = float(cfg.get("plain_px", 56)), float(cfg.get("plain_min_px", 44))
        def spot(w: int, h: int) -> tuple[int, int] | None:
            """The free place nearest the band: its middle first, then up and down the column in small steps, then beside
            what blocks the middle. A busy speaker leaves room somewhere; three fixed heights rarely found it."""
            home = round(min(y1 - h, (y0 + y1 - h) / 2))
            top = max(float(zone["y"][0]), y0 - float(cfg.get("reach_px", 260)))
            ys = [home] + [y for k in range(1, 40) for y in (home + 16 * k, home - 16 * k) if top <= y and y + h <= y1]
            if head is not None:                           # under the chin, else over the hair
                ys += [round(head[3] + GAP_FROM_HEAD), round(head[1] - GAP_FROM_HEAD - h)]
            for rx in (round((x0 + x1 - w) / 2), round(x0), round(x1 - w)):
                for cy in ys:
                    if (zone["y"][0] <= cy and cy + h <= y1
                            and not any(_hits((rx, cy, rx + w, cy + h), ob) for ob in obstacles)):
                        return rx, cy
            return None

        def line_of(phrase: dict) -> tuple[dict, tuple] | None:
            px = start_px
            while px >= min_px:
                for arrangement in ("side", "inline", "stack"):
                    t = typeset(phrase, voice, fonts, px, x1 - x0, g, arrangement)
                    if t and t["w"] <= x1 - x0 and t["h"] <= (y1 - y0) * float(cfg.get("grow", 1.6)):
                        xy = spot(int(t["w"]) // 2 * 2, int(t["h"]) // 2 * 2)
                        if xy is not None:                 # no room at this size: a smaller line may still have some
                            return t, xy
                px -= 4
            return None

        # the same balance as a large design: words step down while they cost the line its size
        gain = float((g.get("emphasis") or {}).get("room_gain", 1.25))
        got, at_xy, trial = None, None, q
        while trial is not None:
            found = line_of(trial)
            if found and (got is None or found[0]["hero_px"] >= gain * got["hero_px"]):
                (got, at_xy), q = found, trial
            if got and (reviewed or not has_hero or got["hero_px"] >= float(cfg.get("room_share", 0.7)) * planned(q, start_px, g)):
                break
            trial = PH.step_down(trial) if has_hero else None
        if got is None:
            continue                                       # face, hands or a graphic leave no room: the ASS band carries it
        w, h = int(got["w"]) // 2 * 2, int(got["h"]) // 2 * 2
        rx, ry = at_xy
        e = _entry(f"say-{p['id']}", q, {**got, "rect": (rx, ry, rx + w, ry + h), "place": "band"}, voice, w, h, tail)
        e["purpose"] = "focus"
        e["data"]["quiet"] = True
        if art:
            e["data"].update(_paint(art, voice, wall=False), enter=art.get("word_enter"))
        e["reason"] = f"Speech design: '{p.get('text', '')}' set as a quiet line while the sequence rests"
        made.append(e)
        moved = "" if ry == round(min(y1 - h, (y0 + y1 - h) / 2)) and rx == round((x0 + x1 - w) / 2) else " (moved clear of face/hands)"
        d.update({"lockup": got["lockup"], "hero_px": got["hero_px"], "insert": e["id"], "quiet": True,
                  "emphasis": q.get("emphasis") if has_hero else "none",
                  "large": [r["text"] for r in q["words"] if has_hero and r["id"] in (q.get("hero_words") or [q.get("hero")])],
                  "why": d["why"] + f"; set as a quiet line in the band{moved} (hero in the reel's face, the rest small)"})
    return made


def _ink(art: dict, voice: dict, fonts: dict, p: dict) -> str:
    from reels.plan.art_direction import ink_for

    text = next((r["text"] for r in p["words"] if r["id"] == p.get("hero")), "a")
    ink = ink_for(art, voice, face_for(fonts, voice["hero"], text))
    # Indic lines stand tall for their vowel signs: a bar that high is a slab, not a label.
    return "solid" if ink == "label" and any("\u0900" <= ch <= "\u0d7f" for ch in text) else ink


def _ink_pad(voice: dict) -> float:
    """Side padding (em) the hero's ink adds to its width: a label is a bar wider than its word."""
    from reels.plan.art_direction import option

    return float((option("inks", voice.get("ink")) or {}).get("pad_em", 0.0)) if voice.get("accent") else 0.0


def _paint(art: dict, voice: dict, wall: bool) -> dict:
    """The colours, ink and motion a lockup is drawn with, written into its data so the page (and the fingerprint that
    says a file is stale) follow the plan. On a bright wall the type turns dark instead of leaning on a shadow."""
    pal = art.get("palette") or {}
    dark = bool(art.get("light_wall")) and wall
    accent, text = pal.get("accent", "#FFD400"), pal.get("light", "#FFFFFF")
    ink = voice.get("ink", "solid")
    if dark:
        accent, text = pal.get("deep", accent), pal.get("ink", "#0B0B0C")
        ink = "solid" if ink == "glow" else ink
    return {"ink": ink, "word_enter": art.get("word_enter"), "exit": art.get("exit"),
            "colours": {"text": text, "accent": accent, "deep": pal.get("deep", accent),
                        "on_accent": pal.get("on_deep" if dark else "on_accent", "#0B0B0C")},
            **({"dark_type": True} if dark else {})}


def _arrivals(kept: list[dict], art: dict) -> None:
    """How each design's hero arrives: nearest to what THIS phrase feels, never the same way twice running when another
    entrance suits it nearly as well (plan/art_direction.for_phrase)."""
    from reels.plan.art_direction import for_phrase, option

    last = None
    for c in kept:
        p, d = c["p"], c["dec"]
        hero = " ".join(r["text"] for r in p["words"] if r["id"] in (p.get("hero_words") or [p.get("hero")]))
        a = art if not d.get("kinetic") else {**art, "hero_enters": [i for i in art.get("hero_enters") or []
                                                                    if (option("enters", i) or {}).get("by") != "letter"]}
        last, _ = for_phrase(a, p, d.get("arc") or "flat", hero, last)
        for e in c["entries"]:
            e["data"]["enter"] = last
        d["enter"] = last
        d["why"] += f"; {(option('enters', last) or {}).get('says', last)}"


def set_rect(e: dict) -> tuple:
    """(x0, y0, x1, y1) of a lockup's letters on the output frame."""
    if e.get("mode") == "behind":                       # drawn on the whole frame: what counts is where its letters are
        ls = e["data"]["lines"]
        return (min(ln["x"] for ln in ls), min(ln["y"] for ln in ls), max(ln["x"] + ln["w"] for ln in ls),
                max(ln["y"] + ln["px"] * ln["lh"] for ln in ls))
    w, h = e["data"]["size"]
    x, y = e["x"] * OUT_W - w / 2, e["y"] * OUT_H - h / 2
    return (x, y, x + w, y + h)


def _leaving(data: dict) -> float:
    """Seconds of the window the exit takes: a line that is dissolving is no longer being read."""
    from reels.plan.art_direction import option
    from reels.render.lockup_html import QUIET_OUT_S

    out = float((option("exits", data.get("exit")) or {}).get("ms", 0)) / 1000 if data.get("exit") else 0.0
    return min(out, QUIET_OUT_S) if data.get("quiet") else out


def settle(entries: list[dict], out: list[dict], times: dict, faces_out: list, others_t: list[tuple],
           shots: list[tuple] | None, budgets: dict) -> None:
    """Every set phrase is complete on screen long enough to be read (2026-12-24: "GANG LEADER" was whole for 3 frames).

    A lockup used to leave with the pause after it, and continuous speech has none. Now it holds over the start of the
    next phrase, as an editor would, until something needs its place: a lockup that would touch it, words only the plain
    captions carry, another graphic, a face moving in, the end of the shot for type behind the head. What the hold cannot
    give, the reveal does: its later words arrive a little early (`ahead_ms`, bounded, never before the first word)."""
    cfg = {"complete_s": 0.75, "quiet_complete_s": 0.45, "hold_s": 0.35, "overlap_s": 0.35, "ahead_max_s": 0.25, **budgets}

    set_ids = {e["id"] for e in entries} | {e["id"].rsplit("-", 1)[0] for e in entries}
    plain_starts = [times[d["from_word"]][0] for d in out if d.get("from_word") in times and d.get("insert") not in set_ids]
    for e in entries:
        t0, t1 = times[e["from_word"]][0], times[e["to_word"]][1]
        on = [times[w][0] for ln in e["data"]["lines"] for wd in ln["words"] for w in [wd["at"]] if w in times]
        last = max(on, default=t0)
        r = set_rect(e)
        limit = t1 + 0.9
        for o in entries:
            if o is e or o["from_word"] == e["from_word"]:
                continue
            s = times[o["from_word"]][0] - o.get("video_in_ms", 0) / 1000
            if s >= t0 + 0.05:
                limit = min(limit, s if _hits(r, set_rect(o)) else s + float(cfg["overlap_s"]))
        if e.get("mode") != "behind":                       # the captions run on under a word behind the head
            limit = min([limit] + [s for s in plain_starts if s > t0 + 0.05])
        limit = min([limit] + [s for s, _, q in others_t if s > t0 + 0.05 and (q is None or _hits(r, q))])
        if e.get("mode") == "behind":
            limit = min([limit] + [s1 for s0, s1, _ in shots or [] if s0 - 1e-6 <= t0 < s1])
        else:
            z = [(t, head_box([f])) for t, f in faces_out if t1 < t <= limit + 0.1]
            limit = min([limit] + [t - 0.1 for t, h in z if _hits(r, h)])
        need = float(cfg["quiet_complete_s" if e["data"].get("quiet") else "complete_s"]) + _leaving(e["data"])
        room_s = max(limit - t1, 0.0)
        tail = min(max(float(cfg["hold_s"]), last + need - t1), room_s, 0.9)
        if e.get("mode") == "behind":                       # BEHIND_S: never longer than its matte may run
            tail = min(max(tail, min(1.02 - (t1 - t0) - e.get("video_in_ms", 0) / 1000, room_s)), max(6.0 - (t1 - t0), 0.0))
        e["video_out_ms"] = int(tail * 1000)
        short = last + need - (t1 + tail)
        if short > 0.03 and len(on) > 1:
            e["data"]["ahead_ms"] = int(min(short, float(cfg["ahead_max_s"])) * 1000)


def _entry(iid: str, p: dict, best: dict, voice: dict, w: int, h: int, tail: float) -> dict:
    x0, y0 = best["rect"][0], best["rect"][1]
    lines, files = [], []
    for ln in best["lines"]:
        f = ln["face"]
        files += [f["file"], ln["fallback"]]
        lines.append({"role": ln["role"], "file": f["file"], "fallback": ln["fallback"], "family": f["family"], "px": ln["px"],
                      "lh": round(ln["lh"], 2),
                      "align": ln["align"], "italic": bool(f.get("italic")), "hero": bool(ln.get("hero")),
                      "x": round(ln["x"]), "y": round(ln["y"]), "w": round(ln["w"]) + 2,
                      "words": [{"text": wd["text"], "at": wd["id"], **({"whisper": True} if wd.get("whisper") else {}),
                                 **({"quiet": True} if wd.get("quiet") else {})} for wd in ln["words"]]})
    return {"id": iid, "source": SOURCE, "template": TEMPLATE, "file": f"inserts/{iid}.mov",
            "from_word": p["from_word"], "to_word": p["to_word"], "video_out_ms": int(min(tail, 0.3) * 1000),
            "x": round((x0 + w / 2) / OUT_W, 4), "y": round((y0 + h / 2) / OUT_H, 4), "scale": round(w / OUT_W, 4),
            "purpose": "reveal" if (p.get("job") in ("payoff", "turn", "hook")) else "focus",
            "reason": f"Speech design: '{p.get('text', '')}' turns on its hero; {best['lockup']} {best['place'].replace('_', ' ')}",
            "data": {"size": [w, h], "fonts": sorted(set(files)), "lines": lines, "accent": voice["accent"],
                     "slam": bool(voice.get("slam")),
                     "spread": "drawn_out" in (p.get("form") or []), "place": best["place"]}}


def _behind_entry(iid: str, p: dict, best: dict, voice: dict, tail: float, engine: str, span: float, drift: float,
                  t0: float = 1.0) -> dict:
    """A full-frame canvas (mode behind) with the lockup at its frame position; the matte puts the speaker in front."""
    x0, y0 = best["rect"][0], best["rect"][1]
    shifted = [{**ln, "x": ln["x"] + x0, "y": ln["y"] + y0} for ln in best["lines"]]
    e = _entry(iid, p, {**best, "rect": (0, 0, OUT_W, OUT_H), "lines": shifted}, voice, OUT_W, OUT_H, tail)
    e.update({"mode": "behind", "engine": engine, "x": 0.5, "y": 0.5, "scale": 1.0,
              "reason": f"Speech design: '{p.get('text', '')}' is the line this stretch builds to; its hero behind the "
                        "head, the band keeps the sentence"})
    if span < 1.0 and t0 > 0:                        # behind text needs a second on screen: arrive a touch early
        e["video_in_ms"] = min(300, int((1.0 - span) * 1000) + 20, int(t0 * 1000))
    e["data"].update({"depth": True, "drift": drift, "origin": [round(x0 + best["w"] / 2), round(y0 + best["h"] / 2)]})
    return e


def apply(plan: dict, result: dict) -> tuple[dict, dict]:
    """(new plan, report). Speech inserts are replaced as a set; every other insert and a manual block stay."""
    block = plan.get("speech_design") if isinstance(plan.get("speech_design"), dict) else {}
    if block.get("source") == "manual":
        return plan, {"kept_manual": True, "added": []}
    seq = result.get("sequence") or {}
    keep = [i for i in others(plan.get("inserts") or []) if not (result["inserts"] and is_speech_fallback(i))]
    new = {**plan, "inserts": keep + result["inserts"]}
    new["speech_design"] = {**{k: v for k, v in block.items() if k in ("enabled", "depth", "sequence")}, "source": "auto",
                            **({"stood_aside": seq["stood_aside"]} if seq.get("stood_aside") else {}),
                            "phrases": result["phrases"]}
    return new, {"kept_manual": False, "added": [i["id"] for i in result["inserts"]],
                 "band": sum(1 for d in result["phrases"] if d["place"] == "band"), "stood_aside": seq.get("stood_aside")}


def plan_for(project, plan: dict, result, platform: dict, preset: dict, words: list) -> dict:
    """Everything design() needs, from what is on disk and the validated plan."""
    from reels.plan.inserts import output_times
    from reels.plan.caption_routing import cut_times
    from reels.render.run import _shots_of, faces_in_frame, hands_in_frame

    doc = PH.load(project) or PH.build(project, plan, result, words)
    fonts = ((plan.get("style") or {}).get("captions") or {}).get("fonts") or {}
    others_t = []
    for i in result.inserts:
        if is_speech(i) or is_speech_fallback(i):
            continue                    # word play / auto kinetic-text is speech design's fallback, never an obstacle to it
        if i.mode in ("card", "stage"):
            others_t.append((i.start, i.end, None))
        elif i.mode == "overlay":
            from reels.plan.inserts import box, painted_rect

            if i.width:
                r = painted_rect(i)
            else:
                bx, by, bw, bh = box(i)
                r = (bx, by, bx + bw, by + bh)
            others_t.append((i.start, i.end, r))
        else:
            others_t.append((i.start, i.end, None))
    spans, t = [], 0.0
    for s in result.segments:
        lay = getattr(s, "layout", None)
        # A framed card (the whole source as a card, render/layout.py) leaves its stage free unless a graphic takes it,
        # and the faces map through the letterbox, so phrases are designed there as on a full-bleed shot (2026-12-21).
        if isinstance(lay, dict) and lay.get("mode") not in (None, "full", "full_bleed", "framed"):
            spans.append((t, t + s.duration))
        t += s.duration
    times = output_times(result.segments, words)
    try:
        faces_out, hands_out = faces_in_frame(project, result, preset), hands_in_frame(project, result, preset)
    except (ValueError, KeyError) as exc:        # no reliable picture of where the face is: nothing is set large
        return {"phrases": [{"phrase": p["id"], "from_word": p["from_word"], "to_word": p["to_word"], "text": p.get("text", ""),
                             "place": "band", "why": f"faces on the output frame could not be worked out ({exc})"}
                            for p in doc.get("phrases") or []], "inserts": []}
    if not faces_out and (project.analysis / "faces.json").exists() is False:
        faces_out = []
    shots, cards, t = [], [], 0.0
    for s in result.segments:
        z = max(float(s.zoom or 1.0), float(getattr(s, "push", None) or s.zoom or 1.0))
        lay = getattr(s, "layout", None)
        if isinstance(lay, dict) and lay.get("mode") == "framed":
            # Behind-the-head text needs the speaker as the whole picture: on a framed card the gradient ground is the
            # picture too, so the matte would bury the text under it (2026-12-21, Nani: "Gang Leader" vanished).
            z = float("inf")
        shots.append((t, t + s.duration, z))
        if isinstance(lay, dict) and lay.get("mode") == "framed":
            from reels.render.layout import resolve as resolve_layout

            x, y, w, h = resolve_layout(lay).dst
            cards.append((t, t + s.duration, (float(x), float(y), float(x + w), float(y + h))))
        t += s.duration
    from reels.plan.prosody import load as load_prosody
    from reels.plan.schema import caption_mode as resolve_caption_mode

    mode = resolve_caption_mode(plan, project.speech_language(), project.brief().get("caption_mode"))
    kw = dict(shots=shots, engine=matte_engine(PH.grammar()), energy=reel_energy(plan, words, load_prosody(project)),
              cards=cards, caption_mode=mode, art=(preset or {}).get("art"),
              cuts=cut_times(result.segments, _shots_of(project)))
    res = design(doc, fonts, faces_out, hands_out, platform, others_t, spans, times, plan.get("speech_design"), **kw)
    # escalation, second pass: a build that would outsize the peak it builds to is set again a step below that peak,
    # instead of being lost (2026-12-21, Nani: the room under a film card made the peak smaller than its opener)
    caps = {d["phrase"]: d["peak_px"] * 0.92 for d in res.get("phrases") or [] if d.get("peak_px")}
    if caps:
        res = design(doc, fonts, faces_out, hands_out, platform, others_t, spans, times, plan.get("speech_design"),
                     caps=caps, **kw)
    return res


def markdown(slug: str, res: dict) -> str:
    lines = [f"# Speech design: {slug}", "",
             "Each phrase's hero, voice and place, from library/playbook/speech_grammar.yaml. `band` = the running "
             "captions carry it, with the reason.", "", "| phrase | text | place | lockup | hero px | why |",
             "|---|---|---|---|---|---|"]
    seq = res.get("sequence") or {}
    if seq:
        lines[3:3] = [f"The reel as one composition: {seq.get('energy', 'mid')} energy, {seq.get('designed', 0)} of "
                      f"{seq.get('candidates', 0)} placeable phrases designed, peaks at {', '.join(seq.get('peaks') or []) or 'none'}."
                      + (f" **{seq['stood_aside']}.**" if seq.get("stood_aside") else ""), ""]
        lines[-2:-2] = []
    lines[-2] = "| phrase | text | emphasis | arc | place | lockup | hero px | confidence | why |"
    lines[-1] = "|---|---|---|---|---|---|---|---|---|"
    for d in res["phrases"]:
        lines.append(f"| {d['phrase']} | {d['text']} | {d.get('emphasis', '')} | {d.get('arc', '')} | {d['place']} | "
                     f"{d.get('lockup', '')} | {d.get('hero_px', '')} | {d.get('confidence', '')} | {d['why']} |")
    return "\n".join(lines) + "\n"


def check(plan: dict) -> list[str]:
    """Problems with a plan's speech design that `plan validate` reports."""
    errs = []
    block = plan.get("speech_design")
    if block is None or block is False:
        return errs
    if not isinstance(block, dict):
        return ["speech_design must be an object (or false)"]
    if block.get("enabled") not in (None, "auto", True, False):
        errs.append("speech_design.enabled must be auto, true or false")
    if block.get("depth") not in (None, "auto", True, False):
        errs.append("speech_design.depth must be auto, true or false")
    if block.get("source") not in (None, "auto", "manual"):
        errs.append("speech_design.source must be auto or manual")
    for e in plan.get("inserts") or []:
        if is_speech(e):
            if e.get("template") != TEMPLATE:
                errs.append(f"insert {e.get('id')}: a speech insert uses the {TEMPLATE} template")
            size = (e.get("data") or {}).get("size")
            if not (isinstance(size, list) and len(size) == 2 and all(isinstance(v, int) for v in size)
                    and 40 <= size[0] <= OUT_W and 40 <= size[1] <= OUT_H):
                errs.append(f"insert {e.get('id')}: data.size must be [w, h] in px inside the frame")
            elif e.get("mode") == "behind" and size != [OUT_W, OUT_H]:
                errs.append(f"insert {e.get('id')}: text behind the head is drawn on a full {OUT_W}x{OUT_H} canvas")
            k = (e.get("data") or {}).get("kinetic")
            if k not in (None, *KINETIC):
                errs.append(f"insert {e.get('id')}: data.kinetic must be one of {', '.join(KINETIC)}")
    return errs


def summary(res: dict) -> str:
    ds = res["phrases"]
    placed = [d for d in ds if d["place"] != "band"]
    by: dict[str, int] = {}
    for d in placed:
        by[d["place"]] = by.get(d["place"], 0) + 1
    return (f"{len(placed)} of {len(ds)} phrases designed (" + ", ".join(f"{n} {k.replace('_', ' ')}" for k, n in by.items())
            + f"); {len(ds) - len(placed)} in the caption band")


def dumps(res: dict) -> str:
    return json.dumps(res, indent=2, ensure_ascii=False) + "\n"


def qa(plan: dict) -> list[tuple[str, str]]:
    """(level, message) rows for `reels qa`: how much of the reel speech design carried, and the grammar's budgets."""
    block = plan.get("speech_design") if isinstance(plan.get("speech_design"), dict) else None
    if not block or block.get("enabled") is False:
        return []
    ds = block.get("phrases") or []
    if not ds:
        return [("warn", "speech design has not run: `reels speech <slug> --apply` (plan build runs it)")]
    placed = [d for d in ds if d.get("place") not in (None, "band")]
    rows = []
    run = 1
    for a, b in zip(placed, placed[1:]):
        run = run + 1 if a.get("place") == b.get("place") else 1
        if run > 2:
            rows.append(("warn", f"{b['phrase']}: a third phrase running {b['place'].replace('_', ' ')}: position should move with the speech"))
            break
    if not placed and len(ds) >= 5:
        why: dict[str, int] = {}
        for d in ds:
            why[d.get("why", "")] = why.get(d.get("why", ""), 0) + 1
        top = "; ".join(f"{n} x {w}" for w, n in sorted(why.items(), key=lambda kv: -kv[1])[:2])
        rows.append(("warn", f"no phrase is designed, every word sits in the caption band ({top})"))
    else:
        rows.append(("pass", f"{len(placed)} of {len(ds)} phrases designed; the caption band carries the rest"))
    return rows

