"""Inserts: animated overlays (titles, follow buttons, app screens) placed on the reel by word IDs.

An insert is a video file with an alpha channel (ProRes 4444 .mov, the HyperFrames default for
transparent renders, or any other format FFmpeg decodes with alpha). Like segments, inserts never
carry seconds: they start on a spoken word and end on another, so a re-cut moves them with the
words. The file lives in the project's `inserts/` folder; the renderer composites it before the
captions (captions stay on top).

    "inserts": [
      {"id": "follow", "file": "inserts/follow.mov", "from_word": "w_0181", "to_word": "w_0197",
       "x": 0.5, "y": 0.25, "scale": 0.6, "reason": "Follow button while the CTA is spoken"}
    ]

x, y: where the insert's centre sits, as a share of the 1080x1920 frame. scale: insert width as a
share of the frame width (its height follows its own aspect ratio).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from reels.asr.base import Word
from reels.plan.schema import Resolved

OUT_W, OUT_H = 1080, 1920
SCALE_RANGE = (0.1, 1.0)
CARD_MAX_S = 2.5
CARD_PIP_MAX_S = 4.0        # with the speaker kept in a circle the card may stay longer
CARD_DOCK_MAX_S = 9.0       # a demo card whose captions dock as its heading: the voice and words stay on screen
BEHIND_S = (1.0, 6.0)
BEHIND_MAX_ZOOM = 1.05      # tighter shots leave no headroom for text behind the head       # matte windows: long enough to read, short enough for the GPU and the viewer
FPS = 30            # longer full-frame cards lose the speaker's face for too long
ALPHA_HINTS = ("yuva", "rgba", "bgra", "argb", "abgr", "gbrap", "ya8", "ya16")


@dataclass
class Insert:
    id: str
    file: str
    start: float      # output timeline seconds (resolved from words at render time)
    end: float
    x: float
    y: float
    scale: float
    reason: str
    width: int = 0    # source size, filled by probe
    height: int = 0
    # Painted part of the insert as fractions of its canvas (x0, y0, x1, y1), measured from alpha.
    # A 1200x300 canvas may hold a 1050x150 pill; face and caption checks use the paint, not the canvas.
    content: tuple = (0.0, 0.0, 1.0, 1.0)
    # "overlay": a graphic over the video (alpha, never on a face). "card": a full-frame cutaway that replaces the
    # picture (title card, paper card); the speaker is not visible under it, so the face rule does not apply.
    mode: str = "overlay"
    segment: int = -1        # behind: index of the one segment (shot) the window sits in
    engine: str = "rvm"      # behind: matte engine (rvm on the GPU, mediapipe on the CPU)
    # overlay: take the caption band for its window (captions step aside). On a tight close-up the face leaves no
    # room above the band for a readable call-to-action chip; the band below the chin is free (director review:
    # a follow chip squeezed beside the head came out "microscopic").
    band: bool = False
    # card: captions dock at this y as the card's heading instead of hiding ("captions": "dock"); 0 = hide them.
    dock_y: int = 0
    # stage: an opaque clip (library B-roll, screen recording) fills the layout's free stage rectangle (x, y, w, h).
    stage_box: tuple = ()
    # overlay: "auto" = the compositor picks x, y and size at render time (plan/placement.py); x/y are only hints.
    place: str = ""
    voiceover: bool = False       # a card with no speaker window, only with the creator's OK (plan voiceover.allow)
    template: str = ""            # the plan entry's template (hyperframes/templates name): the sound grammar reads it
    purpose: str = ""             # why it is on screen (EFFECT_PURPOSES); the sound gives a "reveal" the loudest cue
    # What happens inside the graphic, on the output timeline: ((seconds, "tap" | "type" | "press" | "toggle"), ...).
    # The sound grammar gives each its own sound (a phone tap, a key, a confirm), so a demo is heard, not only seen.
    actions: tuple = ()
    # Keyframed motion on the output timeline (render/keyframes.py): {"x"|"y"|"opacity"|"speed": Track}, keys in
    # seconds from the insert's start. From the entry's `keyframes` or a named `move` (library/creative/motion_moves.yaml).
    motion: dict | None = None
    # Text attached to a tracked object (2026-12-21): "face" = the graphic rides with the speaker's head through its
    # window (offsets from the face track on the output frame, smoothed, held across a cut). render/run.py adds it.
    follow: str = ""
    # Who made it: "auto" (the planners), "speech" (Speech Design, plan/speech_design.py), "" (the creator).
    source: str = ""


DOCK_Y_DEFAULT = 430          # docked captions: top of the safe zone plus room for a breadcrumb above


def template_dock_y(template: str | None) -> int:
    """A card template's own heading position (template.json dock_y), so captions sit where its design expects."""
    if not template:
        return 0
    import json

    from reels.paths import find_repo_root

    meta = find_repo_root() / "hyperframes" / "templates" / str(template) / "template.json"
    try:
        return int(json.loads(meta.read_text(encoding="utf-8")).get("dock_y") or 0)
    except (OSError, ValueError):
        return 0


