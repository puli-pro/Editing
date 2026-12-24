"""Art direction: the video's own content decides its type, colour, text motion and transitions.

Until 2026-12-24 the creative choices came from short switches: two caption voices, five mood lists, one entrance for
every word, one ink, and an accent read from the wall alone. So three unrelated reels (a dark Telugu film scene, a phone
tutorial, a story clip) came out in the same orange with the same words rising the same way. Here the video is measured
as a point in a small space of moods, and everything creative is chosen by how near it sits to that point:

  mood(...)        the point: from the profile signals, the energy, the feelings of its phrases, the format, the brief
  accent(...)      the reel's colour: look.py's measurements (contrast, backdrop) scored together with the mood's pull
  direct(...)      the reel's art block: palette, small-word entrance, hero entrances, exit, ink
  for_phrase(...)  how one phrase's hero arrives: the reel's mood, leaned by what this phrase feels and how it was said

All the taste is data (library/creative/art_direction.yaml; faces carry their `feel` in fonts/catalog.yaml): a new option
joins by saying where it sits. Nothing is random, so the same video always gets the same design.
"""
from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path

from reels.paths import find_repo_root

FILE = ("library", "creative", "art_direction.yaml")
LIGHT_WALL = 0.70            # a backdrop this bright (Rec.709) leaves white type under 2:1: the ink turns dark


@lru_cache(maxsize=4)
def _load(path: str, mtime: float) -> dict:
    from reels.project import load_yaml

    return load_yaml(Path(path)) or {}


def library(repo: Path | None = None) -> dict:
    p = (repo or find_repo_root()).joinpath(*FILE)
    return _load(str(p), p.stat().st_mtime) if p.exists() else {}


def axes() -> list[str]:
    return list(library().get("axes") or [])


# --- the mood --------------------------------------------------------------------------------------------------------

def _add(total: dict, nudge: dict | None, k: float = 1.0) -> None:
    for a, v in (nudge or {}).items():
        total[a] = total.get(a, 0.0) + float(v) * k


def _squash(total: dict) -> dict[str, float]:
    return {a: round(math.tanh(total.get(a, 0.0)), 2) for a in axes()}


def mood(signals, energy: str | None = None, phrases: list[dict] | None = None, fmt: str | None = None) -> tuple[dict, list[str]]:
    """({axis: -1..1}, the facts that moved it most, strongest first)."""
    ev = library().get("evidence") or {}
    total: dict[str, float] = {}
    moved: list[tuple[float, str]] = []

    def take(name: str, nudge: dict | None, k: float = 1.0) -> None:
        if nudge and k:
            _add(total, nudge, k)
            moved.append((sum(abs(float(v)) for v in nudge.values()) * k, name))

    for s in signals or ():
        take(s.replace("_", " "), (ev.get("signals") or {}).get(s))
    take(f"{energy} energy", (ev.get("energy_level") or {}).get(energy or ""))
    take(f"format {fmt}", (ev.get("formats") or {}).get(fmt or ""))
    heard = [p.get("feeling") for p in phrases or [] if p.get("feeling")]
    for f in sorted(set(heard)):
        take(f"phrases of {f}", (ev.get("feelings") or {}).get(f), heard.count(f) / len(heard))
    return _squash(total), [n for _, n in sorted(moved, key=lambda m: (-m[0], m[1]))]


def lean(base: dict, *nudges: dict | None, k: float = 1.0) -> dict[str, float]:
    """`base` moved by some nudges, kept inside -1 .. 1."""
    total = dict(base)
    for n in nudges:
        _add(total, n, k)
    return {a: max(-1.0, min(1.0, total.get(a, 0.0))) for a in axes()}


def near(m: dict, feel: dict | None) -> float:
    """How well an option suits a mood: 1 = the same point, lower = further. An axis the option does not name is 0 (it
    says nothing there)."""
    ax = axes() or ["energy"]
    d = sum((float(m.get(a, 0.0)) - float((feel or {}).get(a, 0.0))) ** 2 for a in ax)
    return 1.0 - math.sqrt(d / len(ax))


def rank(m: dict, options: list[dict]) -> list[tuple[float, dict]]:
    return sorted(((round(near(m, o.get("feel")), 4), o) for o in options), key=lambda t: (-t[0], str(t[1].get("id"))))


# --- colour ----------------------------------------------------------------------------------------------------------

def colour_pull(m: dict) -> list[tuple[float, float, float]]:
    """[(hue 0..1, saturation, strength 0..1)] for look.decide's scoring: the anchors nearest to the mood, the nearest at
    full strength. Strength fades fast, so one feeling leads instead of an average of all of them."""
    ranked = rank(m, [{**a, "id": f"{a['hue']:03d}"} for a in (library().get("colour") or {}).get("anchors") or []])
    if not ranked:
        return []
    top = ranked[0][0]
    return [(a["hue"] / 360, float(a.get("sat", 0.7)), round(math.exp(-(top - s) * 14), 3)) for s, a in ranked[:4]]


