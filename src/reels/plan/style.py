"""`reels style <slug> [--apply]`: the look of THIS reel, decided from its content (analysis/style.md, plan `style`).

Architecture review 2026-12-13: "one preset carries the house style, and every brief defaults to it". Colour and
placement were measured per video; caption type, caption motion, words per card, cut rhythm, zoom strength and sound
level came from one file whatever the video was. Here they are decided per video, each with its reason:

  1. format and pacing mode   from the profile signals, the brief's tone and audience (refs/playbook.py)
  2. base preset              the pacing mode's preset (the format's when the mode has little evidence)
  3. starting style           the mode's `style` block in library/playbook/pacing.yaml (data, not code)
  4. measured adjustments     the speaker's pace (words per card), the caption script (card length, emphasis), the
                              source resolution (how far a punch-in may zoom before it goes soft), the face size
                              (caption size), a music bed (sound level), the format's avoid list (caption motion)
  5. the brief                tone (type voice), audience (captions on every word for beginners)

The result is a `style` block in edit_plan.json, deep-merged over the preset by everything that reads one
(`effective()`), so the approval hash covers it and the render needs no extra file.

Two kinds of decision. TASTE (preset, type voice, caption motion, rhythm) is skipped when the creator chose: a
`preset` in brief.yaml other than `auto`, or `"style_source": "manual"` in the plan. FIT (zoom cap from resolution,
sound under a music bed) always applies, because it protects the picture and the voice whatever the taste.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from reels.paths import find_repo_root

CARD_ANIMATIONS = ("pop", "punch", "fade", "focus", "none")
def motions() -> tuple[str, ...]:
    """Every caption motion the library declares (library/creative/caption_motions.yaml)."""
    from reels.render.captions_ass import caption_motions

    return caption_motions()


def choose_motion(story: bool, pacing: str | None, signals, mood: dict | None = None) -> tuple[str, str]:
    """(motion, why): the first `choose` rule in library/creative/caption_motions.yaml whose `when` holds. A rule may
    name siblings (`or`): motions that say the same thing in another temper; the video's mood picks among them."""
    from reels.render.captions_ass import motion_library

    lib = motion_library()
    for rule in lib.get(None) or []:
        when = rule.get("when") or {}
        if "story" in when and bool(when["story"]) != bool(story):
            continue
        if "pacing" in when and pacing not in (when.get("pacing") or []):
            continue
        if "signals" in when and not set(signals or ()) & set(when.get("signals") or []):
            continue
        kin = [m for m in [rule.get("motion"), *(rule.get("or") or [])] if m in lib]
        if mood and len(kin) > 1:
            from reels.plan import art_direction as art

            best = art.rank(mood, [{"id": m, "feel": (lib[m] or {}).get("feel")} for m in kin])[0][1]["id"]
            return str(best), str(rule.get("why", "")) + ("" if best == kin[0] else f"; {best} suits this video's mood")
        if rule.get("motion") in lib:
            return str(rule["motion"]), str(rule.get("why", ""))
    return "dynamic", "no library rule matched: the content decides per card"
def choose_treatment(fmt: str | None, pacing: str | None, signals, voice: str) -> tuple[str | None, str]:
    """(treatment, why): the first `choose` rule in library/creative/text_treatments.yaml whose `when` holds; (None, ..)
    keeps the preset's treatment. `when.also` must hold as well as `signals` (both lists: any one of each)."""
    from reels.project import load_yaml

    doc = load_yaml(find_repo_root() / "library" / "creative" / "text_treatments.yaml") or {}
    known = {t.get("id") for t in doc.get("treatments") or []}
    sig = set(signals or ())
    for rule in doc.get("choose") or []:
        when = rule.get("when") or {}
        if "formats" in when and fmt not in (when.get("formats") or []):
            continue
        if "pacing" in when and pacing not in (when.get("pacing") or []):
            continue
        if "voice" in when and voice not in (when.get("voice") or []):
            continue
        if "signals" in when and not sig & set(when.get("signals") or []):
            continue
        if "also" in when and not sig & set(when.get("also") or []):
            continue
        if rule.get("treatment") in known:
            return str(rule["treatment"]), str(rule.get("why", ""))
    return None, "no library rule matched: the preset's treatment stays"