def output_times(segments: list[Resolved], words: list[Word]) -> dict[str, tuple[float, float]]:
    """Where each kept word plays in the finished reel."""
    by_id = {w.id: w for w in words}
    out: dict[str, tuple[float, float]] = {}
    offset = 0.0
    for seg in segments:
        for wid in seg.word_ids:
            w = by_id[wid]
            out[wid] = (offset + max(w.start - seg.start, 0.0), offset + min(w.end - seg.start, seg.duration))
        offset += seg.duration
    return out


# Why an effect is on screen (knowledge base 24.3, 26.3). An insert may say so in `purpose`; `fallback` says what
# replaces it when it cannot be built ("none" = the face carries the idea). Both are optional for hand-written
# inserts (the `reason` already explains them); auto inserts always carry them.
EFFECT_PURPOSES = ("focus", "explain", "compare", "reveal", "identify", "mood", "continuity")
_ROLE_PURPOSE = {"hook": "reveal", "claim": "explain", "step": "explain", "proof": "explain", "turn": "reveal",
                 "cta": "focus", "setup": "continuity", "payoff": "reveal", "aside": "mood"}
_INTENT_PURPOSE = {"contrast": "compare", "compare": "compare", "before_after": "compare", "identity": "identify",
                   "name": "identify", "cta": "focus", "metric": "explain", "demo": "explain", "list": "explain"}


def purpose_for(role: str | None, intent: str | None = None) -> str:
    """The editorial purpose of a picture from the idea's role and the picture's intent."""
    return _INTENT_PURPOSE.get(str(intent or "")) or _ROLE_PURPOSE.get(str(role or ""), "explain")


