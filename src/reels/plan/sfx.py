"""Sound effects on word IDs: explicit cues in the plan plus the preset's "a sound on every move" rules.

The kit is an Earshot render (MIT tool; outputs free for any use) in sfx/<kit>/ with kit.lock.json, which records
each take's onset and peak; `kit: wyzowl` instead loads wyzowl/sfx-kit (CC0, plan/sfx_wyzowl.py). A cue never carries seconds: it names a word, a segment cut or an insert, and the
take is placed so its onset (ticks, pops) or its peak (whooshes) lands exactly on that moment, as the lock's
`align` says. All cues are pre-mixed into one stem (sfx_stem.wav) that the render mixes under the voice and QA
re-measures for timing.

    "sfx": [
      {"id": "s1", "sound": "pop", "at_word": "w_0042", "gain_db": -2, "reason": "lands the number"},
      {"id": "s2", "sound": "whoosh.short", "at_cut": "s1-turn", "reason": "the turn"},
      {"id": "s3", "sound": "tick.crisp", "at_insert": "chip-1", "reason": "chip appears"}
    ]

Preset rules (captions are not moves; graphics and cards are):
    sfx: {kit: crisp, level_db: -4, auto: {insert_in: pop, card_in: whoosh.short, punch_in: none}}
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from reels.paths import find_repo_root
from reels.plan.inserts import output_times
from reels.plan.schema import Resolved

GAIN_RANGE = (-24.0, 6.0)
AUTO_MIN_START_S = 0.15
CARD_LEAD_S = 0.18          # whoosh peak this long before the card's first word     # no automatic sound for a graphic that opens the reel
# The sound each typed transition (render/transitions.py) makes at its cut; absent = silent.
TRANSITION_SOUND = {"whip-left": "whoosh.short", "whip-right": "whoosh.short", "whip-up": "whoosh.short",
                    "zoom-blur": "whoosh.short", "crash-zoom": "hit", "shake": "hit", "flash-white": "hit",
                    "glitch": "snap", "rgb-split": "tick.crisp", "exposure": "swell"}
MIN_GAP_S = 0.12            # two cues closer than this collapse into the first: a machine-gun of ticks reads as a glitch
RENDER_HINT = "earshot kit render sfx/kit.json --out sfx/{kit}"


@dataclass
class Cue:
    id: str
    sound: str
    time: float          # the moment on the output timeline the sound lands on
    start: float         # where the take starts (time minus its onset or peak)
    file: str            # path relative to the repo
    gain_db: float
    reason: str
    align: str = "onset"   # what lands on `time`: the take's onset (ticks, pops) or its peak (whooshes)


def load_kit(kit: str, repo: Path | None = None) -> dict:
    repo = repo or find_repo_root()
    lock = repo / "sfx" / kit / "kit.lock.json"
    if not lock.exists():
        raise FileNotFoundError(f"No SFX kit sfx/{kit}/kit.lock.json. Render it once: {RENDER_HINT.format(kit=kit)}")
    data = json.loads(lock.read_text(encoding="utf-8"))
    if data.get("kit") == "wyzowl":                      # wyzowl/sfx-kit (CC0): its catalogue is the role table
        from reels.plan.sfx_wyzowl import load as load_wyzowl

        return load_wyzowl(lock, data)
    roles = {r: v for r, v in (data.get("roles") or {}).items() if v and v.get("takes")}
    missing = [t["file"] for v in roles.values() for t in v["takes"] if not (lock.parent / t["file"]).exists()]
    if missing:
        raise FileNotFoundError(f"sfx/{kit}/ is missing {len(missing)} take(s) (e.g. {missing[0]}); "
                                f"re-render: {RENDER_HINT.format(kit=kit)}")
    return {"dir": lock.parent, "roles": roles}


def _take(kit: dict, role: str, n: int) -> tuple[str, float]:
    """File (repo-relative) and the offset from file start to the moment that must land on the beat.
    The lock's onset/peak are measured on the take itself, so placement needs no guessing."""
    spec = kit["roles"][role]
    take = spec["takes"][n % len(spec["takes"])]          # rotate takes so repeats never sound identical
    offset = take["peak_s"] if spec.get("align") == "peak" else take["onset_s"]
    rel = (kit["dir"] / take["file"]).relative_to(find_repo_root())
    return str(rel).replace("\\", "/"), float(offset)


