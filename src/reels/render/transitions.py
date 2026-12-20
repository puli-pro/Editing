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

from dataclasses import dataclass

FPS = 30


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


CATALOG: dict[str, Transition] = {t.id: t for t in (
    Transition("cut", "Hard cut", "none", 0, 0, 0, "the default: nothing to say about the change", "transition-snap-on-punchline"),
    Transition("ease", "Eased framing glide", "glide", 0, 0, 0, "the same thought carries on; the framing glides",
               "transition-eased-zoom-glide"),
    Transition("flash", "Theme-colour flash", "colour", 3, 3, 3, "a chapter turn or a surprise, in the reel's own colour",
               "transition-flash-into-chapter", loud=True),
    Transition("flash-white", "White flash", "colour", 3, 2, 2, "one bright impact: a reveal, a number that lands",
               "transition-flash-white", loud=True),
    Transition("dip-black", "Dip to black", "colour", 1, 6, 6, "time or place changes in a story; a breath between chapters",
               "transition-dip-to-black"),
    Transition("blur", "Focus pull", "blur", 1, 6, 3, "a soft change of subject; the next thought comes into focus",
               "transition-focus-pull"),
    Transition("zoom-blur", "Zoom blur", "motion", 3, 6, 4, "energy into the next idea on a topic turn",
               "transition-zoom-blur"),
    Transition("crash-zoom", "Crash zoom", "motion", 2, 5, 0, "the next line lands hard: a payoff, a punchline",
               "transition-crash-zoom"),
    Transition("whip-left", "Whip left", "motion", 3, 5, 4, "moving on: the next step or the next item in a list",
               "transition-whip-slide"),
    Transition("whip-right", "Whip right", "motion", 3, 5, 4, "moving back or across: a comparison, the other side",
               "transition-whip-slide"),
    Transition("whip-up", "Whip up", "motion", 3, 5, 4, "rising: a result, a level up, a bigger claim",
               "transition-whip-slide"),
    Transition("glitch", "Static glitch", "texture", 3, 4, 2, "a warning, a mistake, something broken",
               "transition-glitch-static", loud=True),
    Transition("rgb-split", "Channel split", "texture", 2, 3, 2, "a quick jolt: a twist, a correction, a hard fact",
               "transition-rgb-split"),
    Transition("exposure", "Light burn", "light", 2, 6, 4, "a reveal or a memory: the picture overexposes and settles",
               "transition-light-burn", loud=True),
    Transition("colour-bloom", "Colour bloom", "light", 1, 9, 0, "from then to now, from the problem to the fix: colour returns",
               "transition-colour-bloom"),
    Transition("iris", "Iris", "light", 1, 8, 6, "a reveal or an ending, framed like a lens closing and opening",
               "transition-iris-reveal"),
    Transition("shake", "Impact shake", "motion", 3, 8, 0, "a hit: a shocking number, a strong statement",
               "motion-camera-shake-impact", loud=True),
)}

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
    return ""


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
    return ""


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