def resolve(plan: dict, segments: list[Resolved], words: list[Word], total: float) -> tuple[list[Insert], list[str], list[str]]:
    """Word-anchored inserts -> output times. Returns (inserts, errors, warnings)."""
    errors: list[str] = []
    warnings: list[str] = []
    inserts: list[Insert] = []
    times = output_times(segments, words)
    raw = plan.get("inserts") or []
    if not isinstance(raw, list):
        return [], ["inserts must be a list"], []
    seen: set[str] = set()
    for i, ins in enumerate(raw, 1):
        label = f"insert {i} ({ins.get('id', '?')})"
        if ins.get("purpose") is not None and ins.get("purpose") not in EFFECT_PURPOSES:
            errors.append(f"{label}: purpose must be one of {', '.join(EFFECT_PURPOSES)} (got {ins.get('purpose')!r})")
        iid = ins.get("id")
        if not iid or iid in seen:
            errors.append(f"{label}: needs a unique id")
        seen.add(iid)
        if not str(ins.get("reason", "")).strip():
            errors.append(f"{label}: give a reason for this insert")
        f = str(ins.get("file", ""))
        if not f.startswith("inserts/") or ".." in f:
            errors.append(f"{label}: file must be inside the project's inserts/ folder (got {f!r})")
        a, b = ins.get("from_word"), ins.get("to_word", ins.get("from_word"))
        if a not in times or b not in times:
            errors.append(f"{label}: from_word/to_word must be words kept in the reel (got {a!r}, {b!r})")
            continue
        start, end = times[a][0], times[b][1]
        if end <= start:
            errors.append(f"{label}: to_word plays before from_word")
            continue
        # J/L-cuts: the picture arrives before its words (video_in_ms) or stays after them (video_out_ms)
        lead_ms, tail_ms = ins.get("video_in_ms", 0), ins.get("video_out_ms", 0)
        tail_max = SPEECH_TAIL_MS if ins.get("source") == "speech" else LEAD_RANGE_MS[1]   # a set phrase holds to be read
        if not all(isinstance(v, (int, float)) and LEAD_RANGE_MS[0] <= v <= top
                   for v, top in ((lead_ms, LEAD_RANGE_MS[1]), (tail_ms, tail_max))):
            errors.append(f"{label}: video_in_ms and video_out_ms must be {LEAD_RANGE_MS[0]}-{tail_max} ms")
            continue
        words_start, words_end = start, end
        start, end = max(start - lead_ms / 1000, 0.0), min(end + tail_ms / 1000, total)
        mode = ins.get("mode", "overlay")
        if mode not in ("overlay", "card", "behind", "stage"):
            errors.append(f"{label}: mode must be overlay, card, behind or stage")
            continue
        if mode == "stage":
            # A clip in the free space a layout leaves: the speaker keeps a window beside it (Phase 17). One shot only.
            from reels.render.layout import resolve as resolve_layout

            s0, s1 = words_start, min(words_end, total)
            idx, t = -1, 0.0
            for k, sg in enumerate(segments):
                if t - 1e-6 <= s0 and s1 <= t + sg.duration + 1e-6:
                    idx = k
                    s0, s1 = max(start, t), min(end, t + sg.duration)      # a J/L offset never leaves the shot
                t += sg.duration
            lay = resolve_layout(segments[idx].layout) if idx >= 0 else None
            if idx < 0:
                errors.append(f"{label}: a stage clip must stay inside one shot (its words cross a cut)")
            elif lay.stage[2] * lay.stage[3] <= 0:
                errors.append(f"{label}: this shot has no stage: give its segment a `layout` (lower_stage, split_50_50 or blur_chapter)")
            elif ins.get("slot", "full") not in STAGE_SLOTS:
                errors.append(f"{label}: slot must be one of {', '.join(STAGE_SLOTS)} (two clips side by side make a before/after canvas)")
            else:
                inserts.append(Insert(iid, f, round(s0, 3), round(s1, 3), 0.5, 0.5, 1.0, ins.get("reason", ""),
                                      mode="stage", segment=idx, stage_box=stage_slot(lay.stage, ins.get("slot", "full"))))
            continue
        if mode == "behind":
            # Text behind the speaker's head: a person matte puts them in front of it. Frame-aligned so matte and
            # picture pair exactly; one shot only, so the matte follows one framing.
            s0, s1 = round(start * FPS) / FPS, round(min(end, total) * FPS) / FPS
            if not BEHIND_S[0] <= s1 - s0 <= BEHIND_S[1]:
                errors.append(f"{label}: behind text lasts {s1 - s0:.1f} s; keep it {BEHIND_S[0]:g}-{BEHIND_S[1]:g} s")
                continue
            seg_idx, t = -1, 0.0
            for k, sg in enumerate(segments):
                if t - 1e-6 <= s0 and s1 <= t + sg.duration + 1e-6:
                    seg_idx = k
                t += sg.duration
            if seg_idx < 0:
                errors.append(f"{label}: behind text must stay inside one shot (its words cross a cut)")
                continue
            engine = ins.get("engine", "rvm")
            if engine not in ("rvm", "mediapipe"):
                errors.append(f"{label}: engine must be rvm or mediapipe")
                continue
            if segments[seg_idx].zoom > BEHIND_MAX_ZOOM:
                # Measured on the creator's close-up: 67% of the text visible on a 1.12x shot, 84% at 1.0x.
                warnings.append(f"{label}: on a {segments[seg_idx].zoom:g}x shot the head fills the top of the frame; "
                                f"behind text reads best on a 1.0x shot (QA needs 70% of it visible)")
            inserts.append(Insert(iid, f, round(s0, 4), round(s1, 4), 0.5, 0.5, 1.0, ins.get("reason", ""),
                                  mode="behind", segment=seg_idx, engine=engine))
            continue
        if mode == "card":
            vo = bool(ins.get("voiceover"))
            if vo:
                allow = (plan.get("voiceover") or {}) if isinstance(plan.get("voiceover"), dict) else {}
                if not allow.get("allow"):
                    errors.append(f"{label}: a voice-over card (no speaker window) needs the creator's OK: set "
                                  f"\"voiceover\": {{\"allow\": true}} in the plan only when they have allowed it")
                    continue
                if end - start > VOICEOVER_MAX_S:
                    errors.append(f"{label}: a voice-over card lasts at most {VOICEOVER_MAX_S:g} s (this one {end - start:.1f} s)")
                    continue
                if start < VOICEOVER_EDGE_S or end > total - VOICEOVER_EDGE_S:
                    errors.append(f"{label}: a voice-over card must start and end on the speaker "
                                  f"({VOICEOVER_EDGE_S:g} s of the speaker before and after)")
                    continue
                if any(c.mode == "card" and getattr(c, "voiceover", False) and c.start - VOICEOVER_EDGE_S < end and start < c.end + VOICEOVER_EDGE_S
                       for c in inserts):
                    errors.append(f"{label}: give the speaker {VOICEOVER_EDGE_S:g} s between voice-over cards")
                    continue
            limit = VOICEOVER_MAX_S if vo else CARD_DOCK_MAX_S if ins.get("captions") == "dock" else CARD_PIP_MAX_S if ins.get("pip") else CARD_MAX_S
            if end - start > limit:
                # A UI demo needs 3-9 s to show its steps (technique graphics-ui-demo); the 2.5 s card limit made
                # every real demo warn (Video_2 test). Docked captions keep the speaker's words on screen.
                warnings.append(f"{label}: a {end - start:.1f} s card hides the speaker; this kind of card works at "
                                f"{limit:g} s or less")
            dock_y = 0
            if ins.get("captions") == "dock":
                dock_y = int(ins.get("dock_y") or template_dock_y(ins.get("template")) or DOCK_Y_DEFAULT)
            elif ins.get("captions") not in (None, "hide"):
                errors.append(f"{label}: captions must be dock or hide")
                continue
            inserts.append(Insert(iid, f, round(start, 3), round(min(end, total), 3), 0.5, 0.5, 1.0,
                                  ins.get("reason", ""), mode="card", dock_y=dock_y, voiceover=vo))
            continue
        x, y = ins.get("x", 0.5), ins.get("y", 0.5)
        scale = ins.get("scale", 1.0)
        if not (isinstance(x, (int, float)) and isinstance(y, (int, float)) and 0 <= x <= 1 and 0 <= y <= 1):
            errors.append(f"{label}: x and y must be between 0 and 1")
            continue
        if not (isinstance(scale, (int, float)) and SCALE_RANGE[0] <= scale <= SCALE_RANGE[1]):
            errors.append(f"{label}: scale must be {SCALE_RANGE[0]}-{SCALE_RANGE[1]} (share of frame width)")
            continue
        if ins.get("place") not in (None, "auto"):
            errors.append(f"{label}: place must be auto (or leave it out and set x, y, scale yourself)")
            continue
        inserts.append(Insert(iid, f, round(start, 3), round(min(end, total), 3), float(x), float(y),
                              float(scale), ins.get("reason", ""), band=bool(ins.get("band", False)),
                              place=ins.get("place") or ""))
    pair = {str(e.get("id")): str((e.get("data") or {}).get("split") and e.get("from_word")) for e in raw if isinstance(e, dict)}
    for p, q in zip(sorted(inserts, key=lambda k: k.start), sorted(inserts, key=lambda k: k.start)[1:]):
        if pair.get(p.id) not in (None, "", "None") and pair.get(p.id) == pair.get(q.id):
            continue                  # the two halves of a word split around the head: one design, side by side
        if q.start < p.end:
            warnings.append(f"inserts {p.id} and {q.id} overlap in time; one covers the other")
    by_id = {str(e.get("id")): str(e.get("template") or "") for e in raw if isinstance(e, dict)}
    purposes = {str(e.get("id")): str(e.get("purpose") or "") for e in raw if isinstance(e, dict)}
    entries = {str(e.get("id")): e for e in raw if isinstance(e, dict)}
    for i in inserts:
        i.template = by_id.get(i.id, "")
        i.purpose = purposes.get(i.id, "")
        i.source = str((entries.get(i.id) or {}).get("source") or "")
        i.actions = actions_of(entries.get(i.id) or {}, times, i.start, i.end)
        try:
            i.motion = insert_motion(entries.get(i.id) or {}, times, i.start, i.end, i.mode)
        except ValueError as exc:
            errors.append(f"insert {i.id}: {exc}")
        fol = (entries.get(i.id) or {}).get("follow")
        if fol not in (None, "", "none"):
            if fol not in FOLLOW:
                errors.append(f"insert {i.id}: follow must be one of {', '.join(FOLLOW)}")
            elif i.mode != "overlay":
                errors.append(f"insert {i.id}: only an overlay can follow the {fol} (a {i.mode} does not move)")
            else:
                i.follow = str(fol)
    return inserts, errors, warnings


