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

How words arrive and leave, the hero's ink and the colours are the reel's art direction (plan/art_direction.py, chosen
from library/creative/art_direction.yaml): `enter`, `word_enter`, `exit`, `ink`, `colours` in the data. Without them the
house style above is drawn. Timings come from library/playbook/speech_grammar.yaml `motion`. Pure CSS animation: renders offline.
"""
from __future__ import annotations

import re
from functools import lru_cache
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


@lru_cache(maxsize=32)
def _face(file: str) -> dict:
    """{stem, cap, zero (ems), has}: the measures the drawn rupee sign needs to sit among a face's own figures."""
    try:
        from fontTools.pens.boundsPen import BoundsPen
        from fontTools.ttLib import TTFont

        from reels.paths import find_repo_root

        with TTFont(str(find_repo_root() / "fonts" / file), lazy=True) as f:
            cmap, gs, upem = f.getBestCmap() or {}, f.getGlyphSet(), int(f["head"].unitsPerEm)

            def box(ch: str):
                if ord(ch) not in cmap:
                    return None
                pen = BoundsPen(gs)
                gs[cmap[ord(ch)]].draw(pen)
                return pen.bounds
            i, h = box("l") or box("I"), box("H")
            zero = f["hmtx"].metrics[cmap[ord("0")]][0] / upem if ord("0") in cmap else 0.55
            return {"stem": (i[2] - i[0]) / upem if i else 0.09, "cap": h[3] / upem if h else 0.7, "zero": zero,
                    "has": ord("₹") in cmap}
    except Exception:                      # a bare unit test without the fonts
        return {"stem": 0.09, "cap": 0.7, "zero": 0.55, "has": False}


def rupee(file: str) -> str:
    """The rupee sign, drawn to the weight, height and width of the face it stands in. No bundled face carries the letter,
    and the browser's stand-in was a hairline beside heavy figures (still-page review, 2026-12-24)."""
    f = _face(file)
    cap, w = 1000.0, 1000.0 * f["zero"] / f["cap"]
    st = max(60.0, min(1000.0 * f["stem"] / f["cap"], 0.27 * w))
    bar = min(st * 0.8, 125.0)
    y1, y2, turn = bar / 2, 285.0, 570.0
    x0, x1 = 0.06 * w, 0.96 * w
    bowl = f"M{x0:.0f} {y1:.0f}H{0.36 * w:.0f}C{0.92 * w:.0f} {y1:.0f} {0.92 * w:.0f} {turn:.0f} {0.36 * w:.0f} {turn:.0f}H{x0:.0f}"
    leg = f"M{0.3 * w:.0f} {turn:.0f}L{0.8 * w:.0f} {cap:.0f}"
    return (f'<svg class="rs" viewBox="0 0 {w:.0f} {cap:.0f}" style="height:{f["cap"]:.3f}em;width:{f["zero"]:.3f}em" fill="none" '
            f'stroke="currentColor" stroke-width="{bar:.0f}"><path d="M{x0:.0f} {y1:.0f}H{x1:.0f}M{x0:.0f} {y2:.0f}H{x1:.0f}"/>'
            f'<path stroke-width="{st:.0f}" d="{bowl}"/><path stroke-width="{st:.0f}" d="{leg}"/></svg>')


def _draw(text: str, file: str) -> str:
    """Escaped text with a hand-drawn rupee sign wherever the face has none."""
    if "₹" not in text or _face(file)["has"]:
        return esc(text)
    return rupee(file).join(esc(part) for part in text.split("₹"))


def _style_of(group: str, oid: str | None) -> dict:
    """An entrance or exit from the library; {} keeps the house one (a plan made before art direction, a bare test)."""
    if not oid:
        return {}
    try:
        from reels.plan.art_direction import option

        return option(group, str(oid)) or {}
    except Exception:
        return {}


HEX = re.compile(r"#[0-9A-Fa-f]{6}")
QUIET_OUT_S = 0.12
SETTLED = "opacity:1;transform:none;filter:none"


def _keyframes(name: str, o: dict) -> str:
    if o.get("frames"):
        return f"  @keyframes {name} {{ {o['frames']} }}\n"
    return f"  @keyframes {name} {{ from {{ {o['from']} }} to {{ {o.get('to') or SETTLED} }} }}\n"