STORY_FORMATS = ("personal-story", "kinetic-quote", "podcast-interview-clip", "photo-led-story", "premium-editorial")
EMPHASIS = ("auto", "colour", "serif")
HIGHLIGHTS = ("keywords", "active")
DISPLAYS = ("full", "hybrid", "key_phrases")
CASES = ("as-spoken", "upper", "lower")
# The keys a style block may set: everything else stays the preset's. Validation rejects any other key.
ALLOWED = {
    "captions": {"words_per_card", "animation", "emphasis_style", "highlight", "display", "case", "size_scale",
                 "font_latin", "font_telugu", "bold", "accent", "halo", "fonts", "motion", "exit",
                 "style", "tracking_px"},
    "art": {"mood", "palette", "word_enter", "hero_enters", "exit", "ink", "light_wall"},
    "pacing": {"cut_pauses_longer_than_ms", "visual_change_every_s", "allow_hold_up_to_s"},
    "punch_in": {"zoom", "push_in"},
    "sfx": {"kit", "level_db", "auto"},
    "grade": None,
    "ending": None,
}
# Type voices from the bundled fonts (fonts/README.md). More need an OFL download (HANDOFF §7: ask first).
VOICES = {
    "editorial": {"font_latin": {"file": "Inter-SemiBold.ttf", "family": "Inter SemiBold"},
                  "font_telugu": {"file": "NotoSansTelugu-SemiBold.ttf", "family": "Noto Sans Telugu SemiBold"},
                  "bold": False},
    "display": {"font_latin": {"file": "Montserrat-ExtraBold.ttf", "family": "Montserrat Thin ExtraBold"},
                "font_telugu": {"file": "NotoSansTelugu-Bold.ttf", "family": "Noto Sans Telugu"},
                "bold": True},
}
FAST_WPS = 3.3              # ~200 words a minute: a third word on the card would be gone before it is read
SLOW_WPS = 2.0              # ~120 words a minute: phrases read as phrases
SIZE_BY_WORDS = {1: 1.15, 2: 1.15, 3: 1.0, 4: 0.92}
MUSIC_BED_SFX_DB = -6       # sounds on top of a music bed and a voice crowd both: keep them under
# How far a punch-in may zoom before the picture goes soft, by how many source pixels the 9:16 crop has per output
# pixel (1.0 = a 1080x1920 phone clip). Upscaling past ~10% on a 1:1 source is visible on a phone.
ZOOM_CAP = ((0.95, 1.10), (1.4, 1.18), (99.0, 1.30))


def effective(preset: dict, plan: dict | None) -> dict:
    """The preset with the plan's `style` block deep-merged over it: what every stage should read."""
    style = (plan or {}).get("style") or {}
    if not style:
        return preset
    out = copy.deepcopy(preset)

    def merge(dst: dict, src: dict) -> None:
        for k, v in src.items():
            if isinstance(v, dict) and isinstance(dst.get(k), dict):
                merge(dst[k], v)
            else:
                dst[k] = copy.deepcopy(v)
    merge(out, style)
    return out


def load_effective(plan: dict, repo: Path | None = None, default: str = "editorial") -> dict:
    """Read the plan's preset file and apply its style block (one place, so no stage reads the bare preset)."""
    from reels.project import load_yaml

    p = (repo or find_repo_root()) / "presets" / f"{plan.get('preset') or default}.yaml"
    return effective(load_yaml(p) if p.exists() else {}, plan)


