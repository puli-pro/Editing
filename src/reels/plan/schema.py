"""edit_plan.json v1: the contract between Claude (who writes it) and the renderer.

Times never appear as seconds: segments are word ranges. `resolve()` turns them into exact
source times right before rendering, so a re-transcription or a nudge never leaves a cut
inside a word.

    {
      "schema_version": 1,
      "platform": "reels",                 # reels | shorts
      "preset": "clean-punch",             # presets/<name>.yaml
      "segments": [
        {"id": "hook", "from_word": "w_0031", "to_word": "w_0040",
         "zoom": 1.0, "center": null, "pad_ms": [60, 120],
         "reason": "Last clean take of the hook; first word lands at 0.06 s"}
      ],
      "captions": {"enabled": true, "words_per_card": 3},
      "word_overrides": {"w_0042": "Claude"}
    }
"""

from __future__ import annotations

from dataclasses import dataclass, field

from reels.asr.base import Word

SCHEMA_VERSION = 1
PLATFORMS = ("reels", "shorts")
CAPTION_MODES = ("te-script", "te-mixed", "tenglish", "english")
PAD_MS_DEFAULT = (60, 120)       # before the first word, after the last word
PAD_MS_MAX = 300
MIN_GAP_S = 0.02                 # never let padding reach into the neighbouring word
FPS = 30
# `hold` (2026-12-20, first movie clip): a scene often keeps playing after the last line (a reveal, a music button)
# or opens before the first. A segment may keep it, up to the neighbouring word or the take's edge, with no seconds
# in the plan. Never into a neighbouring word: the hold stops this far before it.
HOLD_SIDES = ("before", "after")
HOLD_GAP_S = 0.15
PUSH_MAX = 1.15                # slow push-in end zoom; more reads as a punch-in done slowly


def frame_snap(t: float, fps: int = FPS) -> float:
    """The one time-to-frame rule for junctions (knowledge base 27.2): the start of the frame that holds t.
    floor(t * fps + 1e-4) / fps, so a word time a hair before a frame boundary does not land one frame early."""
    import math

    return math.floor(t * fps + 1e-4) / fps


def frame_window(start: float, end: float, fps: int = FPS) -> tuple[float, float, str]:
    """(snapped start, snapped end, FFmpeg enable expression) for a half-open window [start, end).

    The expression tests half a frame early on both sides, so the frame at `start` is always in and the frame at
    `end` always out, whatever the float rounding of t: no overlay frame doubled or dropped at a junction."""
    a, b = frame_snap(start, fps), frame_snap(end, fps)
    b = max(b, a + 1 / fps)
    h = 0.5 / fps
    return a, b, f"gte(t,{a - h:.4f})*lt(t,{b - h:.4f})"


@dataclass
class Resolved:
    id: str
    source: str
    start: float
    end: float
    zoom: float
    center: dict | None
    word_ids: list[str]
    text: str
    reason: str
    frames: int = 0
    push: float | None = None    # slow push-in: zoom multiplier reached by the segment's last frame
    tight: bool = False          # a jump cut made by pause tightening: never re-joined to its neighbour
    transition: str = "ease"     # into this segment: "ease" (zoom glides), "cut" (snap), "flash" (theme colour) or a typed
                                 # transition from render/transitions.py (whip-left, dip-black, zoom-blur, ...)
    ramp_ms: int = 0             # length of the zoom glide INTO this segment (pacing); 0 = the default 10 frames
    layout: dict | None = None   # compositor layout (render/layout.py): {"mode": "lower_stage", "speaker": {scale, x, y}}; None = full_bleed
    eye_line: float = 0.0        # plan `framing.eye_line` (0.25-0.45): where the eyes sit in the output; 0 = the default 35.5%
    follow: bool = True          # plan `framing.follow: false` keeps the window still on a segment instead of following the speaker
    grid: str = ""               # plan `framing.grid: "eyes"`: eye-line lock and eye pivot (9:16 grid); "" = the face-centre framing
    keyframes: dict | None = None  # plan `keyframes` (and a named `move`): {"zoom"|"x"|"y"|"rotate": [keys]} (render/keyframes.py)

    @property
    def duration(self) -> float:
        """Exactly `frames` frames long, so audio and video segments match to the sample."""
        return self.frames / FPS if self.frames else self.end - self.start


