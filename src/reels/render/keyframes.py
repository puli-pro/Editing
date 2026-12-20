"""Keyframes: one engine for every value that changes over time (zoom, pan, rotation, opacity, crop, playback speed).

A track is a list of keyframes (time, value, easing). The easing of a keyframe shapes the move INTO it: a key
`{"at": "w_0042", "value": 1.12, "ease": "ease-out"}` arrives at 1.12 on that word, fast at first and settling.
The first key's easing is unused (nothing comes before it); before the first key and after the last the value holds.

Easing curves are data (library/creative/easings.yaml): a family (linear, power, sine, expo, back, elastic, hold or
bezier) and its parameters. Every family compiles to an exact FFmpeg expression except `bezier`, which is sampled
into short straight pieces (12 by default, closer than a frame's worth of error at any length a reel uses). The same
curve is evaluated in Python (`Track.value`), so planners, QA and the render all see one motion.

Where it is used:
- render/graph.py: zoom, pan (x, y) and rotation of a talking-head segment, inside the 2x zoompan canvas
- render/graph.py insert_chains: x/y drift and opacity of an overlay, time remap (speed ramps) of a stage clip
- render/run.py: a segment's `keyframes` or named `move` (library/creative/motion_moves.yaml) from edit_plan.json
- enhance/stability.py: the crop path that steadies a shaky take (piecewise, compiled as a balanced tree)

Times in edit_plan.json are never seconds (hard rule 2): a key's `at` is "start", "end", a share of the window
("40%") or a word ID (the word's start; {"word": "w_0042", "edge": "end"} for its end). `resolve_at` turns them into
seconds inside the window right before rendering.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import lru_cache

EASINGS_FILE = "library/creative/easings.yaml"
FAMILIES = ("linear", "power", "sine", "expo", "back", "elastic", "hold", "bezier")
MODES = ("in", "out", "in-out")
BEZIER_PIECES = 12

# The four everyone knows, so a plan written without the library file still renders.
BUILTIN = {
    "linear": {"family": "linear"},
    "ease-in": {"family": "power", "mode": "in", "p": 2},
    "ease-out": {"family": "power", "mode": "out", "p": 2},
    "ease-in-out": {"family": "sine", "mode": "in-out"},
    "hold": {"family": "hold"},
}


# ---- the library ---------------------------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def library() -> dict[str, dict]:
    """{easing id: spec} from library/creative/easings.yaml over the built-ins."""
    out = {k: dict(v) for k, v in BUILTIN.items()}
    try:
        from reels.paths import find_repo_root
        from reels.project import load_yaml

        data = load_yaml(find_repo_root() / EASINGS_FILE) or {}
    except Exception:                       # no repo (a unit test elsewhere): the built-ins are enough
        data = {}
    for e in data.get("easings") or []:
        if e.get("id"):
            out[str(e["id"])] = {k: v for k, v in e.items() if k != "id"}
    return out


def ids() -> tuple[str, ...]:
    return tuple(library())


def spec_of(ease: str | dict | None) -> dict:
    if isinstance(ease, dict):
        return ease
    lib = library()
    if ease is None or ease == "":
        return lib["ease-in-out"]
    if ease not in lib:
        raise ValueError(f"unknown easing {ease!r} (have: {', '.join(lib)})")
    return lib[ease]


def validate_spec(eid: str, spec: dict) -> list[str]:
    fam = spec.get("family")
    if fam not in FAMILIES:
        return [f"easing {eid}: family must be one of {', '.join(FAMILIES)}"]
    errs = []
    if fam in ("power", "sine", "expo", "back", "elastic") and spec.get("mode", "in-out") not in MODES:
        errs.append(f"easing {eid}: mode must be in, out or in-out")
    if fam == "power" and not (isinstance(spec.get("p", 2), (int, float)) and 1 <= float(spec.get("p", 2)) <= 6):
        errs.append(f"easing {eid}: p must be 1-6")
    if fam == "back" and not (0 <= float(spec.get("overshoot", 1.70158)) <= 4):
        errs.append(f"easing {eid}: overshoot must be 0-4")
    if fam == "bezier":
        pts = spec.get("points")
        if not (isinstance(pts, list) and len(pts) == 4 and all(isinstance(v, (int, float)) for v in pts)
                and 0 <= pts[0] <= 1 and 0 <= pts[2] <= 1):
            errs.append(f"easing {eid}: points must be [x1, y1, x2, y2] with x1 and x2 in 0-1 (CSS cubic-bezier)")
    return errs


# ---- one curve: Python and FFmpeg ----------------------------------------------------------------------------------

def _bezier(points, u: float) -> float:
    """CSS cubic-bezier(x1, y1, x2, y2) at progress u: solve x(s) = u by bisection, return y(s)."""
    x1, y1, x2, y2 = (float(v) for v in points)

    def bx(s):
        return 3 * (1 - s) ** 2 * s * x1 + 3 * (1 - s) * s * s * x2 + s ** 3

    def by(s):
        return 3 * (1 - s) ** 2 * s * y1 + 3 * (1 - s) * s * s * y2 + s ** 3

    lo, hi = 0.0, 1.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if bx(mid) < u:
            lo = mid
        else:
            hi = mid
    return by((lo + hi) / 2)


def curve(ease: str | dict | None, u: float) -> float:
    """Eased progress (0 at u=0, 1 at u=1; back and elastic overshoot in between)."""
    u = min(max(u, 0.0), 1.0)
    s = spec_of(ease)
    fam, mode = s.get("family"), s.get("mode", "in-out")
    if fam == "linear":
        return u
    if fam == "hold":
        return 1.0 if u >= 1.0 else 0.0
    if fam == "bezier":
        return _bezier(s["points"], u)
    if fam == "power":
        p = float(s.get("p", 2))
        if mode == "in":
            return u ** p
        if mode == "out":
            return 1 - (1 - u) ** p
        return 2 ** (p - 1) * u ** p if u < 0.5 else 1 - (-2 * u + 2) ** p / 2
    if fam == "sine":
        if mode == "in":
            return 1 - math.cos(u * math.pi / 2)
        if mode == "out":
            return math.sin(u * math.pi / 2)
        return (1 - math.cos(math.pi * u)) / 2
    if fam == "expo":
        n = 1 - 2 ** -10
        if mode == "in":
            return (2 ** (10 * u - 10) - 2 ** -10) / n
        if mode == "out":
            return (1 - 2 ** (-10 * u)) / n
        return (2 ** (20 * u - 10) / 2 if u < 0.5 else (2 - 2 ** (-20 * u + 10)) / 2)
    if fam == "back":
        c1 = float(s.get("overshoot", 1.70158))
        c3 = c1 + 1
        if mode == "in":
            return c3 * u ** 3 - c1 * u ** 2
        if mode == "out":
            return 1 + c3 * (u - 1) ** 3 + c1 * (u - 1) ** 2
        c2 = c1 * 1.525
        return ((2 * u) ** 2 * ((c2 + 1) * 2 * u - c2)) / 2 if u < 0.5 else \
            ((2 * u - 2) ** 2 * ((c2 + 1) * (u * 2 - 2) + c2) + 2) / 2
    if fam == "elastic":
        c4 = 2 * math.pi / 3
        if u in (0.0, 1.0):
            return u
        if mode == "in":
            return -(2 ** (10 * u - 10)) * math.sin((u * 10 - 10.75) * c4)
        if mode == "out":
            return 2 ** (-10 * u) * math.sin((u * 10 - 0.75) * c4) + 1
        c5 = 2 * math.pi / 4.5
        return (-(2 ** (20 * u - 10)) * math.sin((20 * u - 11.125) * c5)) / 2 if u < 0.5 else \
            (2 ** (-20 * u + 10) * math.sin((20 * u - 11.125) * c5)) / 2 + 1
    raise ValueError(f"unknown easing family {fam!r}")


def curve_expr(ease: str | dict | None, u: str) -> str:
    """The same curve as an FFmpeg expression of `u` (an expression already clipped to 0-1)."""
    s = spec_of(ease)
    fam, mode = s.get("family"), s.get("mode", "in-out")
    if fam == "linear":
        return f"({u})"
    if fam == "hold":
        return f"gte({u},1)"
    if fam == "bezier":
        xs = [i / BEZIER_PIECES for i in range(BEZIER_PIECES + 1)]
        return piecewise_expr([(x, _bezier(s["points"], x)) for x in xs], u)
    if fam == "power":
        p = float(s.get("p", 2))
        if mode == "in":
            return f"pow({u},{p:g})"
        if mode == "out":
            return f"(1-pow(1-({u}),{p:g}))"
        return f"if(lt({u},0.5),{2 ** (p - 1):g}*pow({u},{p:g}),1-pow(2-2*({u}),{p:g})/2)"
    if fam == "sine":
        if mode == "in":
            return f"(1-cos(({u})*PI/2))"
        if mode == "out":
            return f"sin(({u})*PI/2)"
        return f"(1-cos(PI*({u})))/2"
    if fam == "expo":
        n = 1 - 2 ** -10
        if mode == "in":
            return f"((pow(2,10*({u})-10)-{2 ** -10:.8f})/{n:.8f})"
        if mode == "out":
            return f"((1-pow(2,-10*({u})))/{n:.8f})"
        return f"if(lt({u},0.5),pow(2,20*({u})-10)/2,(2-pow(2,-20*({u})+10))/2)"
    if fam == "back":
        c1 = float(s.get("overshoot", 1.70158))
        c3 = c1 + 1
        if mode == "in":
            return f"({c3:g}*pow({u},3)-{c1:g}*pow({u},2))"
        if mode == "out":
            return f"(1+{c3:g}*pow(({u})-1,3)+{c1:g}*pow(({u})-1,2))"
        c2 = c1 * 1.525
        return (f"if(lt({u},0.5),(pow(2*({u}),2)*(({c2 + 1:g})*2*({u})-{c2:g}))/2,"
                f"(pow(2*({u})-2,2)*(({c2 + 1:g})*(2*({u})-2)+{c2:g})+2)/2)")
    if fam == "elastic":
        if mode == "in":
            return f"if(lte({u},0),0,if(gte({u},1),1,-pow(2,10*({u})-10)*sin((10*({u})-10.75)*2*PI/3)))"
        if mode == "out":
            return f"if(lte({u},0),0,if(gte({u},1),1,pow(2,-10*({u}))*sin((10*({u})-0.75)*2*PI/3)+1))"
        return (f"if(lte({u},0),0,if(gte({u},1),1,if(lt({u},0.5),-pow(2,20*({u})-10)*sin((20*({u})-11.125)*2*PI/4.5)/2,"
                f"pow(2,-20*({u})+10)*sin((20*({u})-11.125)*2*PI/4.5)/2+1)))")
    raise ValueError(f"unknown easing family {fam!r}")


def ass_accel(ease: str | dict | None) -> float:
    """libass's \\t(t1,t2,accel,...): accel > 1 starts slow (ease-in), < 1 starts fast (ease-out). A power curve maps
    exactly; other curves to the power that matches them at the midpoint. In-out curves have no ASS form: 1."""
    s = spec_of(ease)
    fam, mode = s.get("family"), s.get("mode", "in-out")
    if fam in ("linear", "hold", None) or mode == "in-out":
        return 1.0
    if fam == "power":
        p = float(s.get("p", 2))
        return round(p if mode == "in" else 1 / p, 3)
    mid = min(max(curve(s, 0.5), 1e-3), 1 - 1e-3)            # u^a = mid at u = 0.5
    return round(max(0.2, min(5.0, math.log(mid) / math.log(0.5))), 3)


# ---- tracks --------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Key:
    t: float              # seconds (or frames, when the track is compiled for zoompan's `on`) inside the window
    v: float
    ease: str | dict = "ease-in-out"


@dataclass
class Track:
    keys: list[Key] = field(default_factory=list)

    def __post_init__(self):
        self.keys = sorted(self.keys, key=lambda k: k.t)

    @property
    def constant(self) -> bool:
        return len({round(k.v, 6) for k in self.keys}) <= 1

    def value(self, t: float) -> float:
        ks = self.keys
        if not ks:
            return 0.0
        if t <= ks[0].t:
            return ks[0].v
        for a, b in zip(ks, ks[1:]):
            if t <= b.t:
                span = b.t - a.t
                u = (t - a.t) / span if span > 0 else 1.0
                return a.v + (b.v - a.v) * curve(b.ease, u)
        return ks[-1].v

    def extent(self) -> tuple[float, float]:
        """(lowest, highest) value the track reaches, overshoot included (sampled)."""
        if not self.keys:
            return 0.0, 0.0
        t0, t1 = self.keys[0].t, self.keys[-1].t
        vals = [self.value(t0 + (t1 - t0) * i / 200) for i in range(201)] if t1 > t0 else [self.keys[0].v]
        return min(vals), max(vals)

    def expr(self, var: str = "t", scale: float = 1.0) -> str:
        """FFmpeg expression of `var` (t in seconds, `on` in frames: the keys must be in the same unit), times `scale`."""
        ks = self.keys
        if not ks:
            return "0"
        if self.constant:
            return f"{ks[0].v * scale:.5f}"
        out = f"{ks[-1].v * scale:.5f}"
        for a, b in reversed(list(zip(ks, ks[1:]))):
            span = max(b.t - a.t, 1e-6)
            u = f"clip(({var}-{a.t:.4f})/{span:.4f},0,1)"
            seg = f"{a.v * scale:.5f}+{(b.v - a.v) * scale:.5f}*{curve_expr(b.ease, u)}"
            out = f"if(lt({var},{b.t:.4f}),{seg},{out})"
        return f"if(lt({var},{ks[0].t:.4f}),{ks[0].v * scale:.5f},{out})"


def piecewise_expr(points: list[tuple[float, float]], var: str) -> str:
    """Straight lines through (x, y) points as an FFmpeg expression of `var`, built as a balanced tree of if()s so a
    long path (a stabilised take sampled ten times a second) stays shallow (depth log2 n, never n)."""
    pts = sorted(points)
    if not pts:
        return "0"
    if len(pts) == 1:
        return f"{pts[0][1]:.5f}"

    def line(a, b) -> str:
        (x0, y0), (x1, y1) = a, b
        if abs(y1 - y0) < 1e-9:
            return f"{y0:.4f}"
        return f"({y0:.5f}+({y1 - y0:.5f})*(({var})-{x0:.6f})/{max(x1 - x0, 1e-6):.6f})"

    def tree(lo: int, hi: int) -> str:              # pieces lo .. hi-1 (piece i runs pts[i] -> pts[i+1])
        if hi - lo == 1:
            return line(pts[lo], pts[lo + 1])
        mid = (lo + hi) // 2
        return f"if(lt({var},{pts[mid][0]:.6f}),{tree(lo, mid)},{tree(mid, hi)})"

    body = tree(0, len(pts) - 1)
    return f"if(lt({var},{pts[0][0]:.6f}),{pts[0][1]:.5f},if(gte({var},{pts[-1][0]:.6f}),{pts[-1][1]:.5f},{body}))"


# ---- time remap (speed ramps) --------------------------------------------------------------------------------------

SPEED_RANGE = (0.25, 4.0)


def source_time(speed: Track, duration: float, step: float = 1 / 60) -> list[tuple[float, float]]:
    """[(output seconds, source seconds)] for a speed track over [0, duration]: the integral of the speed."""
    pts, src, t = [(0.0, 0.0)], 0.0, 0.0
    n = max(1, int(math.ceil(duration / step)))
    for i in range(n):
        a, b = i * duration / n, (i + 1) * duration / n
        sp = (speed.value(a) + speed.value(b)) / 2
        src += max(SPEED_RANGE[0], min(SPEED_RANGE[1], sp)) * (b - a)
        t = b
        pts.append((round(t, 5), round(src, 5)))
    return pts


def remap_expr(speed: Track, duration: float, pieces: int = 24) -> tuple[str, float]:
    """(setpts expression of the input time T giving the output time, source seconds used). FFmpeg's setpts maps each
    input frame to its output time, so the speed curve's integral is inverted: output = f(source)."""
    pts = source_time(speed, duration)
    total = pts[-1][1]
    picks = [pts[round(i * (len(pts) - 1) / pieces)] for i in range(pieces + 1)]
    inverse = [(s, t) for t, s in picks]                 # source time -> output time (monotone: speed > 0)
    return piecewise_expr(inverse, "T"), total