def validate(style: dict | None, repo: Path | None = None) -> list[str]:
    errors: list[str] = []
    if not style:
        return errors
    if not isinstance(style, dict):
        return ["style: must be an object"]
    repo = repo or find_repo_root()
    for k, v in style.items():
        if k not in ALLOWED:
            errors.append(f"style.{k}: not a style key (allowed: {', '.join(sorted(ALLOWED))})")
            continue
        sub = ALLOWED[k]
        if sub is not None:
            if not isinstance(v, dict):
                errors.append(f"style.{k}: must be an object")
                continue
            errors += [f"style.{k}.{x}: not a style key (allowed: {', '.join(sorted(sub))})" for x in v if x not in sub]
    cap = style.get("captions") or {}
    wpc = cap.get("words_per_card")
    if wpc is not None:
        vals = wpc if isinstance(wpc, list) else [wpc]
        if not all(isinstance(x, int) and 1 <= x <= 4 for x in vals):
            errors.append("style.captions.words_per_card: 1-4 words")
    fonts = cap.get("fonts")
    if fonts is not None:
        if not isinstance(fonts, dict):
            errors.append("style.captions.fonts: {script: {role: {file, family}}}")
        else:
            for script, roles in fonts.items():
                for role, spec in (roles or {}).items() if isinstance(roles, dict) else []:
                    if isinstance(spec, dict) and not (repo / "fonts" / str(spec.get("file", ""))).is_file():
                        errors.append(f"style.captions.fonts.{script}.{role}: fonts/{spec.get('file')} is missing")
    for key, allowed in (("animation", CARD_ANIMATIONS), ("emphasis_style", EMPHASIS), ("highlight", HIGHLIGHTS),
                         ("display", DISPLAYS), ("case", CASES), ("motion", motions())):
        if key in cap and cap[key] not in allowed:
            errors.append(f"style.captions.{key}: {cap[key]!r} is not one of {', '.join(allowed)}")
    for key in ("font_latin", "font_telugu"):
        spec = cap.get(key)
        if isinstance(spec, dict) and not (repo / "fonts" / str(spec.get("file", ""))).is_file():
            errors.append(f"style.captions.{key}: fonts/{spec.get('file')} is missing")
    zoom = (style.get("punch_in") or {}).get("zoom")
    if zoom is not None and not (isinstance(zoom, list) and len(zoom) == 2 and 1.0 <= zoom[0] <= zoom[1] <= 2.0):
        errors.append("style.punch_in.zoom: [baseline, punch] with 1.0 <= baseline <= punch <= 2.0")
    return errors


# --- the decision ---------------------------------------------------------------------------------------------------

def _source_scale(probe: dict, out_w: int, out_h: int) -> float | None:
    """Source pixels per output pixel inside the 9:16 crop (the smallest across takes)."""
    scales = []
    for p in (probe or {}).values():
        if not isinstance(p, dict) or not p.get("width") or not p.get("height"):
            continue
        w, h = int(p["width"]), int(p["height"])
        if int(p.get("rotation") or 0) % 180:
            w, h = h, w
        crop_h = min(h, w * out_h / out_w)
        scales.append(crop_h / out_h)
    return round(min(scales), 3) if scales else None


def _brief_preset(brief: dict) -> str | None:
    p = str(brief.get("preset") or "").strip()
    return None if p in ("", "auto") else p