@dataclass
class Validation:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    segments: list[Resolved] = field(default_factory=list)
    inserts: list = field(default_factory=list)      # plan.inserts.Insert, resolved by plan/load.py
    sfx: list = field(default_factory=list)          # plan.sfx.Cue, resolved by plan/load.py
    moments: list = field(default_factory=list)      # plan.moments.Moment, resolved by plan/load.py
    music: dict | None = None                        # licensed music bed, resolved by plan/load.py

    @property
    def ok(self) -> bool:
        return not self.errors

    @property
    def duration(self) -> float:
        return sum(s.duration for s in self.segments)


def _num(word_id: str) -> int | None:
    try:
        prefix, n = word_id.split("_")
        return int(n) if prefix == "w" else None
    except (ValueError, AttributeError):
        return None


def override_text(value) -> str:
    """word_overrides values are "text" or {"text": ..., "was": ...}."""
    return str(value.get("text", "")) if isinstance(value, dict) else str(value)


def overrides_map(plan: dict) -> dict[str, str]:
    """Caption text per word ID: the plan's word_overrides, and "" (hidden) for every word of a segment marked
    `"captions": false` (2026-12-20, first movie clip: the soundtrack's sung chant after the last line is heard,
    not read, and the recogniser's guesses at it must not become captions or graphics). An explicit override wins."""
    out = {k: override_text(v) for k, v in (plan.get("word_overrides") or {}).items()}
    for seg in plan.get("segments") or []:
        if seg.get("captions") is not False:
            continue
        a, b = _word_number(seg.get("from_word")), _word_number(seg.get("to_word"))
        if a is None or b is None:
            continue
        for n in range(a, b + 1):
            out.setdefault(f"w_{n:04d}", "")
    return out


def _word_number(wid) -> int | None:
    m = str(wid or "")
    return int(m[2:]) if m.startswith("w_") and m[2:].isdigit() else None


def overrides_for(plan: dict, mode: str) -> dict[str, str]:
    """word_overrides as one caption format should show them (render/caption_formats.py).

    A fix may carry a spelling per format: {"text": "Gang", "te-script": "గ్యాంగ్"}. Without one, Telugu captions
    (`te-script`, all Telugu script) show the original Telugu of a fix that only changed the script (asr-fix wrote
    గ్యాంగ్ as "gang": `auto`, `was` in Telugu), so the creator's other fixes stay and no Latin word slips in."""
    from reels.render.translit import is_telugu

    out = {}
    for k, v in (plan.get("word_overrides") or {}).items():
        text = override_text(v)
        if isinstance(v, dict) and isinstance(v.get(mode), str):
            text = v[mode]
        elif (mode == "te-script" and isinstance(v, dict) and v.get("auto") and is_telugu(str(v.get("was", "")))
              and not is_telugu(text)):
            text = str(v["was"])
        out[k] = text
    # A segment marked `"captions": false` is heard, not read, in every format (2026-12-21 wiring audit: the caption
    # formats and the film-clip work met in a merge, and the burned captions used this map, which had lost the rule).
    for k, v in overrides_map(plan).items():
        out.setdefault(k, v)
    return out


# What the running captions show (creator, 2026-12-10: "no need to caption every word"):
#   full         every word, card by card (traditional subtitles; only when asked)
#   hybrid       full captions on talking-head bridges, none while a visual beat or card is on screen (default)
#   key_phrases  only the cards that carry a key word, shown as a short punchy phrase
CAPTION_DISPLAYS = ("full", "hybrid", "key_phrases")


# The one caption format a Telugu reel gets when nobody chose: Tenglish, "Nenu meeting ki velthunna" (creator,
# 2026-12-20). Telugu ("నేను మీటింగ్‌కి వెళ్తున్నా") and Mix ("నేను meeting కి వెళ్తున్నా") stay one setting away:
# brief caption_mode or the plan's captions.mode. A video always burns exactly one format.
DEFAULT_TELUGU_CAPTIONS = "tenglish"


def caption_mode(plan: dict, speech_language: str | None, brief_mode: str | None = None) -> str:
    """The reel's one caption format: plan's captions.mode, else the brief's caption_mode, else the default for the
    language (Tenglish for any Telugu speech, English otherwise)."""
    mode = (plan.get("captions") or {}).get("mode") or (brief_mode or "").strip()
    if mode:
        from reels.render.caption_formats import canonical

        return canonical(mode)          # "telugu", "mix", "tenglish" are the creator's names for the three formats
    lang = str(speech_language or "").strip().lower()
    return DEFAULT_TELUGU_CAPTIONS if lang.startswith("te") else "english"


