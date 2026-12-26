"""`reels profile <slug>`: what this video IS, as signals the technique library can match (analysis/profile.json).

Retrieval is only as good as the description of the video it retrieves for. A profile is a set of named signals,
each measured from the project's own analysis (transcript, faces, look, diagnostics, brief), never guessed:
content (a list? spoken steps? a question hook?), speech (pace, pauses, music bed), footage (close-up, flat light,
backdrop temperature) and intent (goal, language). Techniques declare which signals make them relevant
(library/techniques/*.yaml); `reels techniques select` matches the two.

The vocabulary is closed (SIGNALS below): a technique that names an unknown signal fails validation, so the
library and the profile cannot drift apart silently.
"""

from __future__ import annotations

import json
from pathlib import Path

SIGNALS: dict[str, str] = {
    # content (from the kept transcript, as the viewer reads it)
    "list_content": "two or more numbered items (first/second/third, step 1...)",
    "number_in_hook": "a number beside a noun in the hook ('3 settings')",
    "question_hook": "the opening asks a question",
    "tutorial_steps": "the speaker walks through steps in an app (open, tap, search, enable)",
    "spoken_levels": "a level or state changes in the words (volume full, battery drains, Wi-Fi off)",
    "spoken_metric": "a number worth animating is spoken: 10 or more, or a percentage (\"50 off\", \"zero percent fee\")",
    "spoken_actions": "the viewer is asked to like, save, share or comment",
    "follow_ask": "the speaker asks for a follow",
    "brand_names": "two or more names or brands close together",
    "secret_or_reveal": "a secret, a reveal or a turn ('here's the thing', 'actually')",
    "warning": "a warning or a mistake to avoid",
    "story": "no list and no steps: a single line of thought or a story",
    # length
    "short_reel": "under 30 s",
    "medium_reel": "30-60 s",
    "long_reel": "over 60 s",
    # speech
    "fast_speech": "over 170 words a minute",
    "calm_speech": "under 120 words a minute",
    "energetic_voice": "loudness varies 14 dB or more across words, with clear stress (measured, not guessed)",
    "flat_voice": "loudness varies under 8 dB: a level, even delivery",
    # story (from analysis/story.json)
    "story_contrast": "an idea turns on a contrast or reveal (role turn)",
    "story_steps": "three or more ideas are steps in a how-to",
    "story_proof": "an idea carries proof: a number, a result, an example",
    "story_payoff": "a question is raised early and answered later (open loop with a payoff)",
    "many_pauses": "more than one pause over 0.5 s every 10 s",
    "music_bed": "music under the voice in the source",
    "finished_footage": "finished footage (a film or TV scene, an edited clip): its light and camera are authored",
    "noisy_room": "noise floor above -45 dB",
    # footage
    "close_up": "the face is wider than 28% of the frame",
    "wide_shot": "the face is narrower than 15% of the frame",
    "flat_light": "frame edges about as bright as the subject",
    "dark_footage": "average brightness under 0.36",
    "cool_backdrop": "a neutral or cool wall behind the speaker",
    "warm_backdrop": "a warm wall or room",
    "single_take": "one continuous take (one source, few jumps)",
    "edited_source": "the footage already cuts between shots (analysis/shots.json: 3+ cuts, one every 12 s or more often)",
    "dialogue": "several people talk to each other: the transcript's line changes on a cut to a new shot 4+ times",
    "jump_cuts": "many jumps between takes or trimmed pauses",
    "low_resolution": "source under 1080 px wide or punch-ins upscale it",
    "visual_led": "the picture carries it: speech under 40% of the running time (B-roll, cinematic, walkthroughs)",
    "no_face": "a face in under 20% of the sampled frames",
    "calm_footage": "slow, steady picture (little frame-to-frame change)",
    "dynamic_footage": "fast picture: camera moves, action, quick changes",
    # language and intent
    "lang_telugu": "Telugu speech (captions may use Telugu script)",
    "lang_english": "English speech",
    "mixed_language": "Telugu with English words (Tenglish)",
    "latin_only": "Latin script only (safe for character-splitting text animations)",
    "goal_followers": "the brief's goal is followers",
    "goal_views": "the brief's goal is views",
    "goal_sales": "the brief's goal is sales",
    "has_handle": "the brief gives the creator's handle",
    # the brief's tone, audience and ask (free text in brief.yaml, read by words; see BRIEF_TONES below)
    "tone_energetic": "the brief asks for an energetic, punchy or hype tone",
    "tone_calm": "the brief asks for a calm, warm, gentle or reflective tone",
    "tone_playful": "the brief asks for a playful, fun or witty tone",
    "tone_premium": "the brief asks for a premium, elegant, luxury or cinematic tone",
    "tone_direct": "the brief asks for a direct, confident or no-nonsense tone",
    "audience_beginner": "the brief's audience is new to the topic (beginners, students, first-timers)",
    "audience_expert": "the brief's audience already knows the topic (professionals, developers, experts)",
    "has_cta": "the brief names a call to action",
    "has_must_keep": "the brief lists lines that must stay in the cut",
}

