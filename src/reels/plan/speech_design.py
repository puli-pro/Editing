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
from reels.plan.phrases import grammar, plain

SOURCE = "speech"
TEMPLATE = "speech-lockup"
OUT_W, OUT_H = 1080, 1920
PAD = 18                      # air between a lockup's ink and its box edge (shadows and descenders live here)
GAP_FROM_HEAD = 28            # a lockup never sits tighter than this to the head zone
JOB_SIZE = {"hook": 1.0, "payoff": 1.0, "turn": 0.95, "cta": 0.85, "claim": 0.85, "proof": 0.8, "step": 0.8,
            "setup": 0.72, "aside": 0.62}
ACCEPT = 0.8                  # a place is taken when it holds the hero at this share of its ideal size


def is_speech(entry) -> bool:
    """A plan insert (dict) or a resolved Insert that Speech Design owns."""
    src = entry.get("source") if isinstance(entry, dict) else getattr(entry, "source", "")
    return src == SOURCE


def others(inserts: list) -> list:
    return [i for i in inserts or [] if not is_speech(i)]


def enabled(plan: dict, brief: dict | None = None) -> bool:
    """On unless the plan or the brief turns it off (`speech_design: false` or `{enabled: false}`)."""
    for src in ((plan or {}).get("speech_design"), (brief or {}).get("speech_design")):
        if src is False or (isinstance(src, dict) and src.get("enabled") is False):
            return False
    return True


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
    if (case == "upper" or face.get("case") == "upper") and _script(text) == "latin":
        return text.upper()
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
            arrangement: str = "stack") -> dict | None:
    """The lockup at one hero size: every line with its face, size and box (x, y, w) inside the lockup, and the
    lockup's width and height. None when it cannot fit `room_w`.

    stack  small lead above the hero (flush left), small tail below it (flush right): the references' usual lockup
    side   the small words in a column beside the hero, centred on it: for a wide, short room (the chest of a close-up)
    """
    sizes, tiers = g.get("sizes") or {}, g.get("tiers") or {}
    rows = [r for r in phrase["words"] if r["tier"] != "drop"]
    hero_ids = phrase.get("hero_words") or [phrase["hero"]]
    hi = [k for k, r in enumerate(rows) if r["id"] in hero_ids]
    if not hi:
        return None
    lead, hero, tail = rows[:hi[0]], rows[hi[0]:hi[-1] + 1], rows[hi[-1] + 1:]
    if arrangement == "side" and not (lead or tail):
        return None
    hero_text = " ".join(r["text"] for r in hero)
    hface, hfb = face_pair(fonts, voice["hero"], hero_text)
    limit = room_w - 2 * PAD
    hscale = float(hface.get("scale") or 1.0)
    small = max(float(sizes.get("small_min_px", 40)), min(float(sizes.get("small_max_px", 72)),
                                                       hero_px * float(tiers.get("support", 0.34))))
    gap = float(sizes.get("line_gap", 0.04)) * hero_px

    def make(words: list[dict], face: dict, fb: str, px: float, role: str, is_hero: bool, align: str) -> dict:
        text = " ".join(w["text"] for w in words)
        lh = line_height(text, is_hero)
        return {"role": role, "face": face, "fallback": fb, "px": round(px), "align": align, "words": words,
                "hero": is_hero, "width": text_width(face["file"], text, px, fb), "lh": lh, "height": px * lh}

    small_case = "as-spoken" if voice["small"] in ("key", "note") else voice["case"]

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

    hero_words = [{"id": r["id"], "text": _cased(r["text"], voice["case"], hface)} for r in hero]
    if arrangement == "stack":
        hero_lines = _wrap(hero_words, hface, hero_px * hscale, limit, hfb)
        if hero_lines is None or len(hero_lines) > 2:
            return None
        hl = [make(ln, hface, hfb, hero_px * hscale, voice["hero"], True, "center") for ln in hero_lines]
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
    else:
        h0 = make(hero_words, hface, hfb, hero_px * hscale, voice["hero"], True, "center")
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

def voice_for(phrase: dict, g: dict) -> dict:
    """The first voice rule whose `when` matches (tag, feeling, job, form)."""
    for rule in g.get("voices") or []:
        when = rule.get("when") or {}
        ok = True
        for key, want in when.items():
            want = want if isinstance(want, list) else [want]
            have = {"tag": phrase.get("tags") or [], "feeling": [phrase.get("feeling")], "job": [phrase.get("job")],
                    "form": phrase.get("form") or []}.get(key, [])
            if not set(want) & set(have):
                ok = False
                break
        if ok:
            return {"hero": rule.get("hero", "punch"), "small": rule.get("small", "key"), "case": rule.get("case", "as-spoken"),
                    "accent": bool(rule.get("accent")), "why": rule.get("why", "")}
    return {"hero": "punch", "small": "key", "case": "upper", "accent": False, "why": "default"}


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