def _under_voice_db(kit: dict, role: str, n: int, start: float, times: dict) -> float:
    """Opt-in (preset `sfx.under_voice: true`): the kit's recommended level when a sound overlaps speech, e.g. -4 dB
    for a hard whoosh. Zero when the kit has no figure or the sound sits in a pause."""
    spec = kit["roles"][role]
    db = spec.get("under_voiceover_db")
    if not db:
        return 0.0
    take = spec["takes"][n % len(spec["takes"])]
    end = start + float(take.get("duration_s") or 0.0)
    return float(db) if any(w0 < end and w1 > start for w0, w1 in times.values()) else 0.0


def resolve(plan: dict, segments: list[Resolved], words: list, inserts: list, preset: dict,
            kit: dict | None, moments: list | None = None) -> tuple[list[Cue], list[str], list[str]]:
    """Explicit and automatic cues -> placed takes. Returns (cues, errors, warnings)."""
    errors: list[str] = []
    warnings: list[str] = []
    cfg = preset.get("sfx") if isinstance(preset.get("sfx"), dict) else {}
    raw = plan.get("sfx") or []
    auto = (cfg.get("auto") or {}) if plan.get("sfx_auto", True) else {}
    from reels.plan.moments import quiet_windows, sfx_cues

    moment_cues = sfx_cues(moments or [])
    quiet = quiet_windows(moments or [])
    if not raw and not moment_cues and not any(v and v != "none" for v in auto.values()):
        return [], [], []
    if kit is None:
        return [], ["sfx: no kit loaded"], []
    times = output_times(segments, words)
    cut_times, t = {}, 0.0
    for s in segments:
        cut_times[s.id] = round(t, 4)
        t += s.duration
    ins_by_id = {i.id: i for i in inserts}
    level = float(cfg.get("level_db", 0))
    wanted: list[tuple[str, str, float, float, str]] = []   # id, role, time, gain, reason

    for k, c in enumerate(raw if isinstance(raw, list) else [], 1):
        label = f"sfx {k} ({c.get('id', '?')})"
        role = c.get("sound")
        if role not in kit["roles"]:
            errors.append(f"{label}: sound {role!r} is not in the kit (have: {', '.join(sorted(kit['roles']))})")
            continue
        if not str(c.get("reason", "")).strip():
            errors.append(f"{label}: give a reason for this sound")
        gain = c.get("gain_db", 0)
        if not isinstance(gain, (int, float)) or not GAIN_RANGE[0] <= gain <= GAIN_RANGE[1]:
            errors.append(f"{label}: gain_db must be {GAIN_RANGE[0]:g} to {GAIN_RANGE[1]:g}")
            continue
        anchors = [a for a in ("at_word", "at_cut", "at_insert") if a in c]
        if len(anchors) != 1:
            errors.append(f"{label}: give exactly one of at_word, at_cut, at_insert")
            continue
        a = anchors[0]
        if a == "at_word" and c[a] in times:
            when = times[c[a]][0]
        elif a == "at_cut" and c[a] in cut_times:
            when = cut_times[c[a]]
        elif a == "at_insert" and c[a] in ins_by_id:
            when = ins_by_id[c[a]].start
        else:
            errors.append(f"{label}: {a} {c[a]!r} is not in the reel")
            continue
        wanted.append((c.get("id") or f"sfx{k}", role, when, float(gain) + level, c.get("reason", "")))

    for mc in moment_cues:
        if mc["sound"] in kit["roles"]:
            wanted.append((mc["id"], mc["sound"], mc["at_time"], mc["gain_db"] + level, mc["reason"]))
        else:
            warnings.append(f"sfx {mc['id']}: {mc['sound']!r} not in the kit; skipped")

    def rule(name: str) -> str | None:
        role = auto.get(name)
        if not role or role == "none":
            return None
        if role not in kit["roles"]:
            warnings.append(f"preset sfx.auto.{name}: {role!r} not in the kit; rule skipped")
            return None
        return role

    explicit_inserts = {c.get("at_insert") for c in raw if isinstance(c, dict)}
    if auto.get("beats"):
        # Phase 18: the picture plan's graphics sound by their family (plan/sound.py); the older insert_in / card_in
        # rules step aside for the inserts the grammar covers, so one graphic never gets two entry sounds.
        from reels.plan.sound import beat_cues

        emph = [(w, times[w][0]) for w in ((plan.get("captions") or {}).get("emphasis") or []) if w in times]
        beats, notes = beat_cues([i for i in inserts if i.id not in explicit_inserts], kit["roles"], level, auto, emph, quiet)
        wanted += [(b.id, b.role, b.time, b.gain_db, b.reason) for b in beats]
        warnings += [f"sound: {n}" for n in notes]
    for ins in inserts:
        if ins.id in explicit_inserts or auto.get("beats"):
            continue
        role = rule("card_in" if getattr(ins, "mode", "overlay") == "card" else "insert_in")
        if role and any(q0 <= ins.start <= q1 for q0, q1 in quiet):
            continue                      # inside a quiet moment (a secret, a question): no automatic sound
        if role and ins.start < AUTO_MIN_START_S:
            continue                      # the reel's first frame: a whoosh would lose its lead-in, a pop reads as a glitch
        if role:
            # A pop under speech was masked (+0.7 dB over the voice in the Phase 6 demo); whooshes on cards read fine.
            boost = 3 if getattr(ins, "mode", "overlay") == "overlay" else -2
            # A card's whoosh peaks just before the word it introduces, never on it: in the creative demo it landed
            # on "first setting" and masked the one word the card was about.
            at = ins.start - CARD_LEAD_S if getattr(ins, "mode", "overlay") == "card" else ins.start
            wanted.append((f"auto-{ins.id}", role, at, level + boost, f"auto: {ins.id} appears"))
    role = rule("punch_in")
    if role:
        for a, b in zip(segments, segments[1:]):
            if a.zoom != b.zoom:
                wanted.append((f"auto-cut-{b.id}", role, cut_times[b.id], level - 6, "auto: punch-in changes"))

    if auto.get("transitions", True) is not False:
        # A typed transition is a movement the eye sees, so the ear gets its sound (a whip whooshes, a crash zoom hits).
        # Quiet ones (dip, focus pull, colour bloom, iris) stay silent: they are breaths, not events.
        for b in segments[1:]:
            role = TRANSITION_SOUND.get(getattr(b, "transition", "ease"))
            if role and role in kit["roles"] and b.id in cut_times:
                wanted.append((f"auto-tr-{b.id}", role, cut_times[b.id], level - 3, f"auto: {b.transition} transition"))

    cues: list[Cue] = []
    counts: dict[str, int] = {}
    for cid, role, when, gain, reason in sorted(wanted, key=lambda w: w[2]):
        if cues and when - cues[-1].time < MIN_GAP_S:
            warnings.append(f"sfx {cid}: within {MIN_GAP_S * 1000:.0f} ms of {cues[-1].id}; dropped")
            continue
        n = counts.get(role, 0)
        counts[role] = n + 1
        file, offset = _take(kit, role, n)
        start = when - offset
        if cfg.get("under_voice") is True:
            gain += _under_voice_db(kit, role, n, start, times)
        if start < 0:
            warnings.append(f"sfx {cid}: starts before the reel; its lead-in is cut")
        align = "peak" if kit["roles"][role].get("align") == "peak" else "onset"
        cues.append(Cue(cid, role, round(when, 4), round(start, 4), file, round(gain, 2), reason, align))
    return cues, errors, warnings