def decide(signals: dict, pb: dict, presets: set[str], *, fmt: dict | None = None, brief: dict | None = None,
           prosody: dict | None = None, probe: dict | None = None, caption_mode: str = "english",
           output: tuple[int, int] = (1080, 1920), base: dict | None = None,
           preset_docs: dict[str, dict] | None = None, look: dict | None = None, phrases: list[dict] | None = None,
           energy: str | None = None, brand: tuple[str, ...] = ()) -> dict:
    """{"preset", "mode", "format", "taste", "style", "reasons": [{"key", "value", "why"}]}. Pure: no files."""
    from reels.refs import playbook as pbk

    brief = brief or {}
    reasons: list[dict] = []

    def why(key: str, value, because: str) -> None:
        reasons.append({"key": key, "value": value, "why": because})

    formats = [{"format": fmt, "id": fmt["id"]}] if fmt else pbk.rank_formats(pb, signals)
    lead = formats[0]["format"] if formats else {}
    mode = pbk.rank_mode(pb, signals, formats) or {}
    mode_full = next((m for m in pb.get("modes") or [] if m.get("id") == mode.get("id")), {})
    start = copy.deepcopy(mode_full.get("style") or {})
    chosen = _brief_preset(brief)
    taste = chosen is None
    style: dict = {}

    # 1-2. The base preset.
    if chosen:
        preset = chosen if chosen in presets else "editorial"
        why("preset", preset, "the brief names it (taste decisions are left to it; only fit adjustments apply)")
    else:
        mp, fp = mode.get("preset"), lead.get("preset")
        if mp and mp == fp:
            preset, because = mp, f"format {lead.get('id')} and pacing {mode.get('id')} agree"
        elif mp and (mode.get("score") or 0) >= 2:
            preset, because = mp, f"pacing {mode.get('id')} ({', '.join(mode.get('because') or [])})"
        else:
            preset, because = fp or mp or "editorial", f"format {lead.get('id')} (pacing evidence is thin)"
        if preset not in presets:
            preset, because = "editorial", f"{preset} is not in presets/"
        why("preset", preset, because)
    if preset_docs and preset in preset_docs:
        base = preset_docs[preset]                       # the chosen preset is what the style block sits on

    avoid = set(lead.get("avoid_techniques") or [])
    prefer = set(lead.get("prefer") or [])
    telugu_script = caption_mode in ("te-mixed", "te-script")
    latin = "latin_only" in signals or caption_mode in ("english", "tenglish")
    sc = start.get("captions") or {}
    cap: dict = {}

    art: dict | None = None
    if taste and look:
        # The video's own mood decides everything visible below: faces, colour, text motion (plan/art_direction.py)
        from reels.plan import art_direction as ad

        level = {"calm-story": "low", "high-energy": "high"}.get(preset, energy or "mid")
        feeling, moved = ad.mood(signals, level, phrases, lead.get("id"))
        art = ad.direct(feeling, look, signals=signals, brand=brand)
        style["art"] = art
        why("art.mood", feeling, f"{ad.describe(art)}: from {', '.join(moved[:5]) or 'no strong evidence'}")

    if taste:
        # 3-4. Captions: how many words, how they arrive, how the key word stands out, in what voice.
        wpc = list(sc.get("words_per_card") or [1, 2])
        lo, hi = int(wpc[0]), int(wpc[-1])
        wps = float((prosody or {}).get("median_wps") or 0)
        note = f"pacing {mode.get('id')}"
        if wps >= FAST_WPS and hi > 2:
            hi, note = 2, f"{wps:g} words/s: a third word would be gone before it is read"
        elif wps and wps <= SLOW_WPS and hi < 4:
            hi, note = hi + 1, f"{wps:g} words/s: room to read a phrase"
        if telugu_script and hi > 3:
            hi, note = 3, "Telugu words are long: four on a card wrap"
        cap["words_per_card"] = [min(lo, hi), hi]
        why("captions.words_per_card", cap["words_per_card"], note)

        anim = sc.get("animation", "pop")
        if anim in ("pop", "punch") and "caption-pop-in" in avoid:
            anim, because = "fade", f"format {lead.get('id')} avoids pop-in captions"
        else:
            because = f"pacing {mode.get('id')}"
        cap["animation"] = anim
        why("captions.animation", anim, because)

        voice = "display" if (mode.get("id") in ("fast-punchy", "beat-montage") or
                              signals.keys() & {"tone_energetic", "tone_playful"}) and "tone_premium" not in signals \
            else "editorial"
        cap.update(VOICES[voice])
        why("captions.font_latin", VOICES[voice]["font_latin"]["family"],
            "heavy display type for a fast, punchy delivery" if voice == "display"
            else "a clean sans that sits on the picture for a measured delivery")

        # The type system: running words in the voice's face, the words that matter in contrasting faces.
        from reels.render.fonts import describe, type_system

        story = lead.get("id") in STORY_FORMATS or "story" in signals
        type_voice = ("display" if voice == "display" else "premium" if "tone_premium" in signals
                      else "playful" if "tone_playful" in signals else "story" if story else "editorial")
        pinned = {"latin": VOICES[voice]["font_latin"], "telugu": VOICES[voice]["font_telugu"]}
        system = type_system(type_voice, body=pinned, mood=(art or {}).get("mood"))
        if system:
            cap["fonts"] = system
            why("captions.fonts", describe(system), ("the faces nearest to this video's mood: one" if art else f"{type_voice} voice: one") + " quiet face for running words, a "
                "contrasting face for key words, punches and the hook, so the captions never read as one flat font")

        # How spoken words arrive: built word by word for a story, lit up as spoken for an explanation, and changing
        # with the content (stacked key words, single-word pops) for energetic delivery.
        # The rules live in library/creative/caption_motions.yaml (`choose`), so a new motion is chosen without code.
        mot, m_why = choose_motion(story, mode.get("id"), signals, (art or {}).get("mood"))
        cap["motion"] = mot
        why("captions.motion", mot, m_why)
        from reels.render.captions_ass import motion_library

        ext = str((motion_library().get(mot) or {}).get("exit") or "none")
        cap["exit"] = ext
        why("captions.exit", cap["exit"], "how a card leaves when a pause follows it, matched to how its words arrive "
            "(a card that hands straight to the next one always cuts)")

        # How the type separates from the picture (stroke, shadow, glow, panel): library/creative/text_treatments.yaml
        # `choose`, from the format, the delivery and the footage. QA's low-contrast fix still switches it per card.
        treat, t_why = choose_treatment(lead.get("id"), mode.get("id"), signals, voice)
        if treat:
            cap["style"] = treat
            why("captions.style", treat, t_why)

        emph = sc.get("emphasis_style", "auto")
        if emph == "serif" and not latin:
            emph = "auto"                                  # no italic Telugu face: auto keeps serif for Latin words only
        cap["emphasis_style"] = emph
        why("captions.emphasis_style", emph, f"pacing {mode.get('id')}" + ("; Telugu key words take the colour" if not latin else ""))

        hl = "active" if ("caption-karaoke-pill" in prefer and "caption-karaoke-pill" not in avoid) else sc.get("highlight", "keywords")
        cap["highlight"] = hl
        why("captions.highlight", hl, "the format reaches for word-by-word highlight" if hl == "active"
            else "one key word a card: the viewer reads the point")

        case = "as-spoken"
        if voice == "display" and latin and "caption-caps-chunks" not in avoid and mode.get("id") == "fast-punchy":
            case = "upper"
        cap["case"] = case
        why("captions.case", case, "upper-case chunks suit a fast Latin-script list" if case == "upper"
            else ("Telugu has no case" if not latin else "sentence case reads as speech"))

        display = sc.get("display")
        if lead.get("id") in ("podcast-interview-clip", "personal-story", "kinetic-quote"):
            display, because = "full", f"format {lead.get('id')}: every sentence on screen"
        elif "audience_beginner" in signals:
            display, because = "full", "the brief's audience is new to this: they read along"
        elif display:
            because = f"pacing {mode.get('id')}"
        if display:
            cap["display"] = display
            why("captions.display", display, because)

        size = SIZE_BY_WORDS.get(hi, 1.0) * (0.94 if voice == "display" else 1.0)
        if "close_up" in signals:
            size, s_why = size * 0.95, "a close-up leaves less room under the chin"
        elif "wide_shot" in signals:
            size, s_why = size * 1.05, "a wide shot leaves room and the face is small"
        else:
            s_why = f"{hi} word(s) a card"
        cap["size_scale"] = round(size, 2)
        why("captions.size_scale", cap["size_scale"], s_why)
        cap["accent"], cap["halo"] = "auto", "auto"
        if art:
            import colorsys

            cap["accent"] = art["palette"]["accent"]
            r, g_, b = (int(cap["accent"][i:i + 2], 16) / 255 for i in (1, 3, 5))
            why("captions.accent", cap["accent"], f"{ad.says(colorsys.rgb_to_hsv(r, g_, b)[0] * 360)}; the mood's pull, scored for contrast "
                "and harmony on this footage (reels look)")
            why("art.text", {k: art[k] for k in ("word_enter", "hero_enters", "exit", "ink")},
                "how words arrive and leave and what the accented hero is made of: the options nearest to the mood")
        else:
            why("captions.accent", "auto", "the accent is measured from this footage (reels look), never a preset colour")
        style["grade"] = "auto"
        style["pacing"] = dict(start.get("pacing") or {})
        if style["pacing"]:
            why("pacing", style["pacing"], f"pacing {mode.get('id')}: {mode_full.get('behaviour', '')}")
        if start.get("ending"):
            style["ending"] = start["ending"]
    if cap:
        style["captions"] = cap

    # Fit: zoom strength from how many pixels the source has; the speaker's push only on taste.
    sp = start.get("punch_in") or {}
    zoom_hi = float((sp.get("zoom") or [1.0, 1.2])[-1]) if taste else \
        float(((base or {}).get("punch_in") or {}).get("zoom", [1.0, 1.2])[-1])
    scale = _source_scale(probe or {}, *output)
    punch: dict = {}
    if scale is not None:
        cap_z = next(c for lim, c in ZOOM_CAP if scale < lim)
        if zoom_hi > cap_z:
            zoom_hi, z_why = cap_z, f"source has {scale:g}x the output's pixels: a stronger punch-in goes soft"
        else:
            z_why = f"source has {scale:g}x the output's pixels; " + (f"pacing {mode.get('id')}" if taste else "the preset's punch")
        punch["zoom"] = [1.0, round(zoom_hi, 2)]
        why("punch_in.zoom", punch["zoom"], z_why)
    elif taste and sp.get("zoom"):
        punch["zoom"] = [1.0, round(zoom_hi, 2)]
        why("punch_in.zoom", punch["zoom"], f"pacing {mode.get('id')} (no probe: resolution unknown)")
    if taste and "push_in" in sp:
        punch["push_in"] = sp["push_in"]
    if punch:
        style["punch_in"] = punch

    # Fit + taste: sound.
    ss = start.get("sfx") or {}
    sfx: dict = {}
    if taste and ss:
        sfx["level_db"] = ss.get("level_db", -4)
        beats = bool(ss.get("beats", True)) and "sound-sound-on-every-move" not in avoid
        sfx["auto"] = {"beats": beats} if beats else {"beats": False, "insert_in": "none"}
        if not isinstance((base or {}).get("sfx"), dict):
            sfx["kit"] = "crisp"
            sfx["auto"] = {"insert_in": "pop" if beats else "none", "card_in": "whoosh.short", "punch_in": "none",
                           "beats": beats}
        why("sfx", sfx, f"pacing {mode.get('id')}" + ("" if beats else ": sounds only where a card arrives"))
    if "music_bed" in signals:
        base_sfx = (base or {}).get("sfx") if isinstance((base or {}).get("sfx"), dict) else {}
        level = min(float(sfx.get("level_db", base_sfx.get("level_db", -4))), MUSIC_BED_SFX_DB)
        sfx["level_db"] = level
        why("sfx.level_db", level, "music under the voice: effects sit lower so the voice stays on top")
    if sfx:
        style["sfx"] = sfx

    return {"preset": preset, "mode": mode.get("id"), "format": lead.get("id"), "taste": taste, "style": style,
            "reasons": reasons}