def fit(phrase: dict, voice: dict, fonts: dict, place: str, r: tuple, ideal: float, g: dict,
        blocked: list[tuple], head: tuple | None, eye_y: float | None) -> dict | None:
    """The largest lockup (hero from `ideal` down to the minimum) that fits the room clear of hands and graphics."""
    lo = float((g.get("sizes") or {}).get("hero_min_px", 96))
    px = ideal
    while px >= lo:
        for arrangement in ("stack", "side"):
            t = typeset(phrase, voice, fonts, px, r[2] - r[0], g, arrangement)
            if t and t["w"] <= r[2] - r[0] and t["h"] <= r[3] - r[1]:
                x, y = position(place, r, t["w"], t["h"], head, eye_y)
                rect = (x, y, x + t["w"], y + t["h"])
                if not any(_hits(rect, b) for b in blocked):
                    return {**t, "rect": tuple(round(v) for v in rect), "place": place}
        px -= 6
    return None


# --- the plan --------------------------------------------------------------------------------------------------------

def design(phrases: dict, fonts: dict, faces_out: list, hands_out: list, platform: dict, others_t: list[tuple],
           layout_spans: list[tuple], times: dict, plan_block: dict | None = None, repo: Path | None = None) -> dict:
    """{phrases: [decision], inserts: [plan entries]}. `others_t` = (start, end, rect or None) of every other graphic
    on the output clock (None = a full-frame picture); `layout_spans` = (start, end) of shots in a composed layout."""
    from reels.render.captions_ass import caption_zone

    g = grammar(repo)
    sizes, budgets = g.get("sizes") or {}, g.get("budgets") or {}
    zone = {"x": list((platform.get("safe_zone") or {}).get("x") or [65, 1015]),
            "y": [int((platform.get("safe_zone") or {}).get("y", [270, 1250])[0]), caption_zone(platform)["y"][1]]}
    hero_max = float(sizes.get("hero_max_px", 230))
    run, out, inserts = int(budgets.get("same_place_run", 2)), [], []
    hold = float(budgets.get("hold_s", 0.35))
    min_win = float(budgets.get("min_window_s", 0.7))
    recent: list[str] = []
    for p in phrases.get("phrases") or []:
        a, b = p["from_word"], p["to_word"]
        if a not in times or b not in times:
            continue
        t0, t1 = times[a][0], times[b][1]
        tail = min(hold, max((p.get("pause_after") or 0) - 0.05, 0.0))
        dec = {"phrase": p["id"], "from_word": a, "to_word": b, "text": p.get("text", "")}

        def band(why: str) -> None:
            dec.update({"place": "band", "why": why})
            out.append(dec)

        if not p.get("hero"):
            band("no word in it earns a hero: the caption band carries it")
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
        voice = voice_for(p, g)
        ideal = hero_max * JOB_SIZE.get(p.get("job") or "", 0.78)
        if "payoff" in (p.get("form") or []):
            ideal = hero_max
        near = [f for t, f in faces_out if t0 - 0.2 <= t <= t1 + 0.2]
        if not near and faces_out:
            # The reel has a person, but no face was measured while this phrase is said (turned away, cut off by the
            # frame edge): a missing measurement is not free space (still-page review: type landed on a forehead).
            band("no face measured while it is said: not set large where a person may be")
            continue
        head = head_box(near)
        eye_y = (sum((f[1] + f[3]) / 2 for f in near) / len(near) - 0.1 * (near[0][3] - near[0][1])) if near else None
        # a gesturing hand is part of the delivery: type never covers it (a resting hand may sit under small words)
        blocked = [h for t, h, *rest in hands_out if t0 - 0.2 <= t <= t1 + 0.2 and (not rest or rest[0])]
        blocked += [rect for s, e, rect in others_t if rect is not None and s < t1 + tail and t0 < e]
        order = places_for(p, g)
        tired = recent[-1] if len(recent) >= run and len(set(recent[-run:])) == 1 else None
        if tired:                                         # never three running in one place: the position moves
            order = [x for x in order if x != tired]
        best = None
        for place in order:
            r = room(place, head, eye_y, zone)
            if r is None:
                continue
            got = fit(p, voice, fonts, place, r, ideal, g, blocked, head, eye_y)
            if got and got["hero_px"] >= ACCEPT * ideal:
                best = got
                break
            if got and (best is None or got["hero_px"] > best["hero_px"]):
                best = got
        if best is None:
            band(f"only {tired.replace('_', ' ')} is free and the last {run} phrases sat there: the band takes this one so "
                 "the position keeps moving" if tired and fit(p, voice, fonts, tired, room(tired, head, eye_y, zone) or (0, 0, 0, 0),
                                                          ideal, g, blocked, head, eye_y)
                 else "no free place holds the hero at a readable size (face, hands or a graphic in the way)")
            continue
        recent.append(best["place"])
        iid = f"say-{p['id']}"
        x0, y0, x1, y1 = best["rect"]
        w, h = (x1 - x0) // 2 * 2, (y1 - y0) // 2 * 2
        dec.update({"place": best["place"], "lockup": best["lockup"], "hero_px": best["hero_px"],
                    "voice": {k: voice[k] for k in ("hero", "small", "case", "accent")}, "rect": [x0, y0, x0 + w, y0 + h],
                    "insert": iid,
                    "why": f"{voice['why']}; {best['place'].replace('_', ' ')} is free ({best['lockup']}, hero {best['hero_px']} px)"})
        out.append(dec)
        inserts.append(_entry(iid, p, best, voice, w, h, tail))
    return {"phrases": out, "inserts": inserts}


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
                      "words": [{"text": wd["text"], "at": wd["id"], **({"whisper": True} if wd.get("whisper") else {})}
                                for wd in ln["words"]]})
    return {"id": iid, "source": SOURCE, "template": TEMPLATE, "file": f"inserts/{iid}.mov",
            "from_word": p["from_word"], "to_word": p["to_word"], "video_out_ms": int(min(tail, 0.3) * 1000),
            "x": round((x0 + w / 2) / OUT_W, 4), "y": round((y0 + h / 2) / OUT_H, 4), "scale": round(w / OUT_W, 4),
            "purpose": "reveal" if (p.get("job") in ("payoff", "turn", "hook")) else "focus",
            "reason": f"Speech design: '{p.get('text', '')}' turns on its hero; {best['lockup']} {best['place'].replace('_', ' ')}",
            "data": {"size": [w, h], "fonts": sorted(set(files)), "lines": lines, "accent": voice["accent"],
                     "slam": "payoff" in (p.get("form") or []) or p.get("job") in ("payoff", "turn"),
                     "spread": "drawn_out" in (p.get("form") or []), "place": best["place"]}}


