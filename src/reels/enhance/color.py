"""Colour correction and grading, decided per scene from what enhance/measure.py read off the footage.

Two layers, kept apart end to end (their own switch, their own report lines, their own field in the render report):
`correct` answers "is this footage technically balanced?", `look` answers "what character should the reel have?".
Either can be switched off, inspected or redone without touching the other. In this order, each a short FFmpeg chain on the talking-head picture (render/graph.py):

1. Correction (technical, per scene): bring every scene to one neutral, consistent picture.
   - levels: milky blacks pulled down, dull whites stretched up (never past what the scene holds: no clipping made)
   - exposure: the midtones moved to the reel's reference mid (one brightness across takes and lighting changes)
   - white balance: the near-neutral pixels pulled toward the reel's reference white, keeping part of the room's own
     warmth (a warm lamp stays a little warm); weighted by how much neutral evidence there is, and checked on skin:
     a correction that would push a face out of the skin hue range is halved
   - contrast and colour: a flat image gets a little snap and vibrance (quiet colours only), an over-cooked one is calmed
   - highlights and shadows: a soft shoulder where whites clip, a lift where blacks crush
   Each correction is made only when the scene is measurably off by more than its tolerance (mode `auto`); a scene
   that is already right gets nothing.
2. Grade (creative, the same on every scene): a look from library/creative/grades.yaml (temperature, tint, colour
   balance in shadows, midtones and highlights, contrast, saturation, vibrance, a tone curve), scaled by `strength`.
   The look is chosen from the content (format, story signals, the footage's own tone) unless the brief names one.

Scene-by-scene consistency comes from the shared reference: every scene is corrected toward the same mid and the same
white, then the same look goes over all of them.

Restraint (second pass, 2026-12-20): the footage's own look is the starting point, not a problem to solve.
- exposure follows the face when the face was measured (a speaker against a bright window is judged by the face, and
  every scene's face lands at the reel's own face brightness), the frame's midtones otherwise
- a face whose skin already reads natural keeps most of the room's colour (the warm lamp was probably the point)
- a change budget: a correction that would move the midtones or the colour further than MAX_MID_SHIFT / MAX_CAST_SHIFT
  is scaled back as a whole, so a strong scene is nudged toward the reel, never repainted
- segments cut from one continuous stretch of a take (picture-only cuts) share one correction, so the grade never
  steps at a cut the viewer cannot see
"""

from __future__ import annotations

import math
from functools import lru_cache

GRADES_FILE = "library/creative/grades.yaml"
REF_MID = (0.40, 0.50)          # the reel's reference midtone stays in this band
KEEP_CAST = 0.4                 # share of the room's own colour cast the white balance keeps (warm rooms stay warm)
MID_TOL = 0.05                  # midtones this close to the reference are left alone (auto)
WB_TOL = 0.015                  # channel gains this close to 1 are left alone
WB_MAX = 0.10                   # a white balance gain never moves a channel more than 10%
GAMMA_RANGE = (0.8, 1.25)
SKIN_HUE = (0.0, 50.0)          # degrees: where real skin sits under any sane light
SKIN_NATURAL = (8.0, 38.0)      # degrees: skin that already reads natural (the room's cast is kept more)
SKIN_KEEP = 0.5                 # ... and the white balance goes on at this share there
REF_FACE = (0.42, 0.62)         # the reel's reference face brightness stays in this band
MAX_MID_SHIFT = 0.08            # a correction never moves the midtones (or the face) further than this
MAX_CAST_SHIFT = 0.08           # ... nor any colour channel further than this


@lru_cache(maxsize=1)
def looks() -> dict[str, dict]:
    from reels.paths import find_repo_root
    from reels.project import load_yaml

    data = load_yaml(find_repo_root() / GRADES_FILE) or {}
    out = {str(g["id"]): dict(g) for g in data.get("looks") or [] if g.get("id")}
    out.setdefault("natural", {"id": "natural", "params": {}, "summary": "no look"})
    return out