def _energy_level(project) -> str:
    """low, mid or high from the speaker's pace and stress over the kept words; mid when it cannot be measured yet."""
    from reels.plan.load import load_words
    from reels.plan.prosody import load as load_prosody
    from reels.plan.speech_design import reel_energy

    try:
        return reel_energy({}, load_words(project), load_prosody(project))
    except Exception:                       # no transcript yet: the style is decided without it
        return "mid"


def for_project(project, repo: Path | None = None) -> dict:
    """decide() with everything read from the project's analysis, the brief, the playbook and the platform."""
    from reels import look as look_mod
    from reels.plan import phrases as PH
    from reels.plan.prosody import load as load_prosody
    from reels.plan.schema import caption_mode
    from reels.project import load_yaml
    from reels.refs import playbook as pbk
    from reels.refs.profile import load as load_profile

    repo = repo or find_repo_root()
    plan = json.loads(project.plan_path.read_text(encoding="utf-8")) if project.plan_path.exists() else {}
    brief = project.brief()
    prof = load_profile(project) or {"signals": {}}
    pb = pbk.load(repo)
    steer = pbk.format_for(prof, project, repo)
    fmt = pbk.format_by_id(pb, steer["id"]) if steer else None
    presets = {p.stem for p in (repo / "presets").glob("*.yaml")}
    platform_p = repo / "platforms" / f"{plan.get('platform') or brief.get('platform') or 'reels'}.yaml"
    out = (load_yaml(platform_p) or {}).get("output") or {} if platform_p.exists() else {}
    probe_p = project.analysis / "probe.json"
    docs = {p.stem: (load_yaml(p) or {}) for p in (repo / "presets").glob("*.yaml")}
    return decide(prof.get("signals") or {}, pb, presets, fmt=fmt, brief=brief, prosody=load_prosody(project),
                  probe=project.read_json(probe_p) if probe_p.exists() else {},
                  caption_mode=caption_mode(plan, brief.get("speech_language"), brief.get("caption_mode")),
                  output=(int(out.get("width", 1080)), int(out.get("height", 1920))),
                  base=docs.get(plan.get("preset") or "editorial") or {}, preset_docs=docs, look=look_mod.load(project.root),
                  phrases=(PH.load(project) or {}).get("phrases"), energy=_energy_level(project),
                  brand=look_mod.brand_preference(project))