def _ink_css(ink: str, c: dict, dark_type: bool) -> str:
    """What the accented hero is made of. `.fill` is the element that holds the letters (a word, or each letter of one)."""
    a, deep, on = c["accent"], c["deep"], c["on_accent"]
    if ink == "gradient":
        return (f"  .inked .fill {{ color: transparent; background: linear-gradient(178deg, #FFFFFF -12%, {a} 42%, {deep} 104%); "
                "-webkit-background-clip: text; background-clip: text; padding: .06em .03em .14em; margin: -.06em -.03em -.14em; }\n"
                f"  .inked .rs {{ color: {a}; }}\n"
                "  .ln.inked { text-shadow: none; filter: drop-shadow(0 1px 2px rgba(0, 0, 0, .55)) drop-shadow(0 5px 14px rgba(0, 0, 0, .5)); }\n")
    if ink == "label":
        return (f"  .inked .bar {{ display: inline-block; background: {a}; padding: 0 .16em; opacity: 0; transform-origin: 0 50%; }}\n"
                f"  .inked .fill {{ color: {on}; }}\n  .ln.inked {{ text-shadow: none; }}\n"
                "  @keyframes bar-in { from { opacity: 1; clip-path: inset(0 100% 0 0); } to { opacity: 1; clip-path: inset(0); } }\n")
    if ink == "glow":
        return (f"  .inked .fill {{ color: color-mix(in srgb, {a} 62%, #FFFFFF); }}\n"
                f"  .ln.inked {{ text-shadow: 0 0 5px {a}, 0 0 16px {a}, 0 2px 14px rgba(0, 0, 0, .55); }}\n")
    if ink == "outline":
        return (f"  .inked .fill {{ color: transparent; -webkit-text-stroke: .022em {a}; animation-name: ink-in; }}\n"
                f"  @keyframes ink-in {{ from {{ color: transparent; }} to {{ color: {a}; }} }}\n"
                "  .ln.inked { text-shadow: none; filter: drop-shadow(0 4px 10px rgba(0, 0, 0, .45)); }\n")
    return f"  .inked .fill {{ color: {a}; }}\n"