TIGHT_KEEP_MS = 90               # silence kept around a tightened pause: enough breath to stay natural
JUMP_ZOOM = 1.18          # a jump cut inside a sentence hides behind a clean punch-in (1.18-1.22), never a 1.05 wobble (creator, 2026-12-10)


def tighten(segments: list[dict], words: list[Word], threshold_ms: int, max_zoom: float) -> tuple[list[dict], int, float]:
    """Split each segment at pauses longer than `threshold_ms` into pieces that drop the pause ("cut every
    breath"). Returns (segments, pauses cut, seconds saved). Pieces alternate zoom (x JUMP_ZOOM) so the jump cut
    looks deliberate, the way editors hide them; pieces keep the segment's reason and are marked `tight`.
    """
    by_id = {w.id: i for i, w in enumerate(words)}
    out: list[dict] = []
    cut, saved = 0, 0.0
    keep = TIGHT_KEEP_MS / 1000
    for seg in segments:
        a, b = by_id.get(seg.get("from_word")), by_id.get(seg.get("to_word"))
        if a is None or b is None or a > b or seg.get("tighten") is False:
            out.append(seg)
            continue
        pieces, start = [], a
        for i in range(a, b):
            gap = words[i + 1].start - words[i].end
            if words[i + 1].source == words[i].source and gap * 1000 > threshold_ms:
                pieces.append((start, i))
                start = i + 1
                cut += 1
                saved += gap - keep
        pieces.append((start, b))
        if len(pieces) == 1:
            out.append(seg)
            continue
        base = float(seg.get("zoom", 1.0))
        half = int(TIGHT_KEEP_MS / 2)
        for k, (x, y) in enumerate(pieces):
            piece = {**seg, "id": f"{seg['id']}.{k + 1}", "from_word": words[x].id, "to_word": words[y].id,
                     "zoom": round(min(base * JUMP_ZOOM, max_zoom), 3) if k % 2 else base,
                     "_tight": k > 0}
            pad = list(seg.get("pad_ms", PAD_MS_DEFAULT))
            piece["pad_ms"] = [pad[0] if k == 0 else half, pad[1] if k == len(pieces) - 1 else half]
            hold = [h for h in (seg.get("hold") or []) if (h == "before" and k == 0) or (h == "after" and k == len(pieces) - 1)]
            piece.pop("hold", None)
            if hold:
                piece["hold"] = hold
            out.append(piece)
    return out, cut, round(saved, 2)


def join_contiguous(segments: list[Resolved], order: dict[str, int]) -> None:
    """A cut between consecutive words of the same take changes the picture, never the audio.

    Found on the creator's first clip: the model missed a phrase between two segments, and
    because segments are word ranges, the gap between them (1.3 s of real speech) was deleted.
    Contiguous segments now meet exactly: the earlier one ends where the later one starts.
    """
    for a, b in zip(segments, segments[1:]):
        if a.source != b.source or not a.word_ids or not b.word_ids or b.tight:
            continue
        if order.get(b.word_ids[0]) != order.get(a.word_ids[-1], -2) + 1:
            continue
        a.frames = max(1, round((b.start - a.start) * FPS))
        a.end = round(a.start + a.frames / FPS, 4)
        b.start = a.end
        b.frames = max(1, round((b.end - b.start) * FPS))
        b.end = round(b.start + b.frames / FPS, 4)


HOOK_FIRST_WORD_S = 0.3


MICRO_ZOOM = (1.01, 1.12)     # zooms in this range read as nervous wobble on a locked shot, not as a decision
PUNCH_RANGE = (1.15, 1.25)    # a clean punch-in on a topic shift or a jump cut
PUSH_MAX_NATURAL = 1.15       # a slow push-in (segment `push`) for a hook or an emotional beat