def apply(plan: dict, result: dict) -> tuple[dict, dict]:
    """(new plan, report). Speech inserts are replaced as a set; every other insert and a manual block stay."""
    block = plan.get("speech_design") if isinstance(plan.get("speech_design"), dict) else {}
    if block.get("source") == "manual":
        return plan, {"kept_manual": True, "added": []}
    new = {**plan, "inserts": others(plan.get("inserts") or []) + result["inserts"]}
    new["speech_design"] = {**{k: v for k, v in block.items() if k in ("enabled", "depth")}, "source": "auto",
                            "phrases": result["phrases"]}
    return new, {"kept_manual": False, "added": [i["id"] for i in result["inserts"]],
                 "band": sum(1 for d in result["phrases"] if d["place"] == "band")}


def plan_for(project, plan: dict, result, platform: dict, preset: dict, words: list) -> dict:
    """Everything design() needs, from what is on disk and the validated plan."""
    from reels.plan import phrases as PH
    from reels.plan.inserts import output_times
    from reels.render.run import faces_in_frame, hands_in_frame

    doc = PH.load(project) or PH.build(project, plan, result, words)
    fonts = ((plan.get("style") or {}).get("captions") or {}).get("fonts") or {}
    others_t = []
    for i in result.inserts:
        if is_speech(i):
            continue
        if i.mode in ("card", "stage"):
            others_t.append((i.start, i.end, None))
        elif i.mode == "overlay":
            from reels.plan.inserts import painted_rect

            others_t.append((i.start, i.end, painted_rect(i) if i.width else None))
        else:
            others_t.append((i.start, i.end, None))
    spans, t = [], 0.0
    for s in result.segments:
        lay = getattr(s, "layout", None)
        if isinstance(lay, dict) and lay.get("mode") not in (None, "full", "full_bleed"):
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
    return design(doc, fonts, faces_out, hands_out, platform, others_t, spans, times, plan.get("speech_design"))


def markdown(slug: str, res: dict) -> str:
    lines = [f"# Speech design: {slug}", "",
             "Each phrase's hero, voice and place, from library/playbook/speech_grammar.yaml. `band` = the running "
             "captions carry it, with the reason.", "", "| phrase | text | place | lockup | hero px | why |",
             "|---|---|---|---|---|---|"]
    for d in res["phrases"]:
        lines.append(f"| {d['phrase']} | {d['text']} | {d['place']} | {d.get('lockup', '')} | {d.get('hero_px', '')} | {d['why']} |")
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
    if block.get("source") not in (None, "auto", "manual"):
        errs.append("speech_design.source must be auto or manual")
    for e in plan.get("inserts") or []:
        if is_speech(e):
            if e.get("template") != TEMPLATE:
                errs.append(f"insert {e.get('id')}: a speech insert uses the {TEMPLATE} template")
            size = (e.get("data") or {}).get("size")
            if not (isinstance(size, list) and len(size) == 2 and all(isinstance(v, int) and 40 <= v <= OUT_W for v in size)):
                errs.append(f"insert {e.get('id')}: data.size must be [w, h] in px inside the frame")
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