FOLLOW = ("face",)
FOLLOW_MAX = 0.15        # the furthest a following graphic travels from where it was placed (share of the frame)
FOLLOW_KEYS = 14         # keys per window: enough to ride a head turn, few enough for a short FFmpeg expression


def follow_track(start: float, end: float, faces_out: list, strength: float = 1.0, jump: float = 0.08) -> dict | None:
    """x/y offset tracks (shares of the frame, seconds from `start`) that move a graphic with the speaker's face.

    The face centre is averaged per step (FOLLOW_KEYS steps over the window), smoothed over its neighbours, measured
    from where it was at the start, and clamped to FOLLOW_MAX. A step that jumps more than `jump` is a cut, not a
    head move: the graphic holds there instead of flying across the frame. None when there is no face to follow."""
    from reels.render.keyframes import Key, Track

    span = end - start
    pts = [(t, (b[0] + b[2] / 2) / 1080, (b[1] + b[3] / 2) / 1920) for t, b in faces_out if start <= t <= end]
    if span <= 0 or len(pts) < 2:
        return None
    n = max(2, min(FOLLOW_KEYS, int(span / 0.25) + 1))
    step = span / (n - 1)
    buckets = []
    for k in range(n):
        near = [(x, y) for t, x, y in pts if abs(t - (start + k * step)) <= step / 2 + 1e-6]
        buckets.append((sum(x for x, _ in near) / len(near), sum(y for _, y in near) / len(near)) if near else None)
    last = next(b for b in buckets if b is not None)
    filled, held = [], False
    for b in buckets:
        if b is None or held or abs(b[0] - last[0]) > jump or abs(b[1] - last[1]) > jump:
            held = held or (b is not None)            # a cut: hold from here on
            filled.append(last)
            continue
        filled.append(b)
        last = b
    sm = [tuple(sum(q[d] for q in filled[max(0, k - 1):k + 2]) / len(filled[max(0, k - 1):k + 2]) for d in (0, 1))
          for k in range(n)]
    x0, y0 = sm[0]
    clamp = lambda v: max(-FOLLOW_MAX, min(FOLLOW_MAX, v * strength))
    xs = [Key(round(k * step, 3), round(clamp(x - x0), 4), "ease-in-out") for k, (x, _) in enumerate(sm)]
    ys = [Key(round(k * step, 3), round(clamp(y - y0), 4), "ease-in-out") for k, (_, y) in enumerate(sm)]
    if max(abs(k.v) for k in xs + ys) < 0.004:
        return None                                    # the head kept still: nothing to follow
    return {"x": Track(xs), "y": Track(ys)}