def stem_command(cues: list[Cue], duration: float, out_name: str, repo: Path) -> tuple[list[str], str]:
    """FFmpeg inputs and filtergraph that mix all cues into one 48 kHz stereo stem of the reel's length."""
    import os

    inputs: list[str] = []
    chains: list[str] = []
    for k, c in enumerate(cues):
        trim = max(-c.start, 0.0)
        delay_ms = int(round(max(c.start, 0.0) * 1000))
        inputs += ["-i", str(repo / c.file)]
        chains.append(f"[{k}:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=start={trim:.4f},"
                      f"asetpts=PTS-STARTPTS,volume={c.gain_db:+.2f}dB,adelay={delay_ms}|{delay_ms}[c{k}]")
    mix = "".join(f"[c{k}]" for k in range(len(cues)))
    chains.append(f"{mix}amix=inputs={len(cues)}:normalize=0:duration=longest,apad,atrim=duration={duration:.4f}[sfx]")
    return inputs, ";\n".join(chains) + "\n"


def build_stem(cues: list[Cue], duration: float, work: Path) -> Path | None:
    from reels.ff import run, tool

    if not cues:
        return None
    repo = find_repo_root()
    inputs, graph = stem_command(cues, duration, "sfx_stem.wav", repo)
    (work / "sfx_graph.txt").write_text(graph, encoding="utf-8")
    out = work / "sfx_stem.wav"
    run([tool("ffmpeg"), "-y", "-v", "error", *inputs, "-/filter_complex", "sfx_graph.txt", "-map", "[sfx]",
         "-c:a", "pcm_s16le", "-ar", "48000", out.name], cwd=work)
    return out