# ---- the reel's reference ------------------------------------------------------------------------------------------

def _cast(rgb) -> list[float] | None:
    if not rgb:
        return None
    m = sum(rgb) / 3
    return [c / m for c in rgb] if m > 1e-4 else None


def reference(scene_stats: list[dict]) -> dict:
    """The mid and the white every scene is corrected toward: the median of the scenes, kept in a sane band, and the
    room's own cast kept at KEEP_CAST."""
    mids = sorted(s["p50"] for s in scene_stats if s.get("p50") is not None)
    mid = mids[len(mids) // 2] if mids else 0.45
    casts = [c for c in (_cast(s.get("neutral_rgb")) for s in scene_stats) if c]
    cast = [sorted(c[i] for c in casts)[len(casts) // 2] for i in range(3)] if casts else [1.0, 1.0, 1.0]
    faces = sorted(s["face_luma"] for s in scene_stats if s.get("face_luma") is not None)
    out = {"mid": round(min(max(mid, REF_MID[0]), REF_MID[1]), 3),
           "cast": [round(1 + (c - 1) * KEEP_CAST, 4) for c in cast]}
    if faces:
        out["face"] = round(min(max(faces[len(faces) // 2], REF_FACE[0]), REF_FACE[1]), 3)
    return out


# ---- correction ----------------------------------------------------------------------------------------------------

def _hue(rgb) -> float:
    import colorsys

    return colorsys.rgb_to_hsv(*[min(max(c, 0.0), 1.0) for c in rgb])[0] * 360


def correction(st: dict, ref: dict, mode: str = "auto", white_balance: bool = True) -> tuple[dict, list[str]]:
    """The technical correction for one scene's numbers: {black, white, gains, gamma, contrast, saturation, vibrance,
    curve} (only what is needed) and a note per change."""
    if not st or mode == "off":
        return {}, []
    strict = mode != "on"
    out: dict = {}
    notes: list[str] = []
    b, m, w = float(st.get("p1", 0)), float(st.get("p50", 0.45)), float(st.get("p99", 1))
    black = round(min(b * 0.6, 0.06), 3) if b > (0.06 if strict else 0.03) else 0.0
    white = round(max(w + 0.03, 0.82), 3) if w < (0.9 if strict else 0.95) and st.get("clip_hi", 0) < 0.005 else 1.0
    if black:
        out["black"] = black
        notes.append(f"blacks lifted to {b:.2f}: black point {black:.3f}")
    if white < 1.0:
        out["white"] = white
        notes.append(f"whites stop at {w:.2f}: white point {white:.3f}")
    face = st.get("face_luma")
    on_face = face is not None and ref.get("face") is not None
    probe = float(face) if on_face else m
    m2 = min(max((probe - black) / max(white - black, 0.1), 0.02), 0.98)
    target = float(ref["face"]) if on_face else ref.get("mid", 0.45)
    what = "the face" if on_face else "midtones"
    if abs(m2 - target) > (MID_TOL if strict else 0.015):
        g = math.log(m2) / math.log(target)
        g = round(min(max(g, GAMMA_RANGE[0]), GAMMA_RANGE[1]), 3)
        if abs(g - 1) >= 0.02:
            out["gamma"] = g
            notes.append(f"{what} {m2:.2f} against the reel's {target:.2f}: gamma {g:.2f}")
    if white_balance and st.get("neutral_rgb") and st.get("neutral_share", 0) >= 0.02:
        cast = _cast(st["neutral_rgb"])
        want = ref.get("cast") or [1.0, 1.0, 1.0]
        raw = [want[i] / cast[i] for i in range(3)]
        conf = min(1.0, st["neutral_share"] / 0.08)
        gains = [1 + (g - 1) * conf * 0.85 for g in raw]
        lum = 0.2126 * gains[0] + 0.7152 * gains[1] + 0.0722 * gains[2]
        gains = [min(max(g / lum, 1 - WB_MAX), 1 + WB_MAX) for g in gains]
        if st.get("skin_rgb"):
            before = _hue(st["skin_rgb"])
            hue = _hue([st["skin_rgb"][i] * gains[i] for i in range(3)])
            if not (SKIN_HUE[0] <= hue <= SKIN_HUE[1] or hue >= 345):
                gains = [1 + (g - 1) * 0.5 for g in gains]
                notes.append("white balance halved: the full move would push skin out of its hue range")
            elif SKIN_NATURAL[0] <= before <= SKIN_NATURAL[1] and mode != "on":
                gains = [1 + (g - 1) * SKIN_KEEP for g in gains]
                notes.append(f"skin already reads natural (hue {before:.0f}): the room's colour mostly kept")
        if max(abs(g - 1) for g in gains) > (WB_TOL if strict else 0.004):
            out["gains"] = [round(g, 4) for g in gains]
            notes.append("white balance: " + ", ".join(f"{c} {g - 1:+.1%}" for c, g in zip("RGB", gains)))
    std, sat = float(st.get("std", 0.2)), float(st.get("sat", 0.2))
    if std < 0.13:
        out["contrast"] = round(1 + min(0.1, (0.15 - std) * 0.8), 3)
        notes.append(f"flat picture (spread {std:.2f}): contrast {out['contrast']:.2f}")
    elif std > 0.3:
        out["contrast"] = 0.95
        notes.append(f"hard picture (spread {std:.2f}): contrast 0.95")
    if sat < 0.1:
        out["vibrance"] = 0.15
        notes.append(f"washed-out colour ({sat:.2f}): vibrance on the quiet colours")
    elif sat > 0.45:
        out["saturation"] = 0.9
        notes.append(f"over-saturated ({sat:.2f}): saturation 0.9")
    lift, shoulder = st.get("clip_lo", 0) > 0.03, st.get("clip_hi", 0) > 0.02
    if lift:
        notes.append(f"{st['clip_lo']:.0%} of the picture crushed to black: shadows lifted")
    if shoulder:
        notes.append(f"{st['clip_hi']:.0%} of the picture clipped white: a soft highlight shoulder")
    if lift or shoulder:
        out["curve"] = " ".join(["0/0.025" if lift else "0/0", *(["0.8/0.78", "1/0.97"] if shoulder else ["1/1"])])
    if strict:
        out, k = limit(out, probe)
        if k < 1:
            notes.append(f"held to {k:.0%}: the full correction would repaint the footage (budget "
                         f"{MAX_MID_SHIFT:g} in brightness, {MAX_CAST_SHIFT:g} in colour)")
    return out, notes


def predicted(p: dict, v: float) -> float:
    """Where a luma value v lands after the correction's levels and gamma (what eq does to the midtones)."""
    black, white = p.get("black", 0.0), p.get("white", 1.0)
    u = min(max((v - black) / max(white - black, 0.05), 0.0), 1.0)
    return u ** (1 / p["gamma"]) if p.get("gamma") else u


def limit(p: dict, probe: float) -> tuple[dict, float]:
    """Scale a correction back toward nothing when it would move the probe (the face or the midtones) by more than
    MAX_MID_SHIFT or any channel by more than MAX_CAST_SHIFT. Returns (correction, share kept)."""
    if not p:
        return p, 1.0
    shift = abs(predicted(p, probe) - probe)
    cast = max((abs(g - 1) for g in p.get("gains") or []), default=0.0)
    k = min(1.0, MAX_MID_SHIFT / shift if shift > 1e-6 else 1.0, MAX_CAST_SHIFT / cast if cast > 1e-6 else 1.0)
    if k >= 0.999:
        return p, 1.0
    out = dict(p)
    if "black" in out:
        out["black"] = round(out["black"] * k, 4)
    if "white" in out:
        out["white"] = round(1 - (1 - out["white"]) * k, 4)
    if "gamma" in out:
        out["gamma"] = round(1 + (out["gamma"] - 1) * k, 3)
    if "gains" in out:
        out["gains"] = [round(1 + (g - 1) * k, 4) for g in out["gains"]]
    for key in ("contrast", "saturation"):
        if key in out:
            out[key] = round(1 + (out[key] - 1) * k, 3)
    if "vibrance" in out:
        out["vibrance"] = round(out["vibrance"] * k, 3)
    return out, round(k, 3)


def correction_filter(p: dict) -> str:
    """The correction as FFmpeg filters (each starts with a comma; empty when nothing is needed)."""
    if not p:
        return ""
    out = ""
    black, white, gains = p.get("black", 0.0), p.get("white", 1.0), p.get("gains")
    if black or white < 1.0 or gains:
        g = gains or [1.0, 1.0, 1.0]
        parts = []
        for c, gc in zip("rgb", g):
            if black:
                parts.append(f"{c}imin={black:.4f}")
            imax, omax = (white / gc, 1.0) if gc >= 1 else (white, gc)
            if abs(imax - 1) > 1e-4:
                parts.append(f"{c}imax={imax:.4f}")
            if abs(omax - 1) > 1e-4:
                parts.append(f"{c}omax={omax:.4f}")
        if parts:
            out += ",colorlevels=" + ":".join(parts)
    eq = []
    if p.get("gamma"):
        eq.append(f"gamma={p['gamma']:.3f}")
    if p.get("contrast"):
        eq.append(f"contrast={p['contrast']:.3f}")
    if p.get("saturation"):
        eq.append(f"saturation={p['saturation']:.3f}")
    if eq:
        out += ",eq=" + ":".join(eq)
    if p.get("vibrance"):
        out += f",vibrance=intensity={p['vibrance']:.3f}"
    if p.get("curve"):
        out += f",curves=master='{p['curve']}'"
    return out


# ---- the look ------------------------------------------------------------------------------------------------------

def _blend_curve(curve: str, s: float) -> str:
    pts = []
    for tok in curve.split():
        x, y = (float(v) for v in tok.split("/"))
        pts.append(f"{x:g}/{x + (y - x) * s:.4f}")
    return " ".join(pts)


def look_filter(look_id: str | None, strength: float) -> str:
    """A grade from the library at `strength` (0 = none, 1 = as written)."""
    if not look_id or look_id == "natural" or strength <= 0:
        return ""
    lk = looks().get(look_id)
    if lk is None:
        raise ValueError(f"unknown grade look {look_id!r}")
    p = lk.get("params") or {}
    s = float(strength)
    out = ""
    if p.get("warmth"):
        out += f",colortemperature=temperature={6500 - float(p['warmth']) * s:.0f}:pl=1"
    bal = []
    for key, tag in (("shadows", "s"), ("midtones", "m"), ("highlights", "h")):
        vals = p.get(key)
        if vals:
            bal += [f"{c}{tag}={float(v) * s:.4f}" for c, v in zip("rgb", vals) if abs(float(v)) > 1e-6]
    if p.get("tint"):
        bal.append(f"gm={float(p['tint']) * s:.4f}")
    if bal:
        out += ",colorbalance=" + ":".join(bal) + ":pl=1"
    eq = []
    if p.get("contrast", 1) != 1:
        eq.append(f"contrast={1 + (float(p['contrast']) - 1) * s:.4f}")
    if p.get("saturation", 1) != 1:
        eq.append(f"saturation={1 + (float(p['saturation']) - 1) * s:.4f}")
    if eq:
        out += ",eq=" + ":".join(eq)
    if p.get("vibrance"):
        out += f",vibrance=intensity={float(p['vibrance']) * s:.4f}"
    if p.get("curve"):
        out += f",curves=master='{_blend_curve(str(p['curve']), s)}'"
    return out


def validate_looks() -> list[str]:
    errs = []
    for lid, lk in looks().items():
        p = lk.get("params")
        if not isinstance(p, dict):
            errs.append(f"grade {lid}: params must be a block")
            continue
        for k in ("shadows", "midtones", "highlights"):
            if k in p and not (isinstance(p[k], list) and len(p[k]) == 3 and all(abs(float(v)) <= 0.3 for v in p[k])):
                errs.append(f"grade {lid}: {k} must be [r, g, b], each -0.3..0.3")
        if abs(float(p.get("warmth", 0))) > 2000:
            errs.append(f"grade {lid}: warmth must be within +/-2000 K")
        for k, lo, hi in (("contrast", 0.8, 1.3), ("saturation", 0.0, 1.5), ("vibrance", -1.0, 1.0)):
            if k in p and not lo <= float(p[k]) <= hi:
                errs.append(f"grade {lid}: {k} must be {lo}-{hi}")
        if p.get("curve"):
            try:
                pts = [tuple(float(v) for v in t.split("/")) for t in str(p["curve"]).split()]
                if any(not (0 <= x <= 1 and 0 <= y <= 1) for x, y in pts) or [x for x, _ in pts] != sorted(x for x, _ in pts):
                    raise ValueError
            except ValueError:
                errs.append(f"grade {lid}: curve must be rising x/y points inside 0-1")
    return errs


# ---- choosing a look and a strength from the content ---------------------------------------------------------------

def choose_look(signals: set[str], fmt: str | None, tone: str | None) -> tuple[str, str]:
    """(look id, why) from the profile's signals, the playbook's format and the footage's tone."""
    best, best_score, why = "natural", 0.99, "nothing in the content asks for a look: the correction alone"
    for lid, lk in looks().items():
        if lid == "natural":
            continue
        fits, avoid = lk.get("fits") or {}, lk.get("avoid") or {}
        hits = sorted(signals & set(fits.get("signals") or []))
        score = (2.0 if fmt and fmt in (fits.get("formats") or []) else 0.0) + 1.0 * len(hits)
        score += 0.5 if tone and tone in (fits.get("tones") or []) else 0.0
        bad = sorted(signals & set(avoid.get("signals") or []))
        score -= 2.0 * len(bad)
        if score > best_score:
            reasons = ([f"format {fmt}"] if fmt and fmt in (fits.get("formats") or []) else []) + hits + (
                [f"{tone} footage"] if tone and tone in (fits.get("tones") or []) else [])
            best, best_score, why = lid, score, f"{lk.get('summary', lid)} ({', '.join(reasons)})"
    return best, why


def choose_strength(look_id: str, footage: dict, signals: set[str]) -> tuple[float, str]:
    """How strongly the look goes on: lighter on footage that already carries a look (a music bed means it was edited
    before; strong saturation means it was graded), fuller on flat, quiet footage."""
    if look_id == "natural":
        return 0.0, "no look"
    s, why = 0.55, "a normal room"
    sat = float((footage or {}).get("sat", 0.2))
    if "music_bed" in signals or sat > 0.35:
        s, why = 0.3, "the footage already carries an edit or a grade: a light touch"
    elif "flat_light" in signals or sat < 0.12:
        s, why = 0.7, "flat, quiet footage: the look carries more"
    if not (looks().get(look_id) or {}).get("skin_safe", True) and "close_up" in signals:
        s, why = min(s, 0.4), why + "; a close-up keeps a strong look off the skin"
    return round(s, 2), why


# ---- per segment ---------------------------------------------------------------------------------------------------

def scene_at(take: dict, t: float) -> dict | None:
    scenes = ((take or {}).get("video") or {}).get("scenes") or []
    for s in scenes:
        if s["start"] - 1e-6 <= t < s["end"] + 1e-6:
            return s
    return scenes[-1] if scenes else None


def runs(segments) -> list[list[int]]:
    """Segments grouped into stretches of one take with only picture-only cuts between them (same source, each starting
    where the last ended): the viewer sees one continuous shot, so it gets one correction."""
    out: list[list[int]] = []
    for k, s in enumerate(segments):
        if out and segments[out[-1][-1]].source == s.source and abs(s.start - segments[out[-1][-1]].end) < 0.05:
            out[-1].append(k)
        else:
            out.append([k])
    return out


def _run_stats(take: dict, segs: list) -> tuple[dict, str]:
    """The colour numbers of a run: those of the scene it spends longest in (a run that crosses a lighting change is
    corrected for the light it mostly shows, never stepped at an invisible cut)."""
    weight: dict = {}
    for s in segs:
        for sc in ((take or {}).get("video") or {}).get("scenes") or []:
            ov = min(s.end, sc["end"]) - max(s.start, sc["start"])
            if ov > 0:
                weight[sc["start"]] = weight.get(sc["start"], 0.0) + ov
    if not weight:
        sc = scene_at(take, (segs[0].start + segs[-1].end) / 2)
        return ((sc or {}).get("colour") or {}), (f"{sc['start']:.1f}-{sc['end']:.1f} s" if sc else "")
    best = max(weight, key=weight.get)
    sc = next(x for x in take["video"]["scenes"] if x["start"] == best)
    span = f"{sc['start']:.1f}-{sc['end']:.1f} s" + (f" (of {len(weight)} lighting sections)" if len(weight) > 1 else "")
    return (sc.get("colour") or {}), span


def used_scenes(doc: dict, segments) -> list[dict]:
    seen, out = set(), []
    for s in segments:
        sc = scene_at((doc.get("takes") or {}).get(s.source), (s.start + s.end) / 2)
        if sc is not None and (s.source, sc["start"]) not in seen:
            seen.add((s.source, sc["start"]))
            out.append(sc)
    return out


def segment_layers(doc: dict, segments, decided: dict) -> tuple[list[dict], list[str]]:
    """Per segment {"correction": filters, "look": filters}, and the notes that explain them. `decided` is the merged
    enhance.color settings: `mode` (both layers), `correct` (the correction alone: auto / on / off), `look`, `strength`,
    `match_scenes`, `white_balance`."""
    from reels.enhance.config import norm

    mode = norm(decided.get("mode", "auto"))
    if mode == "off":
        return [{"correction": "", "look": ""} for _ in segments], ["colour: off"]
    cmode = norm(decided.get("correct", "auto"))
    cmode = mode if cmode == "auto" and mode == "on" else cmode
    takes = doc.get("takes") or {}
    look = decided.get("look") or "natural"
    if look == "auto":
        look = "natural"
    strength = float(decided.get("strength") or 0) if decided.get("strength") not in (None, "auto") else 0.0
    grade = look_filter(look, strength)
    out = [{"correction": "", "look": grade} for _ in segments]
    notes = [f"look: {look} at {strength:g}" if grade else "look: none"]
    if cmode == "off":
        return out, notes + ["correction: off"]
    scenes = used_scenes(doc, segments)
    ref = reference([s.get("colour") or {} for s in scenes]) if decided.get("match_scenes", True) else None
    for run in runs(segments):
        segs = [segments[k] for k in run]
        take = takes.get(segs[0].source)
        if not take or take.get("error") or not (take.get("video") or {}).get("scenes"):
            why = (take or {}).get("error") or "not measured"
            notes.append(f"correction {segs[0].source}: none ({why})")
            continue
        st, span = _run_stats(take, segs)
        r = ref or reference([st])
        p, why = correction(st, r, cmode, decided.get("white_balance", True) is not False)
        ids = segs[0].id if len(segs) == 1 else f"{segs[0].id}..{segs[-1].id}"
        notes.append(f"correction {segs[0].source} {span} [{ids}]: "
                     + ("; ".join(why) if why else "already right, no correction"))
        for k in run:
            out[k]["correction"] = correction_filter(p)
    return out, notes


def segment_grades(doc: dict, segments, decided: dict) -> tuple[list[str], list[str]]:
    """One filter string per segment: its correction, then the look (segment_layers joined)."""
    layers, notes = segment_layers(doc, segments, decided)
    return [lay["correction"] + lay["look"] for lay in layers], notes