def insert_motion(entry: dict, times: dict, start: float, end: float, mode: str) -> dict | None:
    """An insert's keyframes (or named move) as tracks on its own clock (seconds from its start). Speed ramps only on a
    stage clip (an opaque clip with no speech of its own); behind-the-head text keeps still (its matte is frame-exact)."""
    from reels.render import keyframes as kf

    spec = dict(entry.get("keyframes") or {})
    if entry.get("move"):
        strength = float(entry.get("move_strength", 1.0))
        if not 0.2 <= strength <= 1.5:
            raise ValueError("move_strength must be 0.2-1.5")
        mv = kf.moves().get(str(entry["move"])) or {}
        if mv and mv.get("for") != "insert":
            raise ValueError(f"move {entry['move']!r} is a camera move for segments, not for a graphic")
        spec = {**kf.move_keys(str(entry["move"]), strength), **spec}      # explicit keys win over the move's
    if not spec:
        return None
    problems = kf.check_keyframes(spec, kf.INSERT_PROPS, "keyframes")
    if problems:
        raise ValueError("; ".join(problems))
    if "speed" in spec and mode != "stage":
        raise ValueError("keyframes.speed (a speed ramp) is for stage clips only")
    if mode == "behind":
        raise ValueError("behind-the-head text cannot move: its matte is cut frame by frame")
    return {prop: kf.track_from_plan(keys, start, end, times, prop) for prop, keys in spec.items()}