def says(hue_deg: float) -> str:
    """The nearest anchor's words for a hue ("teal: cool, clear")."""
    anchors = (library().get("colour") or {}).get("anchors") or []
    if not anchors:
        return ""
    return min(anchors, key=lambda a: min(abs(a["hue"] - hue_deg), 360 - abs(a["hue"] - hue_deg))).get("says", "")


def palette(look: dict, m: dict, brand: tuple[str, ...] = ()) -> dict:
    """The reel's colours from what was measured on its frames and what its mood asks for: `accent`, `deep` (the same hue,
    dark: labels and dark type), `light` (the white of this reel, tinted), `on_accent`, `on_deep`."""
    from reels import look as L

    band = [(L.hexrgb(b["rgb"]), float(b["share"])) for b in look.get("band") or []]
    backdrop = L.hexrgb(look["backdrop"]) if look.get("backdrop") else None
    tone = look.get("tone") or "neutral"
    accent = look.get("accent") or "#FFD400"
    if band:
        accent = L.accent_for(band, brand=brand, backdrop=backdrop, halo=look.get("halo"), pull=colour_pull(m),
                              weight=float((library().get("colour") or {}).get("pull", 2.6)))[0]
    th = L.theme_for(accent, tone)
    h, s, _ = L._hsv(L.hexrgb(accent))
    # Pure white beside a warm, soft picture looks like a subtitle. The light ink takes a breath of the accent's hue when
    # that is warm, of the footage's own temperature when it is not.
    warm = float(m.get("warmth", 0.0)) + (0.3 if tone == "warm" else -0.3 if tone == "cool" else 0.0)
    light = L.hsv_hex(42 / 360, 0.05 + 0.05 * min(warm, 1.0), 1.0) if warm > 0.15 else \
        L.hsv_hex(212 / 360, 0.04, 1.0) if warm < -0.35 else "#FFFFFF"
    ink = L.hsv_hex(h, min(0.85, s + 0.25), 0.22)                      # dark type on a bright wall: the accent's own dark
    on = L.INK if L.contrast(L.hexrgb(L.INK), L.hexrgb(accent)) >= L.contrast((255, 255, 255), L.hexrgb(accent)) else "#FFFFFF"
    return {"accent": accent, "deep": th["deep"], "light": light, "ink": ink, "on_accent": on, "on_deep": th["on_deep"]}


# --- text motion and ink -----------------------------------------------------------------------------------------------

def enters(kind: str) -> list[dict]:
    return [e for e in library().get("enters") or [] if kind in (e.get("for") or ["hero"])]


def option(group: str, oid: str | None) -> dict | None:
    return next((o for o in library().get(group) or [] if o.get("id") == oid), None)


def direct(m: dict, look: dict | None, *, signals=(), brand: tuple[str, ...] = ()) -> dict:
    """The reel's art block (written into the plan's `style.art`; Speech Design and the lockup page read it)."""
    look = look or {}
    dark = float(look.get("luma") if look.get("luma") is not None else 0.4) < 0.42
    inks = [i for i in library().get("inks") or [] if "dark" not in (i.get("needs") or []) or dark]
    n = int((library().get("variety") or {}).get("hero_enters", 3))
    heroes = [o["id"] for _, o in rank(m, enters("hero"))]
    # The reel's range: its two nearest entrances, plus one that a leaned phrase (a peak said loud) would ask for.
    ph = library().get("phrase") or {}
    peak = lean(m, (ph.get("arc") or {}).get("peak"), (ph.get("delivery") or {}).get("loud"), k=float(ph.get("lean", 0.55)))
    loud = [o["id"] for _, o in rank(peak, enters("hero"))]
    picked = list(dict.fromkeys(heroes[:max(n - 1, 1)] + [next((x for x in loud if x not in heroes[:max(n - 1, 1)]), heroes[0])]))
    edited = {"edited_source", "dialogue"} & set(signals or ())       # many shots: one wall measurement says nothing
    return {"mood": m, "palette": palette(look, m, brand), "word_enter": rank(m, enters("word"))[0][1]["id"],
            "hero_enters": picked[:n], "exit": rank(m, library().get("exits") or [])[0][1]["id"],
            "ink": rank(m, inks)[0][1]["id"],
            "light_wall": bool(float(look.get("wall_luma") or 0.0) >= LIGHT_WALL and not edited)}