# Free-text brief fields read as signals. Words, not a closed list for the creator: any tone containing one of these
# stems lights the signal; an unknown tone lights nothing and the footage decides alone.
BRIEF_TONES = {
    "tone_energetic": ("energ", "punch", "hype", "fast", "excit", "bold", "loud", "intense", "upbeat"),
    "tone_calm": ("calm", "warm", "gentle", "soft", "reflect", "relax", "slow", "soothing", "intimate", "honest"),
    "tone_playful": ("play", "fun", "witty", "humor", "humour", "cheeky", "light-hearted", "lighthearted", "quirky"),
    "tone_premium": ("premium", "elegan", "luxur", "cinematic", "classy", "refined", "minimal", "sophisticat"),
    "tone_direct": ("direct", "confident", "authorit", "no-nonsense", "straight", "clear", "practical"),
}
BRIEF_AUDIENCES = {
    "audience_beginner": ("beginner", "new to", "student", "first-time", "first time", "newbie", "novice", "everyone",
                          "general", "non-tech", "parents", "elders"),
    "audience_expert": ("expert", "professional", "developer", "engineer", "advanced", "pro ", "pros", "power user",
                        "founder", "marketer"),
}


def brief_signals(brief: dict) -> dict[str, str]:
    """Signals from the brief's free-text fields (tone, audience, call_to_action, must_keep): intent, not measurement,
    so a technique or a style choice can weigh what the creator asked for beside what the footage shows."""
    out: dict[str, str] = {}
    tone = str(brief.get("tone") or "").lower()
    for sig, stems in BRIEF_TONES.items():
        if tone and any(st in tone for st in stems):
            out[sig] = f"tone: {brief.get('tone')}"
    aud = f" {str(brief.get('audience') or '').lower()} "
    for sig, stems in BRIEF_AUDIENCES.items():
        if aud.strip() and any(st in aud for st in stems):
            out[sig] = f"audience: {brief.get('audience')}"
    if str(brief.get("call_to_action") or "").strip():
        out["has_cta"] = str(brief["call_to_action"]).strip()[:60]
    keep = [str(x) for x in brief.get("must_keep") or [] if str(x).strip()]
    if keep:
        out["has_must_keep"] = f"{len(keep)} line(s)"
    return out