def apply(plan: dict, decision: dict) -> tuple[dict, list[str]]:
    """Write the decision into a copy of the plan. A plan marked `"style_source": "manual"` is never touched."""
    if plan.get("style_source") == "manual":
        return plan, ["style: the plan's style is marked manual; nothing changed"]
    new = copy.deepcopy(plan)
    notes = []
    if decision["taste"] and new.get("preset") != decision["preset"]:
        notes.append(f"preset {new.get('preset')} -> {decision['preset']}")
        new["preset"] = decision["preset"]
    if (new.get("style") or {}) != decision["style"]:
        notes.append("style block updated")
        new["style"] = decision["style"]
    return new, notes


def markdown(slug: str, d: dict) -> str:
    lines = [f"# Style for {slug}", "",
             "Generated by `reels style`. Each line is a decision this video's content earned; `--apply` writes the "
             "`style` block (and the preset) into edit_plan.json. Mark the plan `\"style_source\": \"manual\"` to keep "
             "a hand-made style, or set `preset` in brief.yaml to keep a preset's taste.", "",
             f"Format **{d.get('format')}**, pacing **{d.get('mode')}**, preset **{d['preset']}** "
             f"({'decided from the content' if d['taste'] else 'chosen in the brief: only fit adjustments'}).", "",
             "| setting | value | why |", "|---|---|---|"]
    for r in d["reasons"]:
        v = r["value"]
        v = json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else str(v)
        lines.append(f"| {r['key']} | `{v}` | {r['why']} |")
    return "\n".join(lines) + "\n"