# ---- from edit_plan.json -------------------------------------------------------------------------------------------

PROPERTIES = {
    # property: (lowest, highest, what it is)
    "zoom": (1.0, 2.0, "scale of the picture inside the frame (1 = as framed)"),
    "x": (-0.25, 0.25, "pan: share of the frame width the picture moves right (needs zoom above 1 to have room)"),
    "y": (-0.25, 0.25, "pan: share of the frame height the picture moves down"),
    "rotate": (-8.0, 8.0, "rotation in degrees, clockwise (the picture grows to keep the corners filled)"),
    "opacity": (0.0, 1.0, "overlays only: how solid the graphic is"),
    "speed": (SPEED_RANGE[0], SPEED_RANGE[1], "stage clips only: playback speed (1 = real time)"),
}
SEGMENT_PROPS = ("zoom", "x", "y", "rotate")
INSERT_PROPS = ("x", "y", "opacity", "speed")


def resolve_at(at, start: float, end: float, word_times: dict[str, tuple[float, float]] | None = None) -> float:
    """A key's `at` as seconds from the window's start. `word_times` maps word IDs to (start, end) on the same clock as
    `start`/`end` (source seconds for a segment, output seconds for an insert)."""
    span = max(end - start, 0.0)
    if at in (None, "start"):
        return 0.0
    if at == "end":
        return span
    if isinstance(at, (int, float)) and not isinstance(at, bool):
        raise ValueError("a keyframe's `at` is never seconds (hard rule 2): use start, end, a share like \"40%\" or a word ID")
    if isinstance(at, str) and at.endswith("%"):
        share = float(at[:-1]) / 100
        if not 0 <= share <= 1:
            raise ValueError(f"keyframe at {at!r}: a share must be 0-100%")
        return span * share
    word, edge = (at.get("word"), at.get("edge", "start")) if isinstance(at, dict) else (at, "start")
    times = (word_times or {}).get(str(word))
    if times is None:
        raise ValueError(f"keyframe at {at!r}: not a word in this window")
    t = times[1] if edge == "end" else times[0]
    return min(max(t - start, 0.0), span)


