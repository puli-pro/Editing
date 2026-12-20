"""Phase 18 sound: decided from what the footage and the picture plan contain, never from habit.

Four jobs, all optional and all measured:

1. Beat cues (`beat_cues`): the Visual Plan's graphics get an entry sound, a quiet exit sound and, at most now and
   then, an emphasis tick on a picked caption word. The sound is chosen from the graphic's family (a card whooshes, a
   number lands, a notification rings) through `BEAT_GRAMMAR`, which names roles every kit shares (`pop`, `tick`,
   `whoosh.short` ...), so the same plan works with the Earshot `crisp` kit and with `wyzowl`. Nothing sounds during a
   graphic shorter than `MIN_BEAT_S`, no more than `MAX_PER_WINDOW` cues fall in any `WINDOW_S`, and emphasis ticks keep
   `EMPHASIS_GAP_S` apart: a machine-gun of ticks reads as a glitch.
2. Take leveling (`take_gains`): the loudness of each run of contiguous segments (one take, picture-only cuts) is
   measured from `analysis/prosody.json` (median voiced word level). A run that sits clearly off the reel's median is
   brought toward it by at most `LEVEL_MAX_DB`; contiguous segments share one gain, so a picture-only cut never steps.
3. Room tone (`room_tone_db`): a seam dip (the 30 ms fade at a jump cut) or a tightened pause must not fall to digital
   silence. The fill sits at the footage's own measured noise floor, clamped to -50..-45 dB; never on a source with a
   music bed (the bed already fills it) and never louder than the speech floor.
4. Music dip (`music_dip`): a narrow cut around 2 kHz on the music path, so speech stays clear on a phone speaker.

`report` lists every number for `reels sound <slug>`; the render uses the same functions, so what is reported is what
is rendered.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass

# Role names every kit answers to (plan/sfx.py): (entry roles, exit roles), first one the kit has wins.
BEAT_GRAMMAR: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    # full-frame cards: the picture changes, so the sound travels
    "card": (("whoosh.short",), ("suck",)),
    # a number or counter lands
    "number": (("land.light", "tick.crisp"), ()),
    # a notification rings
    "notice": (("bell", "pop"), ()),
    # words set large as they are said: a light touch, so runs of them never become a string of pops
    "words": (("land.light", "tick"), ()),
    # a strike or an annotation is a quick mark
    "mark": (("snap", "tick.crisp"), ()),
    # lines, bars and meters build rather than land
    "build": (("tick", "tick.crisp"), ()),
    # a spoken phrase set as a design: silent on entry, runs of them must never become a string of pops; the hero
    # word sounds only when Speech Design gives it a sound (an action, below)
    "speech": ((), ()),
    # anything else that appears over the speaker
    "overlay": (("pop",), ()),
    # a clip or before/after in the stage
    "stage": (("whoosh.short",), ("suck",)),
}

# What an action inside a graphic sounds like (kit roles, first the kit has wins) and how far above the level it sits.
ACTION_SOUND = {"tap": ("text", "click"), "type": ("key", "tick"), "press": ("click.confirm", "click"),
                "toggle": ("snap", "click"),
                # Speech Design's hero sounds (library/playbook/speech_grammar.yaml `sound`): one per phrase that earns it
                "land": ("land.light", "tick"), "hit": ("snap", "pop"), "tick": ("tick.crisp", "tick"),
                "write": ("key", "tick"), "swell": ("whoosh.short", "land.light")}
ACTION_DB = {"tap": -2.0, "type": -3.0, "press": 0.0, "toggle": -2.0,
             "land": -3.0, "hit": -1.0, "tick": -5.0, "write": -7.0, "swell": -6.0}

TEMPLATE_FAMILY = {
    "stat-split": "number", "counter-stack": "number", "chart-story": "build", "prop-meter": "build",
    "waveform": "build", "timeline": "build", "comparison-strike": "mark", "annotation": "mark",
    "notification": "notice", "chapter-card": "card", "section-card": "card", "hook-card": "card",
    "ui-steps": "card", "word-swap": "words", "kinetic-text": "words", "speech-lockup": "speech", "device-screen": "card", "definition-card": "card", "before-after": "stage",
}
CARD_FAMILIES = {"card", "stage"}

MIN_BEAT_S = 1.0           # a graphic shorter than this gets no sound at all (nothing during runs under 1 s)
MAX_PER_WINDOW = 2         # at most this many beat cues in any WINDOW_S
WINDOW_S = 1.0
EMPHASIS_GAP_S = 6.0       # emphasis ticks at least this far apart
EMPHASIS_CLEAR_S = 0.45    # and this far from any graphic's entry or exit
EXIT_MIN_S = 2.0           # only a graphic that stayed this long earns an exit sound
REVEAL_HEADROOM_DB = 2.0   # other entry sounds stay at least this far under a reveal's

LEVEL_MAX_DB = 4.0         # take leveling never moves a run more than this
LEVEL_MIN_DIFF_DB = 1.5    # and only when it sits at least this far from the reel's median
LEVEL_STEP_DB = 0.5

ROOM_TONE_RANGE_DB = (-50.0, -45.0)
MUSIC_DIP_DEFAULT = (2000.0, -3.5)   # centre Hz, gain dB: a speech-presence dip, not a tone change


def family(template: str, mode: str = "overlay") -> str:
    """The sound family of a graphic: its template's family, else a card / stage / overlay by mode."""
    if template in TEMPLATE_FAMILY:
        return TEMPLATE_FAMILY[template]
    if mode == "card":
        return "card"
    if mode == "stage":
        return "stage"
    return "overlay"


