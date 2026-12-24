"""A reel's type system: which face each kind of caption word takes (fonts/catalog.yaml).

One face for every caption reads flat ("the same font throughout", creator 2026-12-20). An editor sets running words
in a quiet face and lets the words that matter change voice. Roles:

    body    running captions                       quiet, readable, the reel's base voice
    key     the picked word inside a card          contrasts with body (an italic serif, a display Telugu face)
    punch   a payoff or a stacked key word         the loudest face the mood allows
    hook    the opening card                       sets the reel's character in the first second
    note    an aside, a whisper                    lighter or handmade

Each role is picked per script (Latin, Telugu) from the faces present, by how well a face's `mood` matches this reel's
voice (tone, pacing, format), and so that `key`, `punch` and `hook` differ from `body` whenever another face exists.
Same inputs, same faces: nothing is random, so a re-render looks the same.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from reels.paths import find_repo_root

ROLES = ("body", "key", "punch", "hook", "note")
SCRIPTS = ("latin", "telugu")
# The moods a voice asks for, strongest first. Voices come from reels style (tone and pacing).
VOICE_MOODS = {
    "display": ["energetic", "bold", "playful"],
    "editorial": ["editorial", "clean", "calm", "informational"],
    "premium": ["premium", "cinematic", "editorial", "story"],
    "story": ["story", "cinematic", "calm", "premium"],
    "playful": ["playful", "handmade", "energetic"],
}
# The extra character the loud roles reach for, whatever the voice.
ROLE_MOODS = {"punch": ["bold", "energetic", "cinematic"], "hook": ["cinematic", "bold"], "key": [], "note": ["handmade", "calm"],
              "body": ["clean"]}


def _family_from_file(path: Path) -> str | None:
    try:
        from fontTools.ttLib import TTFont

        with TTFont(str(path), lazy=True) as font:
            names = font["name"]
            for nid in (1, 16):    # libass matches the family (id 1); typographic family (16) as a fallback
                rec = names.getName(nid, 3, 1) or names.getName(nid, 1, 0)
                if rec:
                    return str(rec.toUnicode()).strip()
    except Exception:
        return None
    return None


# libass sizes a face by its whole line span (OS/2 winAscent + winDescent), not by its letters. Telugu display faces
# carry very tall spans, so at one \\fs their letters draw 25-45% shorter than Noto Sans Telugu's and a "bigger" punch
# word came out smaller (specimen check, 2026-12-20). Each Telugu face is scaled so its consonants stand as tall as
# Noto's: TELUGU_REF is Noto Sans Telugu's mean consonant height over its line span.
TELUGU_REF = 0.48
HOOK_REACH = 0.12            # how far down the mood's list the hook may reach to differ from the punch
TELUGU_PROBE = "కమనరలదపవ"
SCALE_RANGE = (0.8, 1.8)


def _optical(path: Path) -> float | None:
    """Mean height of common Telugu consonants over the face's line span; None when it cannot be measured."""
    try:
        from fontTools.pens.boundsPen import BoundsPen
        from fontTools.ttLib import TTFont

        heights = []
        with TTFont(str(path), lazy=True) as font:
            cmap, glyphs, os2 = font.getBestCmap(), font.getGlyphSet(), font["OS/2"]
            span = os2.usWinAscent + os2.usWinDescent
            for ch in TELUGU_PROBE:
                name = cmap.get(ord(ch))
                if not name:
                    continue
                pen = BoundsPen(glyphs)
                glyphs[name].draw(pen)
                if pen.bounds:
                    heights.append(pen.bounds[3] - pen.bounds[1])
        return sum(heights) / len(heights) / span if heights and span else None
    except Exception:
        return None


def optical_scale(path: Path) -> float | None:
    """How much a Telugu face must grow (or shrink) to sit level with Noto Sans Telugu; None = level already."""
    ratio = _optical(path)
    if not ratio:
        return None
    s = round(min(max(TELUGU_REF / ratio, SCALE_RANGE[0]), SCALE_RANGE[1]), 2)
    return s if abs(s - 1) > 0.05 else None