def track_from_plan(keys: list, start: float, end: float, word_times: dict | None = None,
                    prop: str = "zoom") -> Track:
    lo, hi, _ = PROPERTIES[prop]
    out = []
    for k in keys:
        v = float(k["value"])
        if not lo <= v <= hi:
            raise ValueError(f"keyframe {prop} {v:g} outside {lo:g}-{hi:g}")
        out.append(Key(resolve_at(k.get("at"), start, end, word_times), v, k.get("ease", "ease-in-out")))
    return Track(out)


def check_keyframes(spec, props: tuple[str, ...], label: str, word_ids: set[str] | None = None) -> list[str]:
    """Problems in a plan `keyframes` block (structure only; word timing is checked when it is resolved)."""
    if spec is None:
        return []
    if not isinstance(spec, dict):
        return [f"{label}: keyframes must be {{property: [keys]}}"]
    errs = []
    for prop, keys in spec.items():
        if prop not in props:
            errs.append(f"{label}: keyframes.{prop} is not animatable here (have: {', '.join(props)})")
            continue
        if not isinstance(keys, list) or len(keys) < 2:
            errs.append(f"{label}: keyframes.{prop} needs at least two keys")
            continue
        lo, hi, _ = PROPERTIES[prop]
        for key in keys:
            if not isinstance(key, dict) or not isinstance(key.get("value"), (int, float)):
                errs.append(f"{label}: keyframes.{prop}: each key needs a numeric value")
                continue
            if not lo <= key["value"] <= hi:
                errs.append(f"{label}: keyframes.{prop} value {key['value']} outside {lo:g}-{hi:g}")
            at = key.get("at", "start")
            if isinstance(at, (int, float)) and not isinstance(at, bool):
                errs.append(f"{label}: keyframes.{prop}: `at` is never seconds; use start, end, \"40%\" or a word ID")
            elif isinstance(at, str) and at not in ("start", "end") and not at.endswith("%") and word_ids is not None \
                    and at not in word_ids:
                errs.append(f"{label}: keyframes.{prop}: {at!r} is not a word in this window")
            ease = key.get("ease", "ease-in-out")
            if not isinstance(ease, dict) and ease not in library():
                errs.append(f"{label}: keyframes.{prop}: unknown easing {ease!r} (library/creative/easings.yaml)")
    return errs