def for_phrase(art: dict, phrase: dict, arc: str, text: str, last: str | None = None) -> tuple[str, dict]:
    """(hero entrance id, the phrase's own mood). From the reel's few entrances, the one nearest to this phrase; never the
    one the design before it used when another is nearly as near. Letter by letter only for Latin letters."""
    ph = library().get("phrase") or {}
    m = lean(art.get("mood") or {}, (ph.get("feelings") or {}).get(phrase.get("feeling") or ""),
             (ph.get("delivery") or {}).get(phrase.get("delivery") or ""), (ph.get("arc") or {}).get(arc),
             k=float(ph.get("lean", 0.55)))
    joined = any("\u0900" <= c <= "\u0d7f" for c in text)
    pool = [option("enters", i) for i in art.get("hero_enters") or []]
    pool = [o for o in pool if o and not (o.get("by") == "letter" and (joined or len(text) > 16))]
    ranked = rank(m, pool or [option("enters", "blur-rise") or {"id": "blur-rise"}])
    margin = float((library().get("variety") or {}).get("near", 0.1))
    pick = ranked[0]
    if last and pick[1]["id"] == last:
        pick = next((r for r in ranked[1:] if ranked[0][0] - r[0] <= margin), pick)
    return pick[1]["id"], m


def ink_for(art: dict, voice: dict, face: dict) -> str:
    """The accented hero's ink: the reel's, unless this face cannot carry it (an outline needs body)."""
    ink = option("inks", art.get("ink")) or {"id": "solid"}
    if "heavy" in (ink.get("needs") or []) and float((face_feel(face.get("file")) or {}).get("weight", 0)) < 0.5:
        return "solid"
    return ink["id"]


@lru_cache(maxsize=64)
def face_feel(file: str | None) -> dict | None:
    from reels.render.fonts import available

    return next((f.get("feel") for f in available() if f.get("file") == file), None)


# --- transitions ------------------------------------------------------------------------------------------------------

def transition_affinity(m: dict | None, family: str) -> float:
    """-1..1: how much a mood likes a transition family (0 when either says nothing)."""
    feel = (library().get("transition_families") or {}).get(family)
    if not m or not feel:
        return 0.0
    return max(-1.0, min(1.0, sum(float(m.get(a, 0)) * float(v) for a, v in feel.items())))


# --- checking -----------------------------------------------------------------------------------------------------------

CSS_OK = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .,:;%()-+{}")


def validate(lib: dict | None = None) -> list[str]:
    lib = library() if lib is None else lib
    ax, errs = set(lib.get("axes") or []), []
    if not ax:
        return ["art direction: library/creative/art_direction.yaml has no axes"]

    def feels(where: str, f: dict | None) -> None:
        for a, v in (f or {}).items():
            if a not in ax:
                errs.append(f"art direction {where}: unknown axis {a!r}")
            elif not isinstance(v, (int, float)) or abs(v) > 1.5:
                errs.append(f"art direction {where}: {a} must be a number from -1 to 1")
    from reels.plan.phrases import FEELINGS
    from reels.refs.profile import SIGNALS

    for group, rows in (lib.get("evidence") or {}).items():
        for name, f in (rows or {}).items():
            feels(f"evidence.{group}.{name}", f)
            if group == "signals" and name not in SIGNALS:
                errs.append(f"art direction: {name!r} is not a profile signal")
            if group == "feelings" and name not in FEELINGS:
                errs.append(f"art direction: {name!r} is not a phrase feeling")
    for group in ("enters", "exits", "inks"):
        seen = set()
        for o in lib.get(group) or []:
            oid = o.get("id")
            if not oid or oid in seen:
                errs.append(f"art direction {group}: every entry needs its own id ({oid!r})")
            seen.add(oid)
            feels(f"{group}.{oid}", o.get("feel"))
            css = " ".join(str(o.get(k) or "") for k in ("from", "to", "frames", "ease"))
            if not set(css) <= CSS_OK or "url" in css:
                errs.append(f"art direction {group}.{oid}: only plain CSS declarations")
            if group == "enters" and not (o.get("from") or o.get("frames")):
                errs.append(f"art direction enters.{oid}: needs `from` or `frames`")
            if group != "inks" and not (isinstance(o.get("ms"), int) and 0 < o["ms"] <= 900):
                errs.append(f"art direction {group}.{oid}: ms must be 1-900")
    for a in (lib.get("colour") or {}).get("anchors") or []:
        feels(f"colour {a.get('hue')}", a.get("feel"))
    for fam, f in (lib.get("transition_families") or {}).items():
        feels(f"transition_families.{fam}", f)
    from reels.render.fonts import available

    for f in available():
        feels(f"font {f['file']}", f.get("feel"))
        if not f.get("feel"):
            errs.append(f"font {f['file']}: say how it feels (`feel` in fonts/catalog.yaml), or no mood can choose it")
    return errs


def describe(art: dict) -> str:
    m = art.get("mood") or {}
    words = {"energy": ("still", "driving"), "weight": ("delicate", "heavy"), "drama": ("matter-of-fact", "cinematic"),
             "warmth": ("cool", "warm"), "play": ("serious", "playful"), "polish": ("raw", "refined")}
    said = [words[a][v > 0] for a, v in sorted(m.items(), key=lambda t: -abs(t[1])) if abs(v) >= 0.2 and a in words]
    return ", ".join(said[:4]) or "neutral"