TOGGLE = ("scanning", "wi-fi", "wifi", "bluetooth", "location", "mode", "toggle", "switch")


def actions_of(entry: dict, times: dict, start: float, end: float) -> tuple:
    """The moments a graphic shows an action, from its own data: taps and typing in a UI demo, a code being typed,
    a follow button pressed. Times are on the output timeline and inside the graphic's window."""
    data = entry.get("data") or {}
    tpl = str(entry.get("template") or "")
    out: list[tuple[float, str]] = []

    def at(wid):
        return times[wid][0] if isinstance(wid, str) and wid in times else None

    if tpl == "ui-steps":
        for st in data.get("steps") or []:
            t = at(st.get("at"))
            if t is None:
                continue
            row = str(st.get("row", "")).lower()
            kind = {"type": "type", "button": "press"}.get(st.get("do"), "toggle" if any(w in row for w in TOGGLE) else "tap")
            out.append((t, kind))
    elif tpl == "search-pill" and data.get("kind") == "code":
        t = at(data.get("at"))
        out.append((t if t is not None else start + 0.2, "type"))
    elif tpl == "speech-lockup" and isinstance(data.get("sound"), dict):
        t = at(data["sound"].get("at"))            # Speech Design: one sound on the hero word, when the phrase earns it
        if t is not None:
            out.append((t, str(data["sound"].get("kind") or "land")))
    elif tpl == "follow-cta":
        t = at(data.get("at"))                    # pressed on the ask word (render/insert.py TAP_AT), else 45% in
        dur = end - start
        out.append((min(max(t, start + 0.35), end - 0.4) if t is not None else start + min(0.9, dur * 0.45), "press"))
    return tuple((round(t, 3), k) for t, k in out if start - 0.05 <= t <= end)


def has_alpha(pix_fmt: str | None) -> bool:
    return bool(pix_fmt) and any(h in pix_fmt for h in ALPHA_HINTS)


def check_files(project_root: Path, inserts: list[Insert], safe_zone: dict | None = None) -> tuple[list[str], list[str]]:
    """Probe each insert file: exists, decodes, has alpha, fits the frame. Fills width/height."""
    from reels.ff import FFmpegError, ffprobe_json

    errors: list[str] = []
    warnings: list[str] = []
    zone = safe_zone or {"x": [65, 1015], "y": [270, 1250]}
    for ins in inserts:
        path = project_root / ins.file
        if not path.is_file():
            errors.append(f"insert {ins.id}: {ins.file} not found")
            continue
        try:
            v = next(s for s in ffprobe_json(path)["streams"] if s.get("codec_type") == "video")
        except (FFmpegError, StopIteration):
            errors.append(f"insert {ins.id}: {ins.file} has no readable video stream")
            continue
        ins.width, ins.height = int(v["width"]), int(v["height"])
        if ins.mode == "stage":
            continue             # opaque, any aspect: it is cover-cropped to the stage
        if ins.mode in ("card", "behind"):
            if abs(ins.width / ins.height - OUT_W / OUT_H) > 0.01:
                errors.append(f"insert {ins.id}: a {ins.mode} insert must be a 9:16 canvas (got {ins.width}x{ins.height})")
            if ins.mode == "behind" and not has_alpha(v.get("pix_fmt")):
                errors.append(f"insert {ins.id}: behind text needs an alpha channel (ProRes 4444 .mov)")
            continue
        if not has_alpha(v.get("pix_fmt")) and v.get("codec_name") != "vp9":
            errors.append(f"insert {ins.id}: {ins.file} has no alpha channel (pix_fmt {v.get('pix_fmt')}); it "
                          "would cover the video with a solid box. Render it as ProRes 4444 .mov")
            continue
        ins.content = painted_box(path) or ins.content
        coverage = visible_share(path)
        if coverage is not None and coverage < 0.02:
            # Found while testing: FFmpeg's drawbox leaves alpha untouched, so a "button" rendered
            # fully transparent and the insert silently showed nothing.
            warnings.append(f"insert {ins.id}: {ins.file} is almost fully transparent at its midpoint "
                            f"({coverage:.0%} visible); check that its background and shapes are painted")
        # The painted part decides: transparent canvas margins may hang off the frame harmlessly.
        x0, y0, x1, y1 = painted_rect(ins)
        if x0 < 0 or y0 < 0 or x1 > OUT_W or y1 > OUT_H:
            errors.append(f"insert {ins.id}: at x {ins.x}, y {ins.y}, scale {ins.scale} it runs off the frame")
        elif x0 < zone["x"][0] or x1 > zone["x"][1] or y0 < zone["y"][0] or \
                y1 > (zone.get("band_bottom", zone["y"][1]) if ins.band else zone["y"][1]):
            warnings.append(f"insert {ins.id}: partly outside the platform safe zone; app buttons may cover it")
    return errors, warnings