@lru_cache(maxsize=4)
def _catalog(fonts_dir: str) -> tuple[dict, ...]:
    from reels.project import load_yaml

    d = Path(fonts_dir)
    p = d / "catalog.yaml"
    items = (load_yaml(p) or {}).get("fonts") or [] if p.exists() else []
    out = []
    for f in items:
        path = d / str(f.get("file", ""))
        if not path.is_file():
            continue
        fam = _family_from_file(path) or f.get("family")
        entry = {**f, "family": fam}
        if f.get("script") == "telugu" and "scale" not in f:
            sc = optical_scale(path)
            if sc:
                entry["scale"] = sc
        out.append(entry)
    return tuple(out)


def available(repo: Path | None = None) -> list[dict]:
    """The catalogue's faces whose file is in fonts/."""
    return list(_catalog(str((repo or find_repo_root()) / "fonts")))


def _score(face: dict, moods: list[str], role: str) -> float:
    have = set(face.get("mood") or [])
    s = sum((len(moods) - i) * 2 for i, m in enumerate(moods) if m in have)
    s += sum(1 for m in ROLE_MOODS.get(role, []) if m in have)
    s += 3 if role in (face.get("roles") or []) else -100
    return s


def spec(face: dict) -> dict:
    out = {"file": face["file"], "family": face["family"]}
    for k in ("bold", "italic", "case", "scale"):
        if k in face:
            out[k] = face[k]
    return out


def _suits(face: dict, mood: dict, role: str) -> float:
    """How near a face sits to the video's mood, leaned the way its role leans (library/creative/art_direction.yaml)."""
    from reels.plan import art_direction as art

    return art.near(art.lean(mood, (art.library().get("roles") or {}).get(role)), face.get("feel"))


def type_system(voice: str, faces: list[dict] | None = None, body: dict | None = None, mood: dict | None = None) -> dict:
    """{script: {role: {file, family, bold?, italic?}}} for one reel. `body` pins the running-caption faces already
    chosen (style's font_latin / font_telugu) so the other roles contrast with them. With `mood` (plan/art_direction.mood)
    each role takes the face nearest to THIS video; `voice` only breaks near ties. `hook` then differs from `punch`
    whenever a face is left for it, so the opener and the payoff do not wear the same clothes."""
    faces = faces if faces is not None else available()
    moods = VOICE_MOODS.get(voice, VOICE_MOODS["editorial"])
    out: dict = {}
    for script in SCRIPTS:
        mine = [f for f in faces if f.get("script") == script]
        if not mine:
            continue
        roles: dict = {}
        pinned = (body or {}).get(script)
        base = next((f for f in mine if f["file"] == (pinned or {}).get("file")), None) if pinned else None
        if base is None:
            base = max(mine, key=lambda f: (_score(f, moods, "body"), f["file"]))
        roles["body"] = spec(base)
        for role in ROLES[1:]:
            if mood:
                able = [f for f in mine if role in (f.get("roles") or [])]
                ranked = sorted(able, key=lambda f: (-(_suits(f, mood, role) + 0.004 * _score(f, moods, role)), f["file"]))
                if (role == "hook" and len(ranked) > 1 and ranked[0]["file"] == roles.get("punch", {}).get("file")
                        and _suits(ranked[0], mood, role) - _suits(ranked[1], mood, role) < HOOK_REACH):
                    ranked = ranked[1:] + ranked[:1]
            else:
                ranked = sorted(mine, key=lambda f: (-_score(f, moods, role), f["file"]))
            # A role that only repeats the body face says nothing: take the best different face when one fits.
            pick = next((f for f in ranked if f["file"] != base["file"] and role in (f.get("roles") or [])), None)
            pick = pick or next((f for f in ranked if role in (f.get("roles") or [])), base)
            roles[role] = spec(pick)
        out[script] = roles
    return out


def role_font(cap: dict, role: str, script: str) -> dict | None:
    """The face a caption role uses, from the style's `fonts` block; None = the body face."""
    fonts = cap.get("fonts") if isinstance(cap.get("fonts"), dict) else None
    face = ((fonts or {}).get(script) or {}).get(role)
    return face if isinstance(face, dict) and face.get("family") else None


def describe(system: dict) -> str:
    parts = []
    for script, roles in system.items():
        parts.append(f"{script}: " + ", ".join(f"{r} {roles[r]['family']}" for r in ROLES if r in roles))
    return "; ".join(parts)