# ---- named moves (library/creative/motion_moves.yaml) --------------------------------------------------------------

MOVES_FILE = "library/creative/motion_moves.yaml"


@lru_cache(maxsize=1)
def moves() -> dict[str, dict]:
    try:
        from reels.paths import find_repo_root
        from reels.project import load_yaml

        data = load_yaml(find_repo_root() / MOVES_FILE) or {}
    except Exception:
        data = {}
    return {str(m["id"]): dict(m) for m in data.get("moves") or [] if m.get("id")}


def move_keys(move_id: str, strength: float = 1.0) -> dict[str, list[dict]]:
    """A named move's tracks as plan keys (shares of the window), its deltas scaled by `strength` around the rest value
    (1 for zoom and speed, 0 for the others)."""
    m = moves().get(move_id)
    if m is None:
        raise ValueError(f"unknown move {move_id!r} (library/creative/motion_moves.yaml: {', '.join(moves())})")
    out = {}
    for prop, keys in (m.get("tracks") or {}).items():
        rest = 1.0 if prop in ("zoom", "speed", "opacity") else 0.0
        out[prop] = [{**k, "value": round(rest + (float(k["value"]) - rest) * strength, 4)} for k in keys]
    return out


def validate_moves() -> list[str]:
    errs = []
    for mid, m in moves().items():
        tracks = m.get("tracks")
        if not isinstance(tracks, dict) or not tracks:
            errs.append(f"move {mid}: needs tracks")
            continue
        for prop, keys in tracks.items():
            if prop not in PROPERTIES:
                errs.append(f"move {mid}: {prop} is not an animatable property")
                continue
            for problem in check_keyframes({prop: keys}, (prop,), f"move {mid}"):
                errs.append(problem)
            if any(isinstance(k.get("at"), str) and k["at"].startswith("w_") for k in keys):
                errs.append(f"move {mid}: a library move uses start, end or shares, never word IDs")
        if m.get("for") not in ("segment", "insert"):
            errs.append(f"move {mid}: for must be segment or insert")
    for eid, spec in library().items():
        errs += validate_spec(eid, spec)
    return errs