FACE_MARGIN_PX = 60          # clear air around the head; at 5-10 px a button still read as "touching the head" (frame review)
CAPTION_BAND_PX = 300        # captions sit in the bottom of the safe zone; inserts stay above this band


def _hits(a: tuple, b: tuple) -> bool:
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


def face_zone(f: tuple, m: int = FACE_MARGIN_PX) -> tuple:
    """The face box plus air, extended up for the hair. Detectors box brows to chin; on the creator's clip
    an allowance of half a face height left a follow button resting on the hair crown (frame review),
    so the head is taken as 0.8 face heights above the box and 0.2 face widths either side, plus the margin."""
    w, h = f[2] - f[0], f[3] - f[1]
    side = int(0.2 * w)        # hair and ears reach past the detector's box on both sides
    return (f[0] - side - m, f[1] - int(0.8 * h) - m, f[2] + side + m, f[3] + m)


def touches_face(rect: tuple, f: tuple) -> bool:
    return _hits(rect, face_zone(f))


def painted_rect(ins: Insert) -> tuple[int, int, int, int]:
    """(x0, y0, x1, y1) of the insert's painted pixels on the 1080x1920 frame."""
    x, y, w, h = box(ins)
    c = ins.content
    return (int(x + c[0] * w), int(y + c[1] * h), int(x + c[2] * w), int(y + c[3] * h))


def face_hits(inserts: list[Insert], faces_out: list[tuple[float, tuple]]) -> list[tuple[str, float]]:
    """(insert id, first time) for every insert whose box touches a face (plus margin) while it is on screen.

    Unlike captions (which may cross a forehead), an insert must never sit on any part of a face:
    a "FOLLOW" button over someone's face reads as a mistake on every kind of video.
    `faces_out` is qa.checks.faces_in_output(): faces mapped through each segment's crop.
    """
    out = []
    for ins in inserts:
        if ins.mode in ("card", "behind", "stage"):
            continue             # a card hides the speaker; behind text sits under the matted speaker; the stage is clear of the window by construction
        rect = painted_rect(ins)
        for t, f in faces_out:
            if ins.start <= t <= ins.end and touches_face(rect, f):
                out.append((ins.id, round(t, 2)))
                break
    return out


def _bottom(ins: Insert, zone: dict) -> float:
    """Lowest edge an insert may paint to: the caption band's floor for a band chip, else the top of the caption
    band, never below the safe zone's floor (the app's own UI sits there)."""
    if "band_top" not in zone:
        return zone["y"][1] - (0 if ins.band else CAPTION_BAND_PX)
    return zone["band_bottom"] if ins.band else min(zone["band_top"], zone["y"][1])


def free_spot(ins: Insert, faces_out: list[tuple[float, tuple]], zone: dict) -> tuple[float, float] | None:
    """A centre (x, y), as 0-1 shares of the frame, where the insert's paint stays inside the safe zone,
    off every face (and hair) during its window and above the caption band (unless it takes the band). Tries the spots nearest the
    requested position first, so it moves as little as possible. None if nothing fits at this size."""
    from dataclasses import replace

    faces = [face_zone(f) for t, f in faces_out if ins.start <= t <= ins.end]
    top, bottom = zone["y"][0], _bottom(ins, zone)
    left, right = zone["x"][0], zone["x"][1]
    cands = [(cx / 100, cy / 1000) for cx in range(5, 96) for cy in range(50, 951, 5)]
    cands.sort(key=lambda c: (c[0] - ins.x) ** 2 + (c[1] - ins.y) ** 2)
    for cx, cy in cands:
        r = painted_rect(replace(ins, x=cx, y=cy))
        if r[0] < left or r[2] > right or r[1] < top or r[3] > bottom:
            continue
        if not any(_hits(r, f) for f in faces):
            return round(cx, 3), round(cy, 3)
    return None