def zoom_warnings(segments: list[Resolved], shots: dict | None = None) -> list[str]:
    """Natural zoom rules (creator, 2026-12-10: "constant micro-zooms on a locked shot feel mechanical"):
    hold 1.00 as the baseline; a slow eased push-in (push up to ~1.12 across 3-5 s) for a hook or emphasis; a clean
    punch-in (1.15-1.25) only on a topic shift or a jump cut. Alternating small zooms segment after segment is the
    pattern to avoid."""
    out = []
    micro = [s.id for s in segments if MICRO_ZOOM[0] <= (s.zoom or 1.0) < MICRO_ZOOM[1]]
    if micro:
        out.append(f"zoom: micro-zooms on {', '.join(micro[:6])}{'...' if len(micro) > 6 else ''} "
                   f"({MICRO_ZOOM[0]:g}-{MICRO_ZOOM[1]:g}x read as wobble): hold 1.00, use a slow `push` for emphasis "
                   f"or a punch-in of {PUNCH_RANGE[0]:g}-{PUNCH_RANGE[1]:g}x on a topic shift")
    # A cut onto a new source shot (analysis/shots.json) changes the camera anyway: a zoom reset there is not a habit.
    from reels.ingest import shots as shots_mod

    new_shot = shots_mod.plan_cut_changes(segments, shots or {})
    same_shot = [(a, b) for (a, b), n in zip(zip(segments, segments[1:]), new_shot) if not n]
    changes = sum(1 for a, b in same_shot if abs((a.zoom or 1.0) - (b.zoom or 1.0)) > 0.001)
    if len(same_shot) >= 3 and changes > 0.5 * len(same_shot):
        out.append(f"zoom: the framing changes at {changes} of {len(same_shot)} cuts; keep most cuts on one "
                   f"framing and change it only where the topic does")
    pushes = [s.id for s in segments if (getattr(s, "push", None) or 1.0) > PUSH_MAX_NATURAL]
    if pushes:
        out.append(f"zoom: push above {PUSH_MAX_NATURAL:g} on {', '.join(pushes)} drifts too far for a slow push")
    return out


def pacing_warnings(segments: list[Resolved], max_hold: float, first_word_offset: float | None,
                    shots: dict | None = None) -> list[str]:
    """The preset asks for a visual change every few seconds; nothing enforced it.

    Found on the creator's first clip: segments of 13-21 s with a single zoom each, i.e. long
    static stretches. Consecutive segments from the same take at the same zoom and centre count
    as one hold, because the cut between them is invisible.

    `shots` (analysis/shots.json, {source: [cut times]}): a cut already in the footage changes the picture, so a hold
    is measured between source cuts too, and two contiguous segments on different source shots are not one hold.
    """
    from reels.ingest import shots as shots_mod

    shots = shots or {}
    out = []
    run_ids: list[str] = []
    still = longest = 0.0
    prev = None

    def close() -> None:
        if run_ids and longest > max_hold:
            out.append(f"pacing: {'+'.join(run_ids)} holds one frame for {longest:.1f} s (limit {max_hold:g} s); "
                       f"split at a sentence break and alternate zoom")

    for s in segments:
        same = (prev is not None and s.source == prev.source and abs(s.start - prev.end) < 0.01
                and s.zoom == prev.zoom and s.center == prev.center
                and not shots_mod.changes_shot(shots, prev.source, prev.end, s.source, s.start))
        if not same:
            close()
            run_ids, still, longest = [], 0.0, 0.0
        run_ids.append(s.id)
        scale = s.duration / max(s.end - s.start, 1e-6)
        last = s.start
        for c in shots_mod.inside(shots.get(s.source) or [], s.start, s.end):
            still += (c - last) * scale
            longest = max(longest, still)
            still, last = 0.0, c
        still += (s.end - last) * scale
        longest = max(longest, still)
        prev = s
    close()
    if first_word_offset is not None and first_word_offset > HOOK_FIRST_WORD_S + 0.05:
        out.append(f"hook: the first word starts {first_word_offset:.2f} s in; aim for under {HOOK_FIRST_WORD_S} s "
                   f"(lower the first segment's pad_ms before)")
    return out