def pick(roles: tuple[str, ...], kit_roles) -> str | None:
    return next((r for r in roles if r in kit_roles), None)


@dataclass
class Beat:
    id: str
    role: str
    time: float
    gain_db: float
    reason: str


def beat_cues(inserts: list, kit_roles, level: float, auto: dict, emphasis: list[tuple[str, float]],
              quiet: list[tuple[float, float]] | None = None, min_start: float = 0.15) -> tuple[list[Beat], list[str]]:
    """Entry, exit and emphasis cues for the plan's graphics. `emphasis` is [(word id, output time)] of the words the
    caption plan picks out. Returns (cues, notes about what was left silent and why)."""
    quiet = quiet or []
    notes: list[str] = []
    cues: list[Beat] = []

    def free(t: float) -> bool:
        return not any(q0 <= t <= q1 for q0, q1 in quiet)

    for ins in inserts:
        # Actions inside the graphic sound as what they are (a tap on glass, a key, a confirm, a switch), even on a
        # graphic too short for an entry sound: the follow press is the point of the CTA (audit 2026-12-15).
        for k, (t, kind) in enumerate(getattr(ins, "actions", ()) or ()):
            role = pick(ACTION_SOUND.get(kind, ()), kit_roles)
            if role and t >= min_start and free(t):
                cues.append(Beat(f"act-{ins.id}-{k}", role, t, level + ACTION_DB.get(kind, 0.0), f"action: {kind} in {ins.id}"))
        mode = getattr(ins, "mode", "overlay")
        fam = family(getattr(ins, "template", ""), mode)
        length = ins.end - ins.start
        if length < MIN_BEAT_S:
            notes.append(f"{ins.id}: {length:.1f} s, under {MIN_BEAT_S:g} s: no sound")
            continue
        enter, leave = BEAT_GRAMMAR[fam]
        role = pick(enter, kit_roles)
        if role and ins.start >= min_start and free(ins.start):
            # a card's whoosh peaks just before the word it introduces (plan/sfx.py CARD_LEAD_S); an overlay pops on it
            at = ins.start - (0.18 if fam in CARD_FAMILIES else 0.0)
            boost = 3.0 if fam == "overlay" else -2.0 if fam in CARD_FAMILIES else 0.0
            cues.append(Beat(f"beat-{ins.id}-in", role, at, level + boost, f"beat: {ins.id} ({fam}) appears"))
        if auto.get("beat_out") and length >= EXIT_MIN_S:
            out_role = pick(leave, kit_roles)
            if out_role and free(ins.end):
                cues.append(Beat(f"beat-{ins.id}-out", out_role, ins.end, level - 6.0, f"beat: {ins.id} ({fam}) leaves"))

    if auto.get("emphasis"):
        edges = [t for i in inserts for t in (i.start, i.end)]
        last = -1e9
        for wid, t in sorted(emphasis, key=lambda e: e[1]):
            role = pick(("tick.crisp", "tick"), kit_roles)
            if not role or t - last < EMPHASIS_GAP_S or not free(t) or t < min_start:
                continue
            if any(abs(t - e) < EMPHASIS_CLEAR_S for e in edges):
                continue
            cues.append(Beat(f"beat-emph-{wid}", role, t, level - 8.0, f"beat: picked word {wid}"))
            last = t

    # The loudest cue belongs to the reveal (knowledge base 17.2, 26.4): when the plan marks a picture's purpose as
    # "reveal", every other entry sound sits at least REVEAL_HEADROOM_DB under it, so repeated impacts do not flatten it.
    reveal_ids = {f"beat-{i.id}-in" for i in inserts if getattr(i, "purpose", "") == "reveal"}
    reveal_levels = [c.gain_db for c in cues if c.id in reveal_ids]
    if reveal_levels:
        cap = max(reveal_levels) - REVEAL_HEADROOM_DB
        for c in cues:
            if c.id not in reveal_ids and c.gain_db > cap:
                notes.append(f"{c.id}: held {c.gain_db - cap:.1f} dB down to leave the reveal loudest")
                c.gain_db = cap

    cues.sort(key=lambda c: c.time)
    kept: list[Beat] = []
    for c in cues:                                   # no more than MAX_PER_WINDOW in any WINDOW_S
        recent = [k for k in kept if c.time - k.time < WINDOW_S]
        if len(recent) >= MAX_PER_WINDOW:
            notes.append(f"{c.id}: {len(recent)} cues already within {WINDOW_S:g} s: dropped")
            continue
        kept.append(c)
    return kept, notes


# ---- take leveling -----------------------------------------------------------------------------------------------