# ---- evaluating FFmpeg expressions in Python (tests, and a self-check before a render) ------------------------------

def ff_eval(expr: str, **env: float) -> float:
    """Evaluate the subset of FFmpeg's expression language this module writes (if, lt, lte, gte, clip, pow, sin, cos,
    PI, arithmetic) with the given variables. Used by the tests to prove Python and FFmpeg agree."""
    import re

    py = re.sub(r"\bif\(", "_if(", expr)
    ns = {"_if": lambda c, a, b: a if c else b, "lt": lambda a, b: float(a < b), "lte": lambda a, b: float(a <= b),
          "gte": lambda a, b: float(a >= b), "gt": lambda a, b: float(a > b), "clip": lambda v, a, b: min(max(v, a), b),
          "pow": lambda a, b: float(a) ** float(b), "sin": math.sin, "cos": math.cos, "PI": math.pi,
          "min": min, "max": max, "abs": abs, **env}
    return float(eval(py, {"__builtins__": {}}, ns))           # noqa: S307 (our own generated text, never user input)


# ---- motion checks (warnings: the plan still renders) ----------------------------------------------------------------

PAN_MAX_RATE = 0.15        # share of the frame per second: a faster pan on a talking head reads as a whip
ROTATE_MAX_RATE = 6.0      # degrees per second
MIN_MOVE_S = 0.1           # a change faster than this is a jump, not a move
SEAM_STEP = (0.015, 0.12)  # a framing step at a picture-only cut in this range is neither invisible nor a punch