def segment_keyframes(seg: dict, word_ids: set[str], label: str) -> tuple[dict | None, list[str]]:
    """A segment's keyframes (render/keyframes.py): its own `keyframes`, over a named `move` from
    library/creative/motion_moves.yaml scaled by `move_strength`. Returns (spec or None, problems)."""
    from reels.render import keyframes as kf

    spec = dict(seg.get("keyframes") or {}) if isinstance(seg.get("keyframes"), dict) else seg.get("keyframes")
    problems: list[str] = []
    if seg.get("move"):
        mv = kf.moves().get(str(seg["move"]))
        strength = seg.get("move_strength", 1.0)
        if mv is None:
            return None, [f"{label}: move {seg['move']!r} is not in library/creative/motion_moves.yaml "
                          f"(have: {', '.join(kf.moves())})"]
        if mv.get("for") != "segment":
            return None, [f"{label}: move {seg['move']!r} is for graphics, not the speaker's shot"]
        if not (isinstance(strength, (int, float)) and 0.2 <= strength <= 1.5):
            return None, [f"{label}: move_strength must be 0.2-1.5"]
        spec = {**kf.move_keys(str(seg["move"]), float(strength)), **(spec or {})}
    if not spec:
        return None, problems
    problems += kf.check_keyframes(spec, kf.SEGMENT_PROPS, label, word_ids)
    return (spec if not problems else None), problems