def _runs(segments: list) -> list[list[int]]:
    """Indices of segments grouped into runs of picture-only cuts (same source, b starts where a ends)."""
    runs: list[list[int]] = []
    for k, s in enumerate(segments):
        if runs and segments[runs[-1][-1]].source == s.source and abs(s.start - segments[runs[-1][-1]].end) < 0.002:
            runs[-1].append(k)
        else:
            runs.append([k])
    return runs


def run_levels(segments: list, prosody_by_id: dict) -> list[float | None]:
    """Median voiced word level (dB) of each run, None when a run has no measured words."""
    out: list[float | None] = []
    for run in _runs(segments):
        dbs = [prosody_by_id[w]["db"] for k in run for w in segments[k].word_ids
               if w in prosody_by_id and prosody_by_id[w]["db"] > -70]
        out.append(round(statistics.median(dbs), 1) if len(dbs) >= 3 else None)
    return out


def take_gains(segments: list, prosody_by_id: dict) -> tuple[list[float], list[str]]:
    """One gain (dB) per segment. Runs far from the reel's median level move toward it (capped); contiguous segments
    share their run's gain. Returns ([0.0, ...] and a note when nothing was measured)."""
    gains = [0.0] * len(segments)
    levels = run_levels(segments, prosody_by_id)
    measured = [v for v in levels if v is not None]
    if len(_runs(segments)) < 2 or len(measured) < 2:
        return gains, []
    target = statistics.median(measured)
    notes = []
    for run, lv in zip(_runs(segments), levels):
        if lv is None:
            continue
        diff = target - lv
        if abs(diff) < LEVEL_MIN_DIFF_DB:
            continue
        g = max(-LEVEL_MAX_DB, min(LEVEL_MAX_DB, round(diff / LEVEL_STEP_DB) * LEVEL_STEP_DB))
        for k in run:
            gains[k] = g
        notes.append(f"{segments[run[0]].id}..{segments[run[-1]].id}: {lv:.1f} dB against the reel's {target:.1f} dB, {g:+.1f} dB")
    return gains, notes


# ---- room tone and music dip -------------------------------------------------------------------------------------

def room_tone_db(diagnostics: dict | None, preset_audio: dict | None, plan_audio: dict | None = None) -> float | None:
    """Level (dB) of the room-tone fill, or None for none. `audio.room_tone` (plan beats preset): false turns it off,
    a number sets it, anything else ("auto" / true) uses the measured floor of the sources, clamped to -50..-45."""
    setting = (plan_audio or {}).get("room_tone", (preset_audio or {}).get("room_tone", False))
    if setting is False or setting is None:
        return None
    lo, hi = ROOM_TONE_RANGE_DB
    if isinstance(setting, (int, float)) and not isinstance(setting, bool):
        return float(setting)
    sources = list(((diagnostics or {}).get("sources") or {}).values())
    if not sources or any(s.get("music_bed") for s in sources):
        return None                                   # unmeasured, or a bed already fills every gap
    floors = [s["noise_floor_db"] for s in sources if s.get("noise_floor_db") is not None]
    if not floors:
        return None
    return round(max(lo, min(hi, statistics.median(floors))), 1)


def music_dip(preset_audio: dict | None, plan_audio: dict | None = None) -> tuple[float, float] | None:
    """(centre Hz, gain dB) of the speech-presence dip on the music path, or None. `audio.music_dip_db` (plan beats
    preset): a negative number in dB, or false."""
    setting = (plan_audio or {}).get("music_dip_db", (preset_audio or {}).get("music_dip_db", False))
    if not setting:
        return None
    db = MUSIC_DIP_DEFAULT[1] if setting is True else float(setting)
    return (MUSIC_DIP_DEFAULT[0], max(-6.0, min(0.0, db))) if db < 0 else None


def report(segments: list, prosody_by_id: dict, diagnostics: dict | None, preset_audio: dict | None,
           plan_audio: dict | None, cues: list) -> list[str]:
    """Plain lines for `reels sound`."""
    lines = []
    gains, notes = take_gains(segments, prosody_by_id)
    if not prosody_by_id:
        lines.append("leveling: no analysis/prosody.json (run `reels prosody`): nothing measured")
    elif any(gains):
        lines.append(f"leveling: {sum(1 for g in gains if g)} of {len(gains)} segments move")
        lines += [f"  {n}" for n in notes]
    else:
        lines.append("leveling: every take sits within "
                     f"{LEVEL_MIN_DIFF_DB:g} dB of the reel's median; nothing moves")
    rt = room_tone_db(diagnostics, preset_audio, plan_audio)
    lines.append(f"room tone: {rt:+.1f} dB" if rt is not None else "room tone: off (not asked for, a music bed, or no floor measured)")
    md = music_dip(preset_audio, plan_audio)
    lines.append(f"music dip: {md[1]:+.1f} dB at {md[0]:.0f} Hz" if md else "music dip: off")
    lines.append(f"sound cues: {len(cues)}")
    for c in cues:
        lines.append(f"  {c.time:6.2f} s  {c.sound:<14} {c.gain_db:+5.1f} dB  {c.reason}")
    return lines