def _faces_width(faces: dict) -> float | None:
    widths = [f["w"] for src in faces.values() if isinstance(src, dict)
              for s in src.get("samples") or [] for f in s.get("faces") or [] if "w" in f]
    if not widths:
        return None
    widths.sort()
    return widths[len(widths) // 2]


CALM_MOTION = 0.018        # mean grey change per frame at 4 fps (0-1): a seated talking head measures ~0.01-0.02
DYNAMIC_MOTION = 0.06      # handheld walks, action and fast camera moves measure well above this


def motion_energy(video: Path, seconds: float = 90.0) -> float | None:
    """How much the picture moves: mean absolute grey change between frames 0.25 s apart (0-1)."""
    import subprocess

    import numpy as np

    from reels.ff import tool

    w, h = 54, 96
    out = subprocess.run([tool("ffmpeg"), "-v", "error", "-t", f"{seconds:.0f}", "-i", str(video),
                          "-vf", f"fps=4,scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True)
    n = len(out.stdout) // (w * h)
    if out.returncode or n < 3:
        return None
    f = np.frombuffer(out.stdout[: n * w * h], np.uint8).reshape(n, h, w).astype(np.float32) / 255
    return round(float(np.abs(f[1:] - f[:-1]).mean()), 4)


def direction(signals: dict) -> dict:
    """The video's target character for the compatibility engine: energy 1-3 and the registers it speaks in.
    Measured signals, nudged one step by the brief's tone; a technique far from this is filtered or ranked down."""
    energy = 2
    if "fast_speech" in signals or "dynamic_footage" in signals or "jump_cuts" in signals:
        energy = 3
    if "calm_speech" in signals or "calm_footage" in signals or "visual_led" in signals:
        energy = 1 if "fast_speech" not in signals and "dynamic_footage" not in signals else 2
    if "energetic_voice" in signals:               # delivery energy: how it is SAID, not only how fast
        energy = min(3, energy + 1)
    elif "flat_voice" in signals and "fast_speech" not in signals:
        energy = max(1, energy - 1)
    # The brief's tone nudges by one step, never past what the footage measured by more than that: an "energetic" brief
    # on a slow, calm take gets a livelier edit, not a hype edit the voice cannot carry.
    if "tone_energetic" in signals and "tone_calm" not in signals:
        energy = min(3, energy + 1)
    elif ("tone_calm" in signals or "tone_premium" in signals) and "tone_energetic" not in signals:
        energy = max(1, energy - 1)
    registers = []
    if "tone_premium" in signals:
        registers.append("cinematic")
    if signals.keys() & {"list_content", "tutorial_steps", "spoken_levels"}:
        registers.append("informational")
    if signals.keys() & {"visual_led", "no_face"} and "cinematic" not in registers:   # calm footage alone is still a talking head
        registers.append("cinematic")
    if "story" in signals or "secret_or_reveal" in signals or not registers:
        registers.append("editorial")
    if signals.keys() & {"spoken_actions", "brand_names", "tone_playful"} or ("goal_views" in signals and energy == 3):
        registers.append("playful")
    return {"energy": energy, "registers": registers}


EDITED_EVERY_S = 12.0     # a source that cuts at least this often is already edited
MIN_SOURCE_CUTS = 3
MIN_TURNS = 4             # line changes on a shot cut: a conversation, not one speaker


def shot_signals(project, words: list) -> dict[str, str]:
    """`edited_source` and `dialogue` from the cuts already in the footage (analysis/shots.json) and the transcript.
    Measured over the whole recording, not only the kept words: the footage's nature does not change with the cut."""
    from reels.ingest import shots as shots_mod

    shots = shots_mod.load(project)
    probe_p = project.analysis / "probe.json"
    if not shots or not probe_p.exists():
        return {}
    probes = project.read_json(probe_p)
    dur = sum(float((probes.get(n) or {}).get("duration") or 0) for n in shots) or 1.0
    n_cuts = sum(len(c) for c in shots.values())
    out: dict[str, str] = {}
    if n_cuts >= MIN_SOURCE_CUTS and dur / (n_cuts + 1) <= EDITED_EVERY_S:
        out["edited_source"] = f"{n_cuts} cuts in {dur:.0f} s of footage (a shot every {dur / (n_cuts + 1):.1f} s)"
    turns = 0
    for a, b in zip(words, words[1:]):
        cuts = shots_mod.cuts_for(shots, a.source)
        if cuts and a.source == b.source and a.segment != b.segment and \
                shots_mod.shot_index(cuts, a.end - 0.05) != shots_mod.shot_index(cuts, b.start + 0.05):
            turns += 1
    if turns >= MIN_TURNS:
        out["dialogue"] = f"{turns} line changes on a cut to a new shot"
    return out


def compute(project) -> dict:
    """Signals for one project, with the measurement behind each (for the reasons shown to the user)."""
    from reels.plan.devices import suggest as suggest_devices
    from reels.plan.load import load_and_validate, load_words
    from reels.plan.moments import suggest as suggest_moments
    from reels.plan.schema import overrides_map
    from reels.render.run import _glossary, _noisy_room

    _, result, _, _ = load_and_validate(project)
    plan = json.loads(project.plan_path.read_text(encoding="utf-8"))
    brief = project.brief()
    words = load_words(project)
    overrides, glossary = overrides_map(plan), _glossary(project)
    segments = result.segments
    total = sum(s.duration for s in segments)
    kept = [wid for s in segments for wid in s.word_ids]
    sig: dict[str, str] = {}

    def on(name: str, why: str) -> None:
        assert name in SIGNALS, name
        sig[name] = why

    # content
    devices = suggest_devices(words, segments, None, overrides, glossary, brief, plan)
    names = {}
    for d in devices:
        if d.get("from_word"):
            names[d["device"]] = names.get(d["device"], 0) + 1
    if names.get("chapter_card", 0) >= 2:
        on("list_content", f"{names['chapter_card']} numbered items")
    if names.get("title_header"):
        on("number_in_hook", next(d["note"].split(".")[0] for d in devices if d["device"] == "title_header"))
    if names.get("ui_demo"):
        on("tutorial_steps", f"{names['ui_demo']} step sequences")
    if names.get("meter_volume") or names.get("meter_battery") or names.get("toggles"):
        on("spoken_levels", ", ".join(k for k in ("meter_volume", "meter_battery", "toggles") if names.get(k)))
    if names.get("kinetic_number_countup"):
        on("spoken_metric", next(d["cues"][0] for d in devices if d["device"] == "kinetic_number_countup"))
    if names.get("tap_actions"):
        on("spoken_actions", f"{names['tap_actions']} asks")
    if names.get("follow_profile") or any(d["device"] == "follow_profile" for d in devices):
        on("follow_ask", "follow cue in the words")
    if names.get("word_swap"):
        on("brand_names", "names close together")
    moments = suggest_moments(words, segments, None, overrides, glossary)
    types = {m["type"] for m in moments}
    by_id = {w.id: w for w in words}
    first_s = 5.0
    t = 0.0
    hook_ids = []
    for s in segments:
        for wid in s.word_ids:
            if t + (by_id[wid].start - s.start) <= first_s:
                hook_ids.append(wid)
        t += s.duration
    if any(m["type"] == "question" and m["from_word"] in hook_ids for m in moments):
        on("question_hook", "a question in the first 5 s")
    if types & {"secret", "reveal"}:
        on("secret_or_reveal", ", ".join(sorted(types & {"secret", "reveal"})))
    if "warning" in types:
        on("warning", "warning cue in the words")
    if not names.get("chapter_card") and not names.get("ui_demo"):
        on("story", "no numbered items or steps")
    # length
    on("short_reel" if total < 30 else "medium_reel" if total <= 60 else "long_reel", f"{total:.1f} s")
    # speech
    speech_s = sum(min(by_id[w].end, s.end) - max(by_id[w].start, s.start) for s in segments for w in s.word_ids)
    wpm = len(kept) / max(speech_s, 1.0) * 60
    if wpm > 170:
        on("fast_speech", f"{wpm:.0f} wpm")
    elif wpm < 120:
        on("calm_speech", f"{wpm:.0f} wpm")
    gaps = 0
    for s in segments:
        ws = [by_id[w] for w in s.word_ids]
        gaps += sum(1 for a, b in zip(ws, ws[1:]) if b.start - a.end > 0.5)
    if gaps / max(total / 10, 1) > 1:
        on("many_pauses", f"{gaps} pauses over 0.5 s")
    from reels.plan.prosody import load as load_prosody

    pros = load_prosody(project)
    if pros and pros.get("words"):
        if pros["dynamics_db"] >= 14:
            on("energetic_voice", f"dynamics {pros['dynamics_db']} dB")
        elif pros["dynamics_db"] < 8:
            on("flat_voice", f"dynamics {pros['dynamics_db']} dB")
    from reels.plan.story import load as load_story

    sj = load_story(project)
    if sj and sj.get("nodes"):
        roles = [n.get("role") for n in sj["nodes"]]
        if "turn" in roles:
            on("story_contrast", f"{roles.count('turn')} turning idea(s)")
        if roles.count("step") >= 3:
            on("story_steps", f"{roles.count('step')} step ideas")
        if "proof" in roles:
            on("story_proof", f"{roles.count('proof')} proof idea(s)")
        if any(n.get("payoff_id") for n in sj["nodes"]):
            on("story_payoff", "an open loop is paid off")
    if speech_s / max(total, 1.0) < 0.4:
        on("visual_led", f"speech {speech_s / max(total, 1.0):.0%} of the time")
    diag_p = project.analysis / "diagnostics.json"
    diag = project.read_json(diag_p) if diag_p.exists() else {}
    if any(s.get("music_bed") for s in (diag.get("sources") or {}).values()):
        on("music_bed", "music measured under the voice")
    if _noisy_room(project):
        on("noisy_room", "noise floor above -45 dB")
    # footage
    faces_p = project.analysis / "faces.json"
    width = _faces_width(project.read_json(faces_p)) if faces_p.exists() else None
    if faces_p.exists():
        fj = project.read_json(faces_p)
        samples = [s for src in fj.values() if isinstance(src, dict) for s in src.get("samples") or []]
        if samples and sum(1 for s in samples if s.get("faces")) / len(samples) < 0.2:
            on("no_face", f"faces in {sum(1 for s in samples if s.get('faces'))} of {len(samples)} samples")
    energies = [e for e in (motion_energy(project.raw / src) for src in sorted({s.source for s in segments}))
                if e is not None]
    if energies:
        e = sum(energies) / len(energies)
        if e < CALM_MOTION:
            on("calm_footage", f"picture change {e:.3f}")
        elif e > DYNAMIC_MOTION:
            on("dynamic_footage", f"picture change {e:.3f}")
    if width is not None:
        if width > 0.28:
            on("close_up", f"face {width:.0%} of the frame width")
        elif width < 0.15:
            on("wide_shot", f"face {width:.0%} of the frame width")
    from reels.look import load as load_look

    look = load_look(project.root)
    if look:
        if (look.get("edge_ratio") or 0) >= 0.8:
            on("flat_light", f"edges {look['edge_ratio']:.0%} as bright as the centre")
        if (look.get("luma") or 1) < 0.36:
            on("dark_footage", f"brightness {look['luma']}")
        backdrop = look.get("backdrop")
        if backdrop:
            r, b = int(backdrop[1:3], 16), int(backdrop[5:7], 16)
            on("warm_backdrop" if r - b > 8 else "cool_backdrop", f"wall {backdrop}")
    for name, why in shot_signals(project, words).items():
        on(name, why)
    # Finished footage (a film or TV scene, someone's edited clip): already cut between shots, or a soundtrack under a
    # voice in a square or landscape picture (a phone recording is portrait and has no score). Its light and camera
    # are authored: the enhancement stage leaves them alone (enhance/config.AUTHORED).
    probe_p = project.analysis / "probe.json"
    pr = project.read_json(probe_p) if probe_p.exists() else {}
    wide = [n for n, v in pr.items() if isinstance(v, dict) and v.get("width") and
            float(v.get("height") or 0) / float(v["width"]) < 1.2]
    if "edited_source" in sig:
        on("finished_footage", "the source already cuts between shots")
    elif "music_bed" in sig and wide:
        n = wide[0]
        on("finished_footage", f"a soundtrack under the voice in a {pr[n]['width']}x{pr[n]['height']} picture")
    sources = {s.source for s in segments}
    jumps = sum(1 for a, b in zip(segments, segments[1:]) if a.source != b.source or abs(b.start - a.end) > 0.002)
    if len(sources) == 1 and jumps <= 2:
        on("single_take", f"{len(segments)} segments, {jumps} jumps")
    elif jumps >= max(4, total / 10):
        on("jump_cuts", f"{jumps} jumps")
    probe_p = project.analysis / "probe.json"
    if probe_p.exists():
        probe = project.read_json(probe_p)
        widths = [v.get("width") for v in (probe.values() if isinstance(probe, dict) else [])
                  if isinstance(v, dict) and v.get("width")]
        if widths and min(widths) < 1080:
            on("low_resolution", f"{min(widths)} px wide")
    # language and intent
    from reels.languages import canonical_language
    from reels.plan.schema import caption_mode

    lang = canonical_language(brief.get("speech_language"))
    if lang.startswith("te"):
        on("lang_telugu", lang)
    if lang in ("en",) or lang.endswith("en"):
        on("lang_english" if lang == "en" else "mixed_language", lang)
    if lang == "tenglish":
        on("mixed_language", lang)
    mode = caption_mode(plan, lang, brief.get("caption_mode"))
    if mode in ("english", "tenglish"):
        on("latin_only", f"caption mode {mode}")
    goal = str(brief.get("goal") or "")
    if goal in ("followers", "views", "sales"):
        on(f"goal_{goal}", goal)
    if brief.get("handle"):
        on("has_handle", str(brief["handle"]))
    for name, why in brief_signals(brief).items():
        on(name, why)
    return {"slug": project.slug, "duration_s": round(total, 1), "signals": sig, "direction": direction(sig)}


def write(project) -> Path:
    prof = compute(project)
    out = project.analysis / "profile.json"
    out.write_text(json.dumps(prof, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


def load(project) -> dict | None:
    p = project.analysis / "profile.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