def speech_lockup(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    lines = data.get("lines") or []
    size = data.get("size") or []
    if not lines or len(size) != 2:
        raise ValueError("speech-lockup needs data.size [w, h] and data.lines (plan/speech_design.py writes both)")
    m = _motion()
    word_in, hero_in = float(m.get("word_in_s", 0.22)), float(m.get("hero_in_s", 0.32))
    slam_from, out_s = float(m.get("slam_scale", 1.12)), float(m.get("out_s", 0.22))
    c = {"text": "#FFFFFF", "accent": theme.get("THEME_ACCENT", "#FFD400"), "on_accent": theme.get("INK", "#0B0B0C")}
    c["deep"] = theme.get("DEEP", c["accent"])
    for k_, v in (data.get("colours") or {}).items():
        if k_ in c and HEX.fullmatch(str(v)):
            c[k_] = str(v)
    accent, inked = c["accent"], bool(data.get("accent"))
    ink = str(data.get("ink") or "solid")
    enter, word_enter = _style_of("enters", data.get("enter")), _style_of("enters", data.get("word_enter"))
    leave_as = _style_of("exits", data.get("exit"))
    out_s = leave_as.get("ms", out_s * 1000) / 1000
    if leave_as and data.get("quiet"):                     # a quiet line steps out quickly: its time goes to being read
        out_s = min(out_s, QUIET_OUT_S)
    ahead = float(data.get("ahead_ms") or 0) / 1000
    kinetic = str(data.get("kinetic") or "")
    faces = {}
    for ln in lines:
        for f in (str(ln.get("file") or ""), str(ln.get("fallback") or ln.get("file") or "")):
            if not SAFE_FONT.fullmatch(f):
                raise ValueError(f"font file {f!r} is not a plain file name in fonts/")
            faces.setdefault(f, f"F{len(faces)}")
    font_css = "".join(f'  @font-face {{ font-family: "{fam}"; src: url("{f}"); }}\n' for f, fam in faces.items())
    body, css = [], []
    if enter and word_enter:                               # what an entrance does not name (a wipe has no blur) is already settled
        css.append("  .wd { transform: none; filter: none; }\n")
    if enter:
        css.append(_keyframes("enter-hero", enter))
    if word_enter:
        css.append(_keyframes("enter-word", word_enter))
    k = 0
    # the exit belongs to the end of the window: a hold that was made to be read is not spent fading
    leave = max(total - out_s - 0.04, 0.3) if leave_as else _leave(total)
    # Words arrive when they are said; when the phrase could not hold long enough after its last word, the later ones come
    # up to `ahead` early (plan/speech_design.settle), never before the word in front of them.
    said, first = [], None
    for ln in lines:
        for wd in ln.get("words") or []:
            t = at(wd.get("at"), 0.12 + 0.18 * len(said))
            first = t if first is None else min(first, t)
            said.append(t)
    said = [max(first or 0.0, t - ahead) for t in said]
    for ln in lines:
        file = str(ln["file"])
        fam = faces[file]
        fb = faces[str(ln.get("fallback") or ln["file"])]
        hero = bool(ln.get("hero"))
        style = (f'left:{int(ln.get("x", 18))}px;top:{int(ln.get("y", 0))}px;'
                 + (f'width:{int(ln["w"])}px;' if ln.get("w") else "right:18px;")
                 + f"font-family:'{fam}','{fb}','F_te',sans-serif;"
                 + f'font-size:{int(ln["px"])}px;'
                 f'line-height:{float(ln.get("lh", 1.1)):.2f};text-align:{esc(ln.get("align", "center"))};'
                 + ("font-style:italic;" if ln.get("italic") else ""))
        spans = []
        row = ln.get("words") or []
        t_line = said[k] if row else 0.0
        coloured = hero and inked and kinetic != "chip"
        barred = coloured and ink == "label"
        for wd in row:
            t = said[k]
            text = str(wd.get("text", ""))
            cls = "wd" + (" hero" if hero else "") + (" whisper" if wd.get("whisper") else "") + (" quiet" if wd.get("quiet") else "")
            inner, extra = _draw(text, file), ""
            how = enter if hero else word_enter
            letters = None
            if how:
                dur = float(how.get("ms", 320)) / 1000
                name = "enter-hero" if hero else "enter-word"
                anim = f"{name} {dur:.2f}s {how.get('ease', EASE)} {t:.2f}s both"
                joined = any("\u0900" <= ch <= "\u0d7f" for ch in text)
                if hero and how.get("by") == "letter" and not joined and not kinetic and "₹" not in text:
                    letters = (dur, float(how.get("stagger_ms", 34)) / 1000)
            else:
                dur = hero_in if hero else word_in
                anim = f"{'hero-in' if hero else 'wd-in'} {dur:.2f}s {EASE} {t:.2f}s forwards"
                if hero and data.get("slam"):
                    anim = f"slam-in {hero_in:.2f}s {EASE} {t:.2f}s forwards"
            if hero and data.get("split") in ("left", "right"):
                anim, letters = f"split-{data['split'][0]} {hero_in + 0.1:.2f}s {EASE} {t:.2f}s forwards", None
            if letters:
                # each letter is its own mover; the word itself only holds them (and the spread, when it has one)
                step = min(letters[1], 0.5 / max(len(text), 1))
                # a letter carries its own animation, so an outlined one must also carry the fill, or it stays hollow
                fills = coloured and ink == "outline" and not wd.get("quiet")
                inner = "".join(f'<span class="ch fill" style="animation:enter-hero {letters[0]:.2f}s {how.get("ease", EASE)} '
                                f'{t + n * step:.3f}s both{f", ink-in .28s ease {t + n * step + 0.24:.3f}s both" if fills else ""}">'
                                f'{esc(ch)}</span>' for n, ch in enumerate(text))
                anim = f"show .01s linear {t:.2f}s forwards"
            if hero and data.get("spread"):
                anim += f", spread {max(leave - t - 0.1, 0.4):.2f}s ease-out {t:.2f}s forwards"
            quiet = bool(wd.get("quiet"))
            if hero and not quiet and kinetic == "count" and _count_parts(text):
                pre, n, post = _count_parts(text)          # the number climbs to its value as it is said
                run = min(0.9, max(0.45, leave - t - 0.3))
                digits = COUNTABLE.match(text.strip()).group(2)
                inner = (f'{_draw(pre, file)}<span class="num"><span class="ghost">{esc(digits)}</span></span>{_draw(post, file)}')
                cls += " count"
                extra = (f"  .k{k} .num::after {{ content: counter(n{k}); counter-reset: n{k} var(--n{k}); "
                         f"animation: count{k} {run:.2f}s cubic-bezier(.2,.7,.2,1) {t:.2f}s both, settle-out .01s step-end {t + run:.2f}s forwards; }}\n"
                         f"  @property --n{k} {{ syntax: '<integer>'; inherits: false; initial-value: 0; }}\n"
                         f"  @keyframes count{k} {{ from {{ --n{k}: 0; }} to {{ --n{k}: {n}; }} }}\n"
                         # once it lands, the number as it is written ("4,900", grouping and all) takes over
                         f"  .k{k} .ghost {{ animation: settle-in .01s step-end {t + run:.2f}s forwards; }}\n")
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
            if coloured and ink == "outline":              # drawn first, filled as it lands
                extra += f"  .k{k} .fill {{ animation-duration: .28s; animation-delay: {t + 0.24:.2f}s; animation-fill-mode: both; }}\n"
            if not letters:
                inner = f'<span class="fill">{inner}</span>'
            spans.append(f'<span class="{cls} k{k}" data-t="{esc(text)}">{inner}</span>')
            css.append(f"  .k{k} {{ animation: {anim}; }}\n" + extra)
            k += 1
        row_html = " ".join(spans)
        if barred:
            row_html = f'<span class="bar" style="animation: bar-in .26s cubic-bezier(.65,0,.35,1) {t_line:.2f}s forwards">{row_html}</span>'
        cls_ln = "ln" + (" hl" if hero else "") + (" inked" if coloured else "")
        body.append(f'<div class="{cls_ln}" style="{style}">{row_html}</div>')
    css.append(f"  .lockup {{ animation: lockup-out {out_s:.2f}s ease-in {leave:.2f}s forwards; }}\n")
    if leave_as:
        css.append(f"  @keyframes lockup-out {{ from {{ opacity: 1; transform: none; filter: none; clip-path: inset(0); }} "
                   f"to {{ {leave_as['to']} }} }}\n")
    if data.get("depth"):                                  # behind the head: the word grows slowly, depth not a sticker
        ox, oy = (data.get("origin") or [size[0] / 2, size[1] / 3])[:2]
        css.append(f"  .drift {{ transform-origin: {float(ox):.0f}px {float(oy):.0f}px; "
                   f"animation: drift {total:.2f}s linear forwards; }}\n"
                   f"  @keyframes drift {{ to {{ transform: scale({float(data.get('drift', 1.04)):.3f}); }} }}\n")
    css.append(f"  .ln {{ color: {c['text']}; }}\n  .wd.whisper {{ color: color-mix(in srgb, {c['text']} 84%, transparent); }}\n")
    css.append(f"  .wd.hero {{ color: {accent if inked else c['text']}; }}\n")
    if data.get("dark_type"):                              # dark letters on a bright wall need no shadow, only air
        css.append("  .ln, .ln.hl { text-shadow: none; }\n")
    if inked:
        css.append(_ink_css(ink, c, bool(data.get("dark_type"))))
    # a whole line's lead-in: large, no accent (the emphasis stays on its last word). Only the ink's own animation is
    # switched off; the word keeps its entrance, or it would never appear (found on a still page, 2026-12-26)
    if not (inked and ink == "label"):
        css.append(f"  .wd.hero.quiet, .wd.hero.quiet .fill {{ color: {c['text']}; background: none; -webkit-text-stroke: 0; }}\n"
                   "  .wd.hero.quiet .fill { animation-name: none; }\n"
                   "  .wd.hero.quiet .fill.ch { animation-name: enter-hero; }\n")
    css.append(f"  .wd.hero.chip {{ color: {c['on_accent']}; background: {accent}; }}\n")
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
