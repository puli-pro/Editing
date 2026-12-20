"""The speech lockup: one phrase set as a design, each word arriving on its own onset (builder "speech-lockup").

plan/speech_design.py typesets the phrase with the real fonts and sizes the canvas to it; this writes the page. Every
measure (which face, how big, which line, where each line sits) comes in `data`; this only draws and times it:

  - each word arrives out of a slight blur as it is SAID (its `at` word ID), the hero rising a little further, so the
    viewer reads the phrase at the speaker's pace, never ahead of it
  - grammar words (`whisper`) settle a touch dimmer than the words that carry meaning
  - a payoff hero lands from a little larger (`slam`); a drawn-out hero opens its letter spacing while it is held
    (`spread`); the two halves of a word split around the head part outward from it (`split`)
  - a kinetic form from what the phrase is (`kinetic`, chosen by speech_design from the grammar): a number counts up to
    its value, a list item lands as a tab in the reel's colour, words about writing are written on with an underline,
    a repeated word keeps outlined echoes of itself, a sound word shakes once
  - behind the head (`depth`) the whole lockup grows slowly about its centre, so it reads as a layer of the room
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


COUNTABLE = re.compile(r"^([^0-9]*)([0-9][0-9,]*)([^0-9]*)$")


def _count_parts(text: str) -> tuple[str, int, str] | None:
    """("₹", 4900, "") for "₹4,900": a whole number the hero can count up to; None for anything else (1.5, 24x7)."""
    m = COUNTABLE.match(text.strip())
    if not m or len(m.group(2).replace(",", "")) > 7:
        return None
    return m.group(1), int(m.group(2).replace(",", "")), m.group(3)


def speech_lockup(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    lines = data.get("lines") or []
    size = data.get("size") or []
    if not lines or len(size) != 2:
        raise ValueError("speech-lockup needs data.size [w, h] and data.lines (plan/speech_design.py writes both)")
    m = _motion()
    word_in, hero_in = float(m.get("word_in_s", 0.22)), float(m.get("hero_in_s", 0.32))
    slam_from, out_s = float(m.get("slam_scale", 1.12)), float(m.get("out_s", 0.22))
    accent = theme.get("THEME_ACCENT", "#FFD400")
    hero_ink = accent if data.get("accent") else "#FFFFFF"
    kinetic = str(data.get("kinetic") or "")
    faces = {}
    for ln in lines:
        for f in (str(ln.get("file") or ""), str(ln.get("fallback") or ln.get("file") or "")):
            if not SAFE_FONT.fullmatch(f):
                raise ValueError(f"font file {f!r} is not a plain file name in fonts/")
            faces.setdefault(f, f"F{len(faces)}")
    font_css = "".join(f'  @font-face {{ font-family: "{fam}"; src: url("{f}"); }}\n' for f, fam in faces.items())
    body, css = [], []
    k = 0
    leave = _leave(total)
    for ln in lines:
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
            text = str(wd.get("text", ""))
            cls = "wd" + (" hero" if hero else "") + (" whisper" if wd.get("whisper") else "") + (" quiet" if wd.get("quiet") else "")
            inner, extra = esc(text), ""
            anim = f"{'hero-in' if hero else 'wd-in'} {hero_in if hero else word_in:.2f}s {EASE} {t:.2f}s forwards"
            if hero and data.get("slam"):
                anim = f"slam-in {hero_in:.2f}s {EASE} {t:.2f}s forwards"
            if hero and data.get("split") in ("left", "right"):
                anim = f"split-{data['split'][0]} {hero_in + 0.1:.2f}s {EASE} {t:.2f}s forwards"
            if hero and data.get("spread"):
                anim += f", spread {max(leave - t - 0.1, 0.4):.2f}s ease-out {t:.2f}s forwards"
            quiet = bool(wd.get("quiet"))
            if hero and not quiet and kinetic == "count" and _count_parts(text):
                pre, n, post = _count_parts(text)          # the number climbs to its value as it is said
                cls += " count"
                inner = f'<span class="ghost">{esc(text)}</span>'
                run = min(0.9, max(0.45, leave - t - 0.3))
                extra = (f"  .k{k}::after {{ content: '{esc(pre)}' counter(n{k}) '{esc(post)}'; counter-reset: n{k} var(--n{k}); "
                         f"animation: count{k} {run:.2f}s cubic-bezier(.2,.7,.2,1) {t:.2f}s both; }}\n"
                         f"  @property --n{k} {{ syntax: '<integer>'; inherits: false; initial-value: 0; }}\n"
                         f"  @keyframes count{k} {{ from {{ --n{k}: 0; }} to {{ --n{k}: {n}; }} }}\n"
                         # once it lands, the number as it is written ("₹4,900", grouping and all) takes over
                         f"  .k{k} .ghost {{ animation: settle-in .01s step-end {t + run:.2f}s forwards; }}\n"
                         f"  .k{k}::after {{ opacity: 1; }} .k{k}.count::after {{ animation-name: count{k}, settle-out; "
                         f"animation-duration: {run:.2f}s, .01s; animation-delay: {t:.2f}s, {t + run:.2f}s; "
                         f"animation-fill-mode: both, forwards; animation-timing-function: cubic-bezier(.2,.7,.2,1), step-end; }}\n")
            elif hero and not quiet and kinetic == "chip":
                cls += " chip"                             # a list item lands as a tab in the reel's colour
            elif hero and not quiet and kinetic == "write":
                cls += " write"                            # written on, left to right, at the speaker's pace
                run = min(1.1, max(0.5, 0.11 * len(text)))
                anim = (f"hero-in .01s linear {t:.2f}s forwards, write-on {run:.2f}s cubic-bezier(.45,.05,.35,1) {t:.2f}s both")
                extra = f"  .k{k}::after {{ animation: underline .45s {EASE} {t + run:.2f}s forwards; }}\n"
            elif hero and not quiet and kinetic == "echo":
                cls += " echo"                             # a word said again keeps its earlier copies behind it
                extra = f"  .k{k}::before, .k{k}::after {{ animation: echo .5s {EASE} {t + 0.12:.2f}s forwards; }}\n"
            elif hero and not quiet and kinetic == "shake":
                anim += f", shake .36s linear {t + hero_in * 0.6:.2f}s 1"
            spans.append(f'<span class="{cls} k{k}" data-t="{esc(text)}">{inner}</span>')
            css.append(f"  .k{k} {{ animation: {anim}; }}\n" + extra)
            k += 1
        body.append(f'<div class="ln{" hl" if hero else ""}" style="{style}">{" ".join(spans)}</div>')
    css.append(f"  .lockup {{ animation: lockup-out {out_s:.2f}s ease-in {leave:.2f}s forwards; }}\n")
    if data.get("depth"):                                  # behind the head: the word grows slowly, depth not a sticker
        ox, oy = (data.get("origin") or [size[0] / 2, size[1] / 3])[:2]
        css.append(f"  .drift {{ transform-origin: {float(ox):.0f}px {float(oy):.0f}px; "
                   f"animation: drift {total:.2f}s linear forwards; }}\n"
                   f"  @keyframes drift {{ to {{ transform: scale({float(data.get('drift', 1.04)):.3f}); }} }}\n")
    css.append(f"  .wd.hero {{ color: {hero_ink}; }}\n")
    # a pair's in-between words and a whole line's lead-in: hero size, no accent (the emphasis stays on its words)
    css.append("  .wd.hero.quiet { color: #FFFFFF; }\n")
    css.append(f"  .wd.hero.chip {{ color: {theme.get('INK', '#0B0B0C')}; background: {accent}; }}\n")
    css.append(f"  .wd.hero.write::after {{ background: {accent}; }}\n")
    css.append(f"  @keyframes slam-in {{ from {{ opacity: 0; transform: scale({slam_from:.2f}); filter: blur(10px); }}"
               " to { opacity: 1; transform: none; filter: none; } }\n")
    # @font-face rules may sit anywhere in a stylesheet: the faces travel with the device's own CSS.
    return {"BODY_HTML": f'<div class="lockup"><div class="drift">{"".join(body)}</div></div>',
            "DEVICE_CSS": font_css + "".join(css)}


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