def validate(plan: dict, words: list[Word], durations: dict[str, float], platform: dict,
             max_zoom: float, presets: set[str], speech_language: str | None = None,
             max_hold: float | None = None, brief_caption_mode: str | None = None,
             target_seconds: float | None = None, tighten_ms: int | None = None,
             shots: dict | None = None) -> Validation:
    v = Validation()
    by_id = {w.id: w for w in words}
    order = {w.id: i for i, w in enumerate(words)}

    if plan.get("schema_version") != SCHEMA_VERSION:
        v.errors.append(f"schema_version must be {SCHEMA_VERSION}")
    if plan.get("platform") not in PLATFORMS:
        v.errors.append(f"platform must be one of {PLATFORMS}")
    if plan.get("preset") == "auto":
        v.warnings.append("preset auto: the look is not decided yet; `reels style <slug> --apply` (or `reels plan build`) "
                          "chooses it from the content (editorial is used until then)")
    elif plan.get("preset") not in presets:
        v.errors.append(f"preset {plan.get('preset')!r} not found in presets/ (have: {', '.join(sorted(presets))})")

    segments = plan.get("segments")
    if not isinstance(segments, list) or not segments:
        v.errors.append("segments must be a non-empty list")
        return v
    if tighten_ms:
        segments, cut, saved = tighten(segments, words, int(tighten_ms), max_zoom)
        if cut:
            v.warnings.append(f"tightened: {cut} pause(s) over {int(tighten_ms)} ms cut, {saved:.1f} s saved "
                              f"(jump cuts alternate zoom x{JUMP_ZOOM})")

    seen_ids: set[str] = set()
    for i, seg in enumerate(segments, 1):
        label = f"segment {i} ({seg.get('id', '?')})"
        sid = seg.get("id")
        if not sid or sid in seen_ids:
            v.errors.append(f"{label}: needs a unique id")
        seen_ids.add(sid)
        a, b = seg.get("from_word"), seg.get("to_word")
        if a not in by_id or b not in by_id:
            v.errors.append(f"{label}: from_word/to_word must be existing word IDs (got {a!r}, {b!r})")
            continue
        wa, wb = by_id[a], by_id[b]
        if wa.source != wb.source:
            v.errors.append(f"{label}: from_word and to_word are in different takes ({wa.source}, {wb.source})")
            continue
        if order[a] > order[b]:
            v.errors.append(f"{label}: from_word {a} comes after to_word {b}")
            continue
        if not str(seg.get("reason", "")).strip():
            v.errors.append(f"{label}: give a reason for this segment")

        zoom = float(seg.get("zoom", 1.0))
        if not 1.0 <= zoom <= max_zoom:
            v.errors.append(f"{label}: zoom {zoom} outside 1.0-{max_zoom}")
        from reels.render.transitions import IDS as TRANSITIONS
        if seg.get("transition", "ease") not in TRANSITIONS:
            v.errors.append(f"{label}: transition must be one of {', '.join(TRANSITIONS)} (render/transitions.py)")
        ramp = seg.get("ramp_ms")
        if ramp is not None and not (isinstance(ramp, int) and not isinstance(ramp, bool) and 150 <= ramp <= 1500):
            v.errors.append(f"{label}: ramp_ms must be a whole number of milliseconds, 150-1500 (the zoom glide into this segment)")
            ramp = None
        if seg.get("captions") not in (None, True, False):
            v.errors.append(f"{label}: captions must be true or false (false: the segment is heard, not captioned)")
        if seg.get("pacing") not in (None, "auto", "manual"):
            v.errors.append(f"{label}: pacing must be auto or manual")
        from reels.render.layout import check as check_layout

        for problem in check_layout(seg.get("layout")):
            v.errors.append(f"{label}: {problem}")
        push = seg.get("push")
        if push is not None and not (isinstance(push, (int, float)) and 1.0 <= push <= PUSH_MAX):
            v.errors.append(f"{label}: push {push} outside 1.0-{PUSH_MAX} (a slow push-in, not a punch-in)")
            push = None
        center = seg.get("center")
        if center is not None and not (0 <= center.get("x", -1) <= 1 and 0 <= center.get("y", -1) <= 1):
            v.errors.append(f"{label}: center needs x and y between 0 and 1")
        pad = seg.get("pad_ms", PAD_MS_DEFAULT)
        if not (isinstance(pad, (list, tuple)) and len(pad) == 2 and all(0 <= p <= PAD_MS_MAX for p in pad)):
            v.errors.append(f"{label}: pad_ms must be [before, after], each 0-{PAD_MS_MAX}")
            pad = PAD_MS_DEFAULT

        hold = seg.get("hold") or []
        if not (isinstance(hold, list) and set(hold) <= set(HOLD_SIDES)):
            v.errors.append(f"{label}: hold must be a list of {HOLD_SIDES} (keep the scene before the first word or "
                            f"after the last, up to the neighbouring word or the take's edge)")
            hold = []

        span = words[order[a]:order[b] + 1]
        prev_w = words[order[a] - 1] if order[a] > 0 and words[order[a] - 1].source == wa.source else None
        next_w = words[order[b] + 1] if order[b] + 1 < len(words) and words[order[b] + 1].source == wb.source else None
        start = wa.start - pad[0] / 1000
        if "before" in hold:
            start = prev_w.end + HOLD_GAP_S if prev_w else 0.0
        if prev_w:
            start = max(start, prev_w.end + MIN_GAP_S)
        end = wb.end + pad[1] / 1000
        if "after" in hold:
            end = next_w.start - HOLD_GAP_S if next_w else durations.get(wa.source, end)
        if next_w:
            end = min(end, next_w.start - MIN_GAP_S)
        end = min(end, durations.get(wa.source, end))
        start = round(max(start, 0.0), 4)
        # Whole frames, so audio and video segments have identical length.
        frames = max(1, round((end - start) * FPS))
        v.segments.append(Resolved(sid, wa.source, start, round(start + frames / FPS, 4), zoom, center,
                                   [w.id for w in span], " ".join(w.text for w in span), seg.get("reason", ""),
                                   frames, float(push) if push else None, bool(seg.get("_tight")),
                                   seg.get("transition", "cut" if seg.get("_tight") else "ease"),
                                   int(ramp or 0), seg.get("layout") if isinstance(seg.get("layout"), dict) else None))
        motion, problems = segment_keyframes(seg, {w.id for w in span}, label)
        v.errors += problems
        v.segments[-1].keyframes = motion

    framing = plan.get("framing") or {}
    if not isinstance(framing, dict) or framing.get("grid") not in (None, "eyes"):
        v.errors.append('framing.grid must be "eyes" (eye-line lock at ~35% of the height, punch-ins pivot on the eyes) or left out')
    else:
        line = framing.get("eye_line", 0.0)
        if not isinstance(line, (int, float)) or isinstance(line, bool) or (line and not 0.25 <= line <= 0.45):
            v.errors.append("framing.eye_line must be a share of the height between 0.25 and 0.45 (default 0.355)")
            line = 0.0
        for s in v.segments:
            s.grid = framing.get("grid") or ""
            s.eye_line = float(line or 0.0)
            s.follow = framing.get("follow", True) is not False
    join_contiguous(v.segments, order)
    if max_hold and v.segments:
        first = by_id[v.segments[0].word_ids[0]]
        v.warnings += pacing_warnings(v.segments, max_hold, first.start - v.segments[0].start, shots)
        v.warnings += zoom_warnings(v.segments, shots)
        from reels.render.keyframes import motion_warnings

        v.warnings += motion_warnings(v.segments, {w: (x.start, x.end) for w, x in by_id.items()})

    for wid, value in (plan.get("word_overrides") or {}).items():
        if wid not in by_id:
            v.errors.append(f"word_overrides: {wid} is not a word ID")
        elif not override_text(value).strip() and override_text(value) != "":
            v.errors.append(f"word_overrides: {wid} is only whitespace; use \"\" to hide the word")
        elif isinstance(value, dict) and value.get("was") and value["was"] != by_id[wid].text:
            # IDs can shift if the takes were re-transcribed with other settings.
            v.warnings.append(f"word_overrides: {wid} was {value['was']!r} when fixed but is now "
                              f"{by_id[wid].text!r}; check this fix still targets the right word")

    from reels.enhance.config import validate as validate_enhance

    v.errors += validate_enhance(plan.get("enhance"))

    caps = plan.get("captions") or {}
    mode = caption_mode(plan, speech_language, brief_caption_mode)
    if mode not in CAPTION_MODES:
        v.errors.append(f"captions.mode must be one of {CAPTION_MODES}")
    elif mode == "english" and str(speech_language or "").strip().lower().startswith("te"):
        v.errors.append("captions.mode english needs English speech; translation is not supported. "
                        "Use te-mixed, te-script or tenglish")
    kept = {wid for s in v.segments for wid in s.word_ids}
    bad = [w for w in (caps.get("emphasis") or []) if w not in kept]
    if bad:
        v.errors.append(f"captions.emphasis: {', '.join(bad[:5])} not in the reel (word IDs of kept words only)")
    if caps.get("display", "hybrid") not in CAPTION_DISPLAYS:
        v.errors.append(f"captions.display must be one of {CAPTION_DISPLAYS}")
    if caps.get("highlight", "active") not in ("active", "keywords"):
        v.errors.append("captions.highlight must be active (the spoken word) or keywords (the picked words)")
    from reels.render.captions_ass import caption_motions

    if caps.get("motion", "static") not in caption_motions():
        v.errors.append(f"captions.motion must be one of {', '.join(caption_motions())} "
                        "(library/creative/caption_motions.yaml)")
    from reels.render.captions_ass import caption_exits, text_treatments

    if caps.get("exit", "none") not in [k for k in caption_exits() if k is not None]:
        v.errors.append(f"captions.exit must be one of {', '.join(k for k in caption_exits() if k is not None)} "
                        "(library/creative/caption_motions.yaml exits)")
    if "style" in caps and caps["style"] not in text_treatments():
        v.errors.append(f"captions.style must be one of {', '.join(text_treatments())} "
                        "(library/creative/text_treatments.yaml)")
    if caps.get("emphasis_style", "colour") not in ("colour", "serif", "auto"):
        v.errors.append("captions.emphasis_style must be colour, serif or auto")
    scale = caps.get("emphasis_scale", 1.0)
    if not (isinstance(scale, (int, float)) and 1.0 <= scale <= 1.4):
        v.errors.append("captions.emphasis_scale must be 1.0-1.4")
    wpc = caps.get("words_per_card")
    if wpc is not None and not (isinstance(wpc, int) and 1 <= wpc <= 4):
        v.errors.append("captions.words_per_card must be 1-4")

    total = v.duration
    lo, hi = (platform.get("length_seconds") or {}).get("target", [15, 60])
    hard_max = (platform.get("length_seconds") or {}).get("max", 180)
    if total > hard_max:
        v.errors.append(f"total {total:.1f} s is over the platform maximum of {hard_max} s")
    elif not lo <= total <= hi:
        v.warnings.append(f"total {total:.1f} s is outside the {lo}-{hi} s target")
    # The brief's target_seconds is the creator's own aim inside the platform window. It was never
    # read before (found when the brief said 55 s and QA only knew the platform's 60 s).
    if target_seconds and total > float(target_seconds) + 1.0:
        v.warnings.append(f"total {total:.1f} s is over the brief's target of {float(target_seconds):g} s")

    per_source: dict[str, list[Resolved]] = {}
    for s in v.segments:
        per_source.setdefault(s.source, []).append(s)
    for src, segs in per_source.items():
        segs = sorted(segs, key=lambda s: s.start)
        for x, y in zip(segs, segs[1:]):
            if y.start < x.end:
                v.warnings.append(f"segments {x.id} and {y.id} overlap in {src}; the same words will play twice")
    return v