def free_y(ins: Insert, faces_out: list[tuple[float, tuple]], zone: dict) -> float | None:
    """Like free_spot, keeping the requested x."""
    from dataclasses import replace

    faces = [face_zone(f) for t, f in faces_out if ins.start <= t <= ins.end]
    top, bottom = zone["y"][0], _bottom(ins, zone)
    for cy in sorted(range(50, 951, 5), key=lambda v: abs(v / 1000 - ins.y)):
        r = painted_rect(replace(ins, y=cy / 1000))
        if r[1] >= top and r[3] <= bottom and not any(_hits(r, f) for f in faces):
            return round(cy / 1000, 3)
    return None


def painted_box(path: Path, samples: int = 5) -> tuple | None:
    """Union of the painted (alpha > 10%) area over a few frames, as fractions of the canvas."""
    import subprocess

    import numpy as np

    from reels.ff import ffprobe_json, tool

    try:
        data = ffprobe_json(path)
        v = next(s for s in data["streams"] if s.get("codec_type") == "video")
        w, h = int(v["width"]), int(v["height"])
        duration = float(data["format"].get("duration") or 0)
        found = None
        for k in range(samples):
            t = duration * (k + 0.5) / samples
            out = subprocess.run([tool("ffmpeg"), "-v", "error", "-ss", f"{t:.3f}", "-i", str(path), "-frames:v", "1",
                                  "-vf", "alphaextract", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                                 capture_output=True, timeout=60)
            if out.returncode or len(out.stdout) < w * h:
                continue
            ys, xs = np.nonzero(np.frombuffer(out.stdout[:w * h], dtype=np.uint8).reshape(h, w) > 25)
            if not len(xs):
                continue
            b = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
            found = b if found is None else (min(found[0], b[0]), min(found[1], b[1]),
                                             max(found[2], b[2]), max(found[3], b[3]))
    except Exception:
        return None
    return (found[0] / w, found[1] / h, found[2] / w, found[3] / h) if found else None


def visible_share(path: Path) -> float | None:
    """Mean alpha (0-1) of the insert's middle frame; None if it cannot be measured."""
    import subprocess

    from reels.ff import ffprobe_json, tool

    try:
        duration = float(ffprobe_json(path)["format"].get("duration") or 0)
        out = subprocess.run([tool("ffmpeg"), "-v", "error", "-ss", f"{duration / 2:.3f}", "-i", str(path),
                              "-frames:v", "1", "-vf", "alphaextract,scale=1:1", "-f", "rawvideo",
                              "-pix_fmt", "gray", "-"], capture_output=True, timeout=60)
    except Exception:
        return None
    return out.stdout[0] / 255 if out.returncode == 0 and out.stdout else None


VOICEOVER_MAX_S = 13.0      # a voice-over card (no speaker window) never runs longer, and starts and ends on the speaker
VOICEOVER_EDGE_S = 1.0      # the speaker is on screen this long before the first and after the last voice-over card
SPEECH_TAIL_MS = 900       # a designed phrase may hold this long after its last word (plan/speech_design.settle)
LEAD_RANGE_MS = (0, 300)    # video_in_ms / video_out_ms: J- and L-cut offsets for graphics (150-300 ms reads as a cut)
STAGE_SLOTS = ("full", "left", "right", "top", "bottom")
SLOT_GAP = 24


def stage_slot(stage: tuple, slot: str) -> tuple:
    """A part of the layout's free stage (x, y, w, h): two clips in `left` and `right` (or `top` and `bottom`) make a
    before/after canvas (Phase 17), the raw take small beside the finished result."""
    x, y, w, h = stage
    hw, hh = (w - SLOT_GAP) // 2 // 2 * 2, (h - SLOT_GAP) // 2 // 2 * 2
    return {"full": (x, y, w, h), "left": (x, y, hw, h), "right": (x + w - hw, y, hw, h),
            "top": (x, y, w, hh), "bottom": (x, y + h - hh, w, hh)}[slot]


def box(ins: Insert) -> tuple[int, int, int, int]:
    """(x, y, width, height) of the insert on the 1080x1920 frame, even numbers for yuv420p."""
    w = max(2, int(OUT_W * ins.scale) // 2 * 2)
    h = max(2, int(w * (ins.height / ins.width if ins.width else 1)) // 2 * 2)
    x = int(ins.x * OUT_W - w / 2)
    y = int(ins.y * OUT_H - h / 2)
    return x, y, w, h
