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
    "many_pauses": "more than one pause over 0.5 s every 10 s",
    "music_bed": "music under the voice in the source",
    "noisy_room": "noise floor above -45 dB",
    # footage
    "close_up": "the face is wider than 28% of the frame",
    "wide_shot": "the face is narrower than 15% of the frame",
    "flat_light": "frame edges about as bright as the subject",
    "dark_footage": "average brightness under 0.36",
    "cool_backdrop": "a neutral or cool wall behind the speaker",
    "warm_backdrop": "a warm wall or room",
    "single_take": "one continuous take (one source, few jumps)",
    "jump_cuts": "many jumps between takes or trimmed pauses",
    "low_resolution": "source under 1080 px wide or punch-ins upscale it",
    # language and intent
    "lang_telugu": "Telugu speech (captions may use Telugu script)",
    "lang_english": "English speech",
    "mixed_language": "Telugu with English words (Tenglish)",
    "goal_followers": "the brief's goal is followers",
    "goal_views": "the brief's goal is views",
    "goal_sales": "the brief's goal is sales",
    "has_handle": "the brief gives the creator's handle",
}


def _faces_width(faces: dict) -> float | None:
    widths = [f["w"] for src in faces.values() if isinstance(src, dict)
              for s in src.get("samples") or [] for f in s.get("faces") or [] if "w" in f]
    if not widths:
        return None
    widths.sort()
    return widths[len(widths) // 2]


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
    devices = suggest_devices(words, segments, None, overrides, glossary, brief)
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
    diag_p = project.analysis / "diagnostics.json"
    diag = project.read_json(diag_p) if diag_p.exists() else {}
    if any(s.get("music_bed") for s in (diag.get("sources") or {}).values()):
        on("music_bed", "music measured under the voice")
    if _noisy_room(project):
        on("noisy_room", "noise floor above -45 dB")
    # footage
    faces_p = project.analysis / "faces.json"
    width = _faces_width(project.read_json(faces_p)) if faces_p.exists() else None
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
    lang = str(brief.get("speech_language") or "")
    if lang.startswith("te"):
        on("lang_telugu", lang)
    if lang in ("en",) or lang.endswith("en"):
        on("lang_english" if lang == "en" else "mixed_language", lang)
    if lang == "tenglish":
        on("mixed_language", lang)
    goal = str(brief.get("goal") or "")
    if goal in ("followers", "views", "sales"):
        on(f"goal_{goal}", goal)
    if brief.get("handle"):
        on("has_handle", str(brief["handle"]))
    return {"slug": project.slug, "duration_s": round(total, 1), "signals": sig}


def write(project) -> Path:
    prof = compute(project)
    out = project.analysis / "profile.json"
    out.write_text(json.dumps(prof, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


def load(project) -> dict | None:
    p = project.analysis / "profile.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
