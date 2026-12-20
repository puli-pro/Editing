"""The speech lockup: one phrase set as a design, each word arriving on its own onset (builder "speech-lockup").

plan/speech_design.py typesets the phrase with the real fonts and sizes the canvas to it; this writes the page. Every
measure (which face, how big, which line, where each line sits) comes in `data`; this only draws and times it:

  - each word arrives out of a slight blur as it is SAID (its `at` word ID), the hero rising a little further, so the
    viewer reads the phrase at the speaker's pace, never ahead of it
  - grammar words (`whisper`) settle a touch dimmer than the words that carry meaning
  - a payoff hero lands from a little larger (`slam`); a drawn-out hero opens its letter spacing while it is held
    (`spread`)
  - the lockup leaves as one piece, lifting slightly, so the next phrase reads as the next thought

Timings come from library/playbook/speech_grammar.yaml `motion`. Pure CSS animation: renders offline.
"""
from __future__ import annotations

import re
from typing import Any

from reels.render.devices_html import EASE, Resolver, _leave, esc

SAFE_FONT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,80}\.(ttf|otf)")


def _motion() -> dict:
    try:
        from reels.plan.phrases import grammar

        return grammar().get("motion") or {}
    except Exception:          # a bare unit test without the repo: the defaults below
        return {}


def speech_lockup(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    lines = data.get("lines") or []
    size = data.get("size") or []
    if not lines or len(size) != 2:
        raise ValueError("speech-lockup needs data.size [w, h] and data.lines (plan/speech_design.py writes both)")
    m = _motion()
    word_in, hero_in = float(m.get("word_in_s", 0.22)), float(m.get("hero_in_s", 0.32))
    slam_from, out_s = float(m.get("slam_scale", 1.12)), float(m.get("out_s", 0.22))
    accent = theme.get("THEME_ACCENT", "#FFD400") if data.get("accent") else "#FFFFFF"
    faces = {}
    for ln in lines:
        for f in (str(ln.get("file") or ""), str(ln.get("fallback") or ln.get("file") or "")):
            if not SAFE_FONT.fullmatch(f):
                raise ValueError(f"font file {f!r} is not a plain file name in fonts/")
            faces.setdefault(f, f"F{len(faces)}")
    font_css = "".join(f'  @font-face {{ font-family: "{fam}"; src: url("{f}"); }}\n' for f, fam in faces.items())
    body, css = [], []
    k = 0
    for i, ln in enumerate(lines):
        fam = faces[str(ln["file"])]
        fb = faces[str(ln.get("fallback") or ln["file"])]
        hero = bool(ln.get("hero"))
        style = (f'left:{int(ln.get("x", 18))}px;top:{int(ln.get("y", 0))}px;'
                 + (f'width:{int(ln["w"])}px;' if ln.get("w") else "right:18px;")
                 + f"font-family:'{fam}','{fb}','F_te',sans-serif;"
                 + f'font-size:{int(ln["px"])}px;'
                 f'line-height:{float(ln.get("lh", 1.1)):.2f};text-align:{esc(ln.get("align", "center"))};'
                 + ("font-style:italic;" if ln.get("italic") else ""))
        spans = []
        for wd in ln.get("words") or []:
            t = at(wd.get("at"), 0.12 + 0.18 * k)
            cls = "wd" + (" hero" if hero else "") + (" whisper" if wd.get("whisper") else "")
            spans.append(f'<span class="{cls} k{k}">{esc(wd.get("text", ""))}</span>')
            anim = f"{'hero-in' if hero else 'wd-in'} {hero_in if hero else word_in:.2f}s {EASE} {t:.2f}s forwards"
            if hero and data.get("slam"):
                anim = f"slam-in {hero_in:.2f}s {EASE} {t:.2f}s forwards"
            if hero and data.get("spread"):
                anim += f", spread {max(_leave(total) - t - 0.1, 0.4):.2f}s ease-out {t:.2f}s forwards"
            css.append(f"  .k{k} {{ animation: {anim}; }}\n")
            k += 1
        body.append(f'<div class="ln{" hl" if hero else ""}" style="{style}">{" ".join(spans)}</div>')
    css.append(f"  .lockup {{ animation: lockup-out {out_s:.2f}s ease-in {_leave(total):.2f}s forwards; }}\n")
    css.append(f"  .wd.hero {{ color: {accent}; }}\n")
    css.append(f"  @keyframes slam-in {{ from {{ opacity: 0; transform: scale({slam_from:.2f}); filter: blur(10px); }}"
               " to { opacity: 1; transform: none; filter: none; } }\n")
    # @font-face rules may sit anywhere in a stylesheet: the faces travel with the device's own CSS.
    return {"BODY_HTML": f'<div class="lockup">{"".join(body)}</div>', "DEVICE_CSS": font_css + "".join(css)}


def register() -> None:
    from reels.render.devices_html import BUILDERS

    BUILDERS["speech-lockup"] = speech_lockup


register()


def fonts_of(data: Any) -> list[str]:
    """The font files a lockup's page loads (copied next to it before HyperFrames renders)."""
    if not isinstance(data, dict):
        return []
    names = [str(ln.get(k) or "") for ln in data.get("lines") or [] for k in ("file", "fallback")]
    return [f for f in dict.fromkeys(names) if SAFE_FONT.fullmatch(f)]