def peak_rate(track: Track, step: float = 1 / 30) -> float:
    """The fastest the track moves, per second (sampled at frame rate; overshoot and easing included)."""
    ks = track.keys
    if len(ks) < 2 or track.constant:
        return 0.0
    t0, t1 = ks[0].t, ks[-1].t
    n = max(2, int((t1 - t0) / step) + 1)
    vals = [track.value(t0 + (t1 - t0) * i / (n - 1)) for i in range(n)]
    dt = (t1 - t0) / (n - 1) if n > 1 else 1.0
    return max(abs(b - a) for a, b in zip(vals, vals[1:])) / max(dt, 1e-6)


def _tracks(s, word_times) -> dict:
    out = {}
    for prop, keys in (getattr(s, "keyframes", None) or {}).items():
        try:
            out[prop] = track_from_plan(keys, s.start, s.end, word_times, prop)
        except (ValueError, KeyError, TypeError):
            continue
    return out


def motion_warnings(segments, word_times: dict | None = None) -> list[str]:
    """Keyframed motion that will read as a mistake: a pan or tilt fast enough to whip, a change too quick to be a
    move, and a framing step at a cut the viewer cannot see (the end of one segment's motion against the start of the
    next one from the same continuous take, push-ins included)."""
    out = []
    tracks = [_tracks(s, word_times) for s in segments]
    for s, tr in zip(segments, tracks):
        for a in ("x", "y"):
            if a in tr and (r := peak_rate(tr[a])) > PAN_MAX_RATE:
                out.append(f"motion {s.id}: {a} moves {r:.2f} of the frame a second at its fastest (over "
                           f"{PAN_MAX_RATE:g} reads as a whip on a talking head): spread the keys or soften the ease")
        if "rotate" in tr and (r := peak_rate(tr["rotate"])) > ROTATE_MAX_RATE:
            out.append(f"motion {s.id}: rotation {r:.1f} deg/s at its fastest (over {ROTATE_MAX_RATE:g} feels like a "
                       f"stumble): spread the keys")
        for prop, t in tr.items():
            for a, b in zip(t.keys, t.keys[1:]):
                if 0 < b.t - a.t < MIN_MOVE_S and abs(b.v - a.v) > 0.01:
                    out.append(f"motion {s.id}: {prop} changes {a.v:g} -> {b.v:g} in {(b.t - a.t) * 1000:.0f} ms, a "
                               f"jump rather than a move (a move needs {MIN_MOVE_S * 1000:.0f} ms or more)")
    for k in range(1, len(segments)):
        a, b = segments[k - 1], segments[k]
        if not (a.source == b.source and abs(b.start - a.end) < 0.002):
            continue
        za = (a.zoom or 1.0) * float(getattr(a, "push", None) or 1.0)
        if "zoom" in tracks[k - 1]:
            za *= tracks[k - 1]["zoom"].value(a.end - a.start)
        eases = getattr(b, "transition", "ease") == "ease"
        zb = (a.zoom if eases and a.zoom != b.zoom else b.zoom) or 1.0
        if "zoom" in tracks[k]:
            zb *= tracks[k]["zoom"].value(0.0)
        step = abs(zb / max(za, 1e-6) - 1)
        if SEAM_STEP[0] < step < SEAM_STEP[1]:
            out.append(f"motion {a.id}->{b.id}: the framing steps {step:.0%} at a picture-only cut ({za:.3f} -> "
                       f"{zb:.3f}): too big to pass unseen, too small to read as a punch; start {b.id} where "
                       f"{a.id} ends, or make it a clean punch")
    return out
