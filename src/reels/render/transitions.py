"""Typed transitions at a cut, on stock FFmpeg, without moving a single frame.

Every transition here is an in-place effect: the last frames of the outgoing shot and the first frames of the incoming
shot are treated, and nothing overlaps. So the frame count, the cut point and the speech stay exactly where the plan
put them (an xfade would overlap two shots and retime the voice). The audio is never touched.

A transition belongs to the cut INTO a segment: `segment.transition = "whip-left"` treats the tail of the segment
before it and the head of this one. Each one has a meaning (library/playbook/pacing.yaml cuts, rules.yaml: "a hard cut
is the default; a transition must say time, space, direction, mood or a deliberate reveal"); the planner that picks
them is plan/transitions.py.

Junctions are whole frames: a window is n frames, from frame 0 (head) or frame F-n (tail), so a browser-rendered
overlay on top never meets a half-treated frame.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import lru_cache

FPS = 30
CATALOG_FILE = "library/creative/transitions.yaml"


@dataclass(frozen=True)
class Transition:
    id: str
    name: str
    family: str            # none | glide | colour | light | blur | motion | texture
    energy: int            # 0 invisible .. 3 loud
    head: int              # frames treated at the start of the incoming shot
    tail: int              # frames treated at the end of the outgoing shot
    intent: str            # what it says to the viewer (the reason it may be used)
    technique: str         # the library technique it builds (library/techniques/*.yaml)
    loud: bool = False     # counts against the per-reel budget of loud moments
    sound: str | None = None             # sfx role the cut gets (plan/sfx.py)
    builtin: bool = False                # built by hand below; otherwise from `recipe`
    recipe: dict = field(default_factory=dict, hash=False, compare=False)   # {head: [steps], tail: [steps]}
    means: dict = field(default_factory=dict, hash=False, compare=False)    # {meaning: [energy bands]}


@lru_cache(maxsize=1)
def library() -> dict:
    """library/creative/transitions.yaml: {transitions, menu, cues}. The one place transitions are declared."""
    from reels.paths import find_repo_root
    from reels.project import load_yaml

    return load_yaml(find_repo_root() / CATALOG_FILE) or {}


def _load() -> dict[str, Transition]:
    out: dict[str, Transition] = {}
    for e in library().get("transitions") or []:
        out[str(e["id"])] = Transition(
            id=str(e["id"]), name=str(e.get("name", e["id"])), family=str(e.get("family", "motion")),
            energy=int(e.get("energy", 1)), head=int(e.get("head", 0)), tail=int(e.get("tail", 0)),
            intent=str(e.get("intent", "")), technique=str(e.get("technique", "")), loud=bool(e.get("loud", False)),
            sound=e.get("sound"), builtin=bool(e.get("builtin", False)), recipe=dict(e.get("recipe") or {}),
            means=dict(e.get("means") or {}))
    return out


CATALOG: dict[str, Transition] = _load()

# Direction of travel as the share of the frame the sampling window moves per unit (x right, y down), and the blur angle.
# Sampling further right shows the picture moving left.
# The window zooms in (up to WHIP_ZOOM) as it slides, on the same eased ramp, and never slides further than that zoom's
# margin (z / (2(1+z)) >= 0.115 of the frame at full travel), so no edge of the frame ever shows; the blur sells speed.
WHIP_ZOOM, WHIP_SHIFT = "0.30", 0.11
WHIPS = {"whip-left": ((1, 0), 0), "whip-right": ((-1, 0), 0), "whip-up": ((0, 1), 90)}

TYPED = tuple(t for t in CATALOG if t not in ("cut", "ease"))
IDS = tuple(CATALOG)


def get(tid: str | None) -> Transition:
    return CATALOG.get(str(tid or "ease"), CATALOG["ease"])


def _window(a: int, b: int) -> str:
    """Timeline gate for frames a..b-1 of the segment (t is seconds into the segment)."""
    return f"enable='gte(t,{a / FPS:.4f})*lt(t,{b / FPS:.4f})'"


def _steps(filt: str, values: list, start: int) -> str:
    """One filter per frame: `filt` formatted with each value, gated to its frame. For filters whose strength cannot
    be an expression of time (blur radius, channel offsets)."""
    return "".join(f",{filt.format(v=v)}:{_window(start + i, start + i + 1)}" for i, v in enumerate(values) if v)


def _ramp(n: int, start: int, rising: bool, ease: str = "out") -> str:
    """0..1 progress over n frames from `start`, as an expression of the input frame number `in` (perspective) and
    eased so motion decelerates into rest (out) or accelerates away (in)."""
    p = f"min(1,max(0,(in-{start})/{max(n - 1, 1)}))"
    shaped = f"(1-pow(1-{p},3))" if ease == "out" else f"pow({p},3)"
    return shaped if rising else f"(1-{shaped})"


def _perspective(z: str, dx: str = "0", dy: str = "0", a: int = 0, b: int = 0) -> str:
    """A zoom of (1+z) and a shift (dx, dy as shares of the frame) via the four source corners. z, dx, dy are
    expressions of `in`. Gated to frames a..b-1 so the rest of the shot is never resampled."""
    inset_x, inset_y = f"(W*({z})/(2*(1+({z}))))", f"(H*({z})/(2*(1+({z}))))"
    sx, sy = f"(W*({dx}))", f"(H*({dy}))"
    x0, x1 = f"{inset_x}+{sx}", f"W-{inset_x}+{sx}"
    y0, y2 = f"{inset_y}+{sy}", f"H-{inset_y}+{sy}"
    return (f",perspective=x0='{x0}':y0='{y0}':x1='{x1}':y1='{y0}':x2='{x0}':y2='{y2}':x3='{x1}':y3='{y2}'"
            f":interpolation=linear:eval=frame:{_window(a, b)}")


def head_chain(tid: str, colour: str | None = None) -> str:
    """Filters for the first frames of the incoming shot."""
    t = get(tid)
    n = t.head
    if n == 0:
        return ""
    if tid == "flash":
        return f",fade=t=in:st=0:d={n / FPS:.1f}:color={_c(colour)}" if colour else ""
    if tid == "flash-white":
        return f",fade=t=in:st=0:d={n / FPS:.4f}:color=white"
    if tid == "dip-black":
        return f",fade=t=in:st=0:d={n / FPS:.4f}:color=black"
    if tid == "blur":
        return _steps("gblur=sigma={v}", [40, 28, 18, 10, 5, 2][:n], 0)
    if tid == "zoom-blur":
        return _perspective(f"0.28*{_ramp(n, 0, False)}", a=0, b=n) + _steps("gblur=sigma={v}", [16, 10, 6, 3], 0)
    if tid == "crash-zoom":
        return _perspective(f"0.18*{_ramp(n, 0, False)}", a=0, b=n)
    if tid in WHIPS:
        # The picture travels the way the whip points: it arrives from the opposite side and decelerates into place.
        (ux, uy), angle = WHIPS[tid]
        rest = _ramp(n, 0, False)
        move = _perspective(f"{WHIP_ZOOM}*{rest}", dx=f"{-ux * WHIP_SHIFT}*{rest}", dy=f"{-uy * WHIP_SHIFT}*{rest}", a=0, b=n)
        return move + _steps(f"dblur=angle={angle}:radius={{v}}", [90, 55, 28, 12, 4][:n], 0)
    if tid == "glitch":
        return (_steps("rgbashift=rh={v}:bh=-{v}:gv={v}", [28, -18, 12, -6][:n], 0)
                + f",noise=alls=34:allf=t:{_window(0, n - 1)}"
                + _perspective("0.03", dx="0.02*(1-2*mod(in,2))", a=0, b=n - 1))
    if tid == "rgb-split":
        return _steps("rgbashift=rh={v}:bh=-{v}", [22, 12, 5][:n], 0)
    if tid == "exposure":
        p = f"max(0,1-t/{n / FPS:.4f})"
        return f",eq=brightness='0.42*{p}*{p}':contrast='1-0.25*{p}':eval=frame:{_window(0, n)}"
    if tid == "colour-bloom":
        p = f"min(1,t/{n / FPS:.4f})"
        return f",eq=saturation='{p}*{p}':brightness='0.06*(1-{p})':eval=frame:{_window(0, n)}"
    if tid == "iris":
        return (f",vignette=angle='PI/2.2*max(0,1-t/{n / FPS:.4f})':eval=frame:{_window(0, n)}"
                f",fade=t=in:st=0:d={3 / FPS:.4f}:color=black")
    if tid == "shake":
        decay = _ramp(n, 0, False, "in")          # the zoom margin (0.12) shrinks with the shake, so no edge shows
        amp = f"0.05*{decay}"
        return _perspective(f"0.12*{decay}", dx=f"{amp}*sin(in*2.6)", dy=f"{amp}*0.6*cos(in*3.3)", a=0, b=n)
    return recipe_chain(t, "head", n, 0, n, colour)


def tail_chain(tid: str, frames: int, colour: str | None = None) -> str:
    """Filters for the last frames of the outgoing shot (`frames` = the shot's length in frames)."""
    t = get(tid)
    n = min(t.tail, max(frames - 1, 0))
    if n == 0:
        return ""
    a = frames - n
    st = a / FPS
    if tid == "flash":
        return f",fade=t=out:st={st:.4f}:d={n / FPS:.1f}:color={_c(colour)}" if colour else ""
    if tid == "flash-white":
        return f",fade=t=out:st={st:.4f}:d={n / FPS:.4f}:color=white"
    if tid == "dip-black":
        return f",fade=t=out:st={st:.4f}:d={n / FPS:.4f}:color=black"
    if tid == "blur":
        return _steps("gblur=sigma={v}", [8, 20, 36][-n:], a)
    if tid == "zoom-blur":
        return _perspective(f"0.22*{_ramp(n, a, True, 'in')}", a=a, b=frames) + _steps("gblur=sigma={v}", [3, 7, 12, 16][-n:], a)
    if tid in WHIPS:
        (ux, uy), angle = WHIPS[tid]
        go = _ramp(n, a, True, "in")
        move = _perspective(f"{WHIP_ZOOM}*{go}", dx=f"{ux * WHIP_SHIFT}*{go}", dy=f"{uy * WHIP_SHIFT}*{go}", a=a, b=frames)
        return move + _steps(f"dblur=angle={angle}:radius={{v}}", [10, 30, 60, 90][-n:], a)
    if tid == "glitch":
        return _steps("rgbashift=rh={v}:bh=-{v}", [10, -20][-n:], a)
    if tid == "rgb-split":
        return _steps("rgbashift=rh={v}:bh=-{v}", [6, 14][-n:], a)
    if tid == "exposure":
        p = f"max(0,(t-{st:.4f})/{n / FPS:.4f})"
        return f",eq=brightness='0.38*{p}*{p}':eval=frame:{_window(a, frames)}"
    if tid == "iris":
        return (f",vignette=angle='PI/2.2*min(1,max(0,(t-{st:.4f})/{n / FPS:.4f}))':eval=frame:{_window(a, frames)}"
                f",fade=t=out:st={(frames - 3) / FPS:.4f}:d={3 / FPS:.4f}:color=black")
    return recipe_chain(t, "tail", n, a, frames, colour)


# The worst frame aspect a rotation must cover (9:16 portrait): a turn of a degrees needs a zoom of
# cos(a) + sin(a) * 16/9 - 1 so no black corner ever shows.
ASPECT = 16 / 9
PRIMITIVES = ("fade", "blur", "dblur", "zoom", "slide", "rotate", "rgbshift", "noise", "brightness", "saturation",
              "vignette", "shake")


def _t_progress(n: int, a: int, side: str, ease: str | None) -> str:
    """Strength 0..1 of a time-based effect (eq, vignette, rotate): falls to rest on the head, builds on the tail."""
    q = f"min(1,max(0,(t-{a / FPS:.4f})/{max(n - 1, 1) / FPS:.4f}))"
    if side == "head":
        return f"pow(1-{q},3)" if (ease or "out") == "out" else f"(1-pow({q},3))"
    return f"pow({q},3)" if (ease or "in") == "in" else f"(1-pow(1-{q},3))"


def _step(kind: str, o: dict, side: str, n: int, a: int, b: int, colour: str | None) -> str:
    """One primitive move over frames a..b-1 of the segment (see library/creative/transitions.yaml)."""
    head = side == "head"
    ramp = _ramp(n, a, not head, str(o.get("ease") or ("out" if head else "in")))
    if kind == "fade":
        c = {"black": "black", "white": "white"}.get(str(o.get("colour", "black")))
        c = c or (_c(colour) if colour else None)
        if not c:
            return ""
        return f",fade=t={'in' if head else 'out'}:st={a / FPS:.4f}:d={n / FPS:.4f}:color={c}"
    if kind in ("blur", "dblur", "rgbshift"):
        vals = [v for v in (o.get("sigma") or o.get("radius") or o.get("values") or [])]
        vals = vals[:n] if head else vals[-n:]
        start = a if head else b - len(vals)
        if kind == "blur":
            return _steps("gblur=sigma={v}", vals, start)
        if kind == "dblur":
            return _steps(f"dblur=angle={int(o.get('angle', 0))}:radius={{v}}", vals, start)
        return _steps("rgbashift=rh={v}:bh=-{v}", vals, start)
    if kind == "zoom":
        return _perspective(f"{float(o.get('amount', 0.15))}*{ramp}", a=a, b=b)
    if kind == "slide":
        sign = -1 if head else 1       # the head arrives from the far side; the tail leaves toward the direction
        sh = float(o.get("shift", 0.11))
        dx, dy = float(o.get("dx", 1)) * sh * sign, float(o.get("dy", 0)) * sh * sign
        return _perspective(f"{float(o.get('zoom', 0.3))}*{ramp}", dx=f"{dx}*{ramp}", dy=f"{dy}*{ramp}", a=a, b=b)
    if kind == "rotate":
        deg = float(o.get("degrees", 8))
        rad = math.radians(abs(deg))
        cover = max(float(o.get("zoom", 0)), math.cos(rad) + math.sin(rad) * ASPECT - 1)
        p = _t_progress(n, a, side, o.get("ease"))
        return (f",rotate=a='{math.radians(deg):.5f}*{p}':c=black:ow=iw:oh=ih:{_window(a, b)}"
                + _perspective(f"{cover:.4f}*{ramp}", a=a, b=b))
    if kind == "noise":
        return f",noise=alls={int(o.get('strength', 30))}:allf=t:{_window(a, b)}"
    if kind == "brightness":
        p = _t_progress(n, a, side, o.get("ease"))
        return f",eq=brightness='{float(o.get('peak', 0.3))}*{p}':eval=frame:{_window(a, b)}"
    if kind == "saturation":
        if not head:
            return ""
        p = f"min(1,(t-{a / FPS:.4f})/{n / FPS:.4f})"
        return f",eq=saturation='{p}*{p}':eval=frame:{_window(a, b)}"
    if kind == "vignette":
        p = _t_progress(n, a, side, o.get("ease"))
        return f",vignette=angle='{float(o.get('angle', 1.4))}*{p}':eval=frame:{_window(a, b)}"
    if kind == "shake":
        amp, z = float(o.get("amp", 0.05)), float(o.get("zoom", 0.12))
        return _perspective(f"{z}*{ramp}", dx=f"{amp}*{ramp}*sin(in*2.6)", dy=f"{amp}*0.6*{ramp}*cos(in*3.3)", a=a, b=b)
    raise ValueError(f"unknown transition primitive {kind!r} (one of {', '.join(PRIMITIVES)})")


def recipe_chain(t: Transition, side: str, n: int, a: int, b: int, colour: str | None = None) -> str:
    """Filters for a library transition composed from primitives (`recipe: {head: [...], tail: [...]}`)."""
    if n <= 0:
        return ""
    out = ""
    for st in (t.recipe or {}).get(side) or []:
        for kind, opts in (st or {}).items():
            out += _step(str(kind), dict(opts or {}), side, n, a, b, colour)
    return out


def validate_library() -> list[str]:
    """Problems in library/creative/transitions.yaml (`reels creative check`, tests)."""
    errs = []
    lib = library()
    ids = set(CATALOG)
    for e in lib.get("transitions") or []:
        tid = e.get("id")
        if not tid or not e.get("technique") or not e.get("intent"):
            errs.append(f"transition {tid!r}: needs id, intent and technique")
        if not e.get("builtin") and not e.get("recipe"):
            errs.append(f"transition {tid!r}: not builtin, so it needs a recipe")
        for side, steps in (e.get("recipe") or {}).items():
            if side not in ("head", "tail"):
                errs.append(f"transition {tid!r}: recipe side {side!r} is not head or tail")
            for st in steps or []:
                for kind in (st or {}):
                    if kind not in PRIMITIVES:
                        errs.append(f"transition {tid!r}: unknown primitive {kind!r}")
        for m, bands in (e.get("means") or {}).items():
            if m not in (lib.get("menu") or {}):
                errs.append(f"transition {tid!r}: means {m!r} is not a meaning in the menu")
            if any(bd not in ("high", "mid", "low") for bd in bands or []):
                errs.append(f"transition {tid!r}: bands must be high, mid or low")
    for m, bands in (lib.get("menu") or {}).items():
        for bd, opts in (bands or {}).items():
            errs += [f"menu {m}.{bd}: unknown transition {o!r}" for o in opts or [] if o not in ids]
    return errs


def _c(colour: str | None) -> str:
    return "0x" + str(colour or "#FFFFFF").lstrip("#")


def chain(segments: list, k: int, colour: str | None = None) -> str:
    """Every transition filter on segment k's picture: the head of the cut into it, the tail of the cut out of it."""
    out = ""
    if k > 0:
        out += head_chain(getattr(segments[k], "transition", "ease"), colour)
    if k + 1 < len(segments):
        s = segments[k]
        frames = getattr(s, "frames", None) or round(s.duration * FPS)
        out += tail_chain(getattr(segments[k + 1], "transition", "ease"), frames, colour)
    return out


def windows(segments: list[dict], pad: float = 0.0) -> list[tuple[float, float]]:
    """Output-time windows where a typed transition treats the picture (QA excludes them from flicker checks)."""
    out, t = [], 0.0
    starts = []
    for s in segments:
        starts.append(t)
        t += float(s.get("duration") or 0)
    for k, s in enumerate(segments):
        tr = get(s.get("transition"))
        if k == 0 or tr.id in ("cut", "ease"):
            continue
        at = starts[k]
        out.append((at - tr.tail / FPS - pad, at + tr.head / FPS + pad))
    return out
