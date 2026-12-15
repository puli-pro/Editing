"""Visual beat primitives: reusable graphics a tutorial beat can be drawn with (creator, 2026-12-10).

A beat says one idea in one picture while the speaker says it: a flow (A -> B -> C), a code or search term, an old
way struck out for the new one, two numbers side by side. Each builder writes BODY_HTML and DEVICE_CSS for a shared
template shell (hyperframes/templates/<name>/index.html); the words, icons, timings and surface come from the plan
entry's data, never from the reference that inspired the layout.

Surfaces (the paint) are separate from the layout: `glass_dark` (default: dark translucent glass that sits on any
footage), `clean_light` (white cards for a light room), `minimal_card` (flat off-white, no chrome). The ui-steps
demo shares the same names (devices_html.SURFACES).

Every move is timed to a word (`at`: a word ID) through the resolver, so a node lights or a line strikes on the
word that says it. Pure CSS animation: renders offline in HyperFrames.
"""
from __future__ import annotations

import re

from reels.render.devices_html import BUILDERS, EASE, Resolver, _frame_css, esc
from reels.render.icons import svg

TELUGU_RE = re.compile(r"[ఀ-౿]")
BEAT_SURFACES = ("glass_dark", "clean_light", "minimal_card")
POP = "cubic-bezier(.2, 1.4, .4, 1)"         # a small overshoot for the moment a node or number lands


def surface_tokens(data: dict, theme: dict) -> dict:
    """Colours of one surface. `accent` is the measured theme hue, so the beat belongs to this video."""
    surface = str(data.get("surface") or ("clean_light" if _light(theme) else "glass_dark"))
    if surface not in BEAT_SURFACES:
        raise ValueError(f"surface must be one of {BEAT_SURFACES}")
    accent = theme.get("THEME_ACCENT", "#FFC24A")
    if surface == "glass_dark":
        # Overlays are rendered on a transparent canvas and composited later, so CSS backdrop blur sees nothing:
        # the card's own opacity must hold the text over a bright hand moving behind it (worst case: pure white).
        return {"name": surface, "card": "rgba(18, 20, 26, .86)", "ink": "#F4F4F5", "dim": "rgba(244, 244, 245, .66)",
                "line": "rgba(255, 255, 255, .14)", "shadow": "0 22px 50px rgba(0, 0, 0, .42)",
                "edge": "inset 0 1px 0 rgba(255, 255, 255, .12)", "accent": accent, "on_accent": "#0B0B0C"}
    if surface == "clean_light":
        return {"name": surface, "card": "#FFFFFF", "ink": "#16161A", "dim": "rgba(22, 22, 26, .62)",
                "line": "rgba(22, 22, 26, .1)", "shadow": "0 18px 44px rgba(20, 20, 24, .2)",
                "edge": "inset 0 0 0 1px rgba(22, 22, 26, .06)", "accent": theme.get("DEEP", accent), "on_accent": "#FFFFFF"}
    return {"name": surface, "card": "#F7F6F3", "ink": "#16161A", "dim": "rgba(22, 22, 26, .62)",
            "line": "rgba(22, 22, 26, .12)", "shadow": "0 10px 26px rgba(0, 0, 0, .22)", "edge": "none",
            "accent": theme.get("DEEP", accent), "on_accent": "#FFFFFF"}


def _light(theme: dict) -> bool:
    try:
        return float(theme.get("WALL_LUMA", 0)) > 0.72
    except (TypeError, ValueError):
        return False


def _font(text: str) -> str:
    return '"Noto Sans Telugu", "Inter"' if TELUGU_RE.search(text) else '"Inter", "Noto Sans Telugu"'


def _base_css(s: dict) -> str:
    return (f"  .dev {{ position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; }}\n"
            f"  .card {{ background: {s['card']}; color: {s['ink']}; box-shadow: {s['shadow']}, {s['edge']};"
            f" backdrop-filter: blur(16px); }}\n"
            f"  @keyframes pop {{ from {{ opacity: 0; transform: translateY(18px) scale(.9); }} to {{ opacity: 1; transform: none; }} }}\n"
            f"  @keyframes lit {{ to {{ background: {s['accent']}; color: {s['on_accent']}; }} }}\n"
            f"  @keyframes draw {{ to {{ stroke-dashoffset: 0; }} }}\n"
            f"  @keyframes wipe {{ from {{ clip-path: inset(0 100% 0 0); }} to {{ clip-path: inset(0 0 0 0); }} }}\n"
            f"  @keyframes grow {{ from {{ transform: scaleX(0); }} to {{ transform: scaleX(1); }} }}\n"
            f"  @keyframes dim {{ to {{ opacity: .5; }} }}\n")


# --- flow diagram: A -> B -> C, each node arrives on the word that names it, the last one lights -------------------

def flow_diagram(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    nodes = data.get("nodes") or []
    if not 2 <= len(nodes) <= 4:
        raise ValueError("flow-diagram needs 2-4 nodes: [{label, icon?, at?}]")
    s = surface_tokens(data, theme)
    n = len(nodes)
    node_w = {2: 340, 3: 270, 4: 206}[n]
    # 28 px of air at each side: the cards' shadows and the landing pop stay inside the canvas (QA clipping warning on
    # every draft before 2026-12-15).
    edge = 28
    gap = (1000 - 2 * edge - n * node_w) / (n - 1) if n > 1 else 0
    css = [_base_css(s), _frame_css(total),
           f"  .flow {{ position: relative; width: 1000px; height: 300px; }}\n"
           f"  .node {{ position: absolute; top: 40px; width: {node_w}px; height: 220px; box-sizing: border-box;"
           f" border-radius: 34px; display: flex; flex-direction: column; align-items: center; justify-content: center;"
           f" gap: 18px; padding: 0 14px; opacity: 0; }}\n"
           f"  .node .ic {{ width: 64px; height: 64px; color: {s['accent']}; }}\n"
           f"  .node span {{ font-weight: 600; font-size: {40 if n < 4 else 34}px; line-height: 1.12; text-align: center;"
           f" letter-spacing: -.01em; }}\n"
           f"  .arrow {{ position: absolute; top: 150px; height: 0; }}\n"
           f"  .arrow svg {{ position: absolute; left: 0; top: -14px; overflow: visible; }}\n"
           f"  .arrow path {{ fill: none; stroke: {s['ink']}; stroke-opacity: .7; stroke-width: 5; stroke-linecap: round;"
           f" stroke-linejoin: round; stroke-dasharray: 200; stroke-dashoffset: 200; }}\n"]
    parts = []
    t_prev = 0.15
    for k, node in enumerate(nodes):
        node = node if isinstance(node, dict) else {"label": str(node)}
        t = max(at(node.get("at"), 0.15 + 0.45 * k), t_prev)
        t_prev = t + 0.12
        x = round(edge + k * (node_w + gap))
        icon = svg(node["icon"]) if node.get("icon") else ""
        label = str(node.get("label", ""))
        parts.append(f'<div class="node card n{k}" style="left:{x}px"><i>{icon}</i>'
                     f'<span style="font-family:{_font(label)}">{esc(label)}</span></div>')
        anim = f"pop .42s {POP} {t:.2f}s forwards"
        if k == n - 1:                          # the destination takes the accent: it is where the idea lands
            anim += f", lit .3s {EASE} {t + 0.35:.2f}s forwards"
        css.append(f"  .n{k} {{ animation: {anim}; }}\n")
        if k == n - 1:
            css.append(f"  .n{k} .ic {{ animation: ic-on .3s {EASE} {t + 0.35:.2f}s forwards; }}\n"
                       f"  @keyframes ic-on {{ to {{ color: {s['on_accent']}; }} }}\n")
        if k:
            ax0, w = round(x - gap + 10), round(gap - 20)
            parts.append(f'<div class="arrow a{k}" style="left:{ax0}px;width:{w}px"><svg width="{w}" height="28">'
                         f'<path d="M0 14 H{w - 4} M{w - 16} 3 L{w - 4} 14 L{w - 16} 25"/></svg></div>')
            css.append(f"  .a{k} path {{ animation: draw .34s {EASE} {max(t - 0.24, 0.1):.2f}s forwards; }}\n")
            if data.get("payload"):
                # the thing that moves (money): a token rides the arrow as it draws and lands in the next node
                t0 = max(t - 0.24, 0.1)
                parts.append(f'<div class="tok t{k}" style="left:{ax0}px">{svg(str(data["payload"]))}</div>')
                css.append(f"  .t{k} {{ animation: ride{k} .62s {EASE} {t0:.2f}s forwards; }}\n"
                           f"  @keyframes ride{k} {{ 0% {{ opacity: 0; transform: translateX(-60px) scale(.7); }}"
                           f" 20% {{ opacity: 1; transform: translateX(0) scale(1); }}"
                           f" 80% {{ opacity: 1; transform: translateX({w - 40}px) scale(1); }}"
                           f" 100% {{ opacity: 0; transform: translateX({w + 30}px) scale(.6); }} }}\n")
    if data.get("payload"):
        css.append(f"  .tok {{ position: absolute; top: 122px; width: 56px; height: 56px; border-radius: 50%; opacity: 0;"
                   f" display: grid; place-items: center; background: {s['accent']}; color: {s['on_accent']};"
                   f" box-shadow: 0 6px 16px rgba(0, 0, 0, .3); z-index: 2; }}\n"
                   f"  .tok .ic {{ width: 32px; height: 32px; }}\n")
    body = f'<div class="dev"><div class="flow">{"".join(parts)}</div></div>'
    return {"BODY_HTML": body, "DEVICE_CSS": "".join(css)}


# --- code or search pill: a term the viewer must type or remember (a coupon code, an app name, a search) ----------

def search_pill(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    text = str(data.get("text", "")).strip()
    if not text:
        raise ValueError("search-pill needs data.text (the code, app name or search term)")
    kind = str(data.get("kind", "code"))             # code | search | app
    s = surface_tokens(data, theme)
    icon = {"code": "tag", "search": "search", "app": "store"}.get(kind, "tag")
    label = str(data.get("label") or {"code": "CODE", "search": "SEARCH", "app": "PLAY STORE"}.get(kind, ""))
    t = at(data.get("at"), 0.3)
    latin = not TELUGU_RE.search(text)
    size = 76 if len(text) <= 10 else 60 if len(text) <= 16 else 48
    css = [_base_css(s), _frame_css(total),
           f"  .pill {{ position: relative; display: flex; align-items: center; gap: 28px; height: 170px;"
           f" box-sizing: border-box; padding: 0 44px 0 34px; border-radius: 85px; }}\n"
           f"  .pill .tile {{ width: 102px; height: 102px; border-radius: 51px; display: grid; place-items: center;"
           f" background: {s['accent']}; color: {s['on_accent']}; flex: none; }}\n"
           f"  .pill .tile .ic {{ width: 52px; height: 52px; }}\n"
           f"  .pill .txt {{ display: flex; flex-direction: column; gap: 10px; }}\n"
           f"  .pill .lab {{ font: 600 24px/1 'Inter'; letter-spacing: .32em; color: {s['dim']}; }}\n"
           f"  .pill .term {{ font: 800 {size}px/1 {'Display' if latin else _font(text)}; letter-spacing: {'.06em' if latin else '0'};"
           f" white-space: nowrap; }}\n"
           f"  .pill .copy {{ width: 58px; height: 58px; margin-left: 12px; color: {s['dim']}; opacity: 0; flex: none; }}\n"
           f"  .pill .copy .ic {{ width: 100%; height: 100%; }}\n"
           f"  @keyframes ch {{ to {{ opacity: 1; }} }}\n"]
    if latin and kind == "code":
        # typed one character at a time: a code is read letter by letter, so it arrives that way
        chars = "".join(f'<b class="c{k}">{esc(ch)}</b>' for k, ch in enumerate(text))
        step = min(0.07, 0.6 / max(len(text), 1))
        css.append("  .term b { opacity: 0; font-weight: inherit; }\n")
        css += [f"  .c{k} {{ animation: ch .01s linear {t + 0.1 + k * step:.2f}s forwards; }}\n" for k in range(len(text))]
        done = t + 0.1 + len(text) * step
        term = f'<span class="term">{chars}</span>'
    else:
        css.append(f"  .term {{ clip-path: inset(0 100% 0 0); animation: wipe .5s {EASE} {t + 0.1:.2f}s forwards; }}\n")
        done = t + 0.6
        term = f'<span class="term">{esc(text)}</span>'
    css.append(f"  .pill .copy {{ animation: ch .25s {EASE} {done + 0.15:.2f}s forwards; }}\n")
    body = (f'<div class="dev"><div class="pill card"><div class="tile">{svg(icon)}</div>'
            f'<div class="txt"><span class="lab">{esc(label.upper())}</span>{term}</div>'
            f'<div class="copy">{svg("copy")}</div></div></div>')
    return {"BODY_HTML": body, "DEVICE_CSS": "".join(css)}


# --- comparison strike: the old way struck out on its word, the new way rises in the accent -----------------------

def comparison_strike(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    old, new = data.get("old") or {}, data.get("new") or {}
    old = old if isinstance(old, dict) else {"text": str(old)}
    new = new if isinstance(new, dict) else {"text": str(new)}
    if not old.get("text") or not new.get("text"):
        raise ValueError("comparison-strike needs data.old.text and data.new.text")
    s = surface_tokens(data, theme)
    t_strike = at(old.get("at") or data.get("at"), 0.45)
    t_new = max(at(new.get("at"), t_strike + 0.35), t_strike + 0.25)
    css = [_base_css(s), _frame_css(total),
           f"  .cmp {{ display: flex; flex-direction: column; align-items: center; gap: 26px; }}\n"
           f"  .row {{ position: relative; display: flex; align-items: center; justify-content: center; gap: 22px;"
           f" min-width: 560px; height: 138px;"
           f" box-sizing: border-box; padding: 0 46px; border-radius: 30px; }}\n"
           f"  .row .ic {{ width: 52px; height: 52px; flex: none; }}\n"
           f"  .row span {{ font-weight: 700; font-size: 62px; line-height: 1; letter-spacing: -.01em; white-space: nowrap; }}\n"
           f"  .old {{ color: {s['dim']}; }}\n"
           f"  .old .ic {{ color: #FF5A4E; }}\n"
           f"  .old .strike {{ position: absolute; left: 30px; right: 30px; top: 50%; height: 7px; margin-top: -3px;"
           f" border-radius: 4px; background: #FF5A4E; transform-origin: left center; transform: scaleX(0);"
           f" animation: grow .32s {EASE} {t_strike:.2f}s forwards; }}\n"
           f"  .old {{ animation: dim .3s ease {t_strike + 0.2:.2f}s forwards; }}\n"
           f"  .new {{ background: {s['accent']}; color: {s['on_accent']}; opacity: 0;"
           f" animation: pop .44s {POP} {t_new:.2f}s forwards; }}\n"
           f"  .new .ic {{ color: {s['on_accent']}; }}\n"]
    o, nw = str(old["text"]), str(new["text"])
    body = (f'<div class="dev"><div class="cmp">'
            f'<div class="row card old">{svg(old.get("icon", "x"))}<span style="font-family:{_font(o)}">{esc(o)}</span>'
            f'<i class="strike"></i></div>'
            f'<div class="row new">{svg(new.get("icon", "check"))}<span style="font-family:{_font(nw)}">{esc(nw)}</span></div>'
            f'</div></div>')
    return {"BODY_HTML": body, "DEVICE_CSS": "".join(css)}


# --- stat split: two numbers side by side (half and half, before and after) ---------------------------------------

def stat_split(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    sides = data.get("sides") or []
    if len(sides) != 2:
        raise ValueError("stat-split needs exactly two sides: [{value, label, at?}, {value, label, at?}]")
    s = surface_tokens(data, theme)
    focus = int(data.get("focus", 1))               # which side takes the accent (the payoff), 0 or 1
    css = [_base_css(s), _frame_css(total),
           f"  .split {{ display: flex; align-items: stretch; height: 300px; border-radius: 40px; overflow: hidden; }}\n"
           f"  .side {{ width: 440px; display: flex; flex-direction: column; align-items: center; justify-content: center;"
           f" gap: 14px; opacity: 0; }}\n"
           f"  .side .v {{ font: 800 118px/1 'Display'; letter-spacing: -.03em; }}\n"
           f"  .side .l {{ font-weight: 600; font-size: 34px; line-height: 1.15; text-align: center; color: {s['dim']};"
           f" padding: 0 24px; }}\n"
           f"  .div {{ width: 3px; margin: 44px 0; background: {s['line']}; }}\n"
           f"  .s{focus} .v {{ color: {s['accent']}; }}\n"]
    if s["name"] != "glass_dark":
        css.append(f"  .s{focus} {{ background: color-mix(in srgb, {s['accent']} 8%, transparent); }}\n")
    parts = []
    for k, side in enumerate(sides):
        t = at(side.get("at"), 0.2 + 0.4 * k)
        css.append(f"  .s{k} {{ animation: pop .42s {POP} {t:.2f}s forwards; }}\n")
        lab = str(side.get("label", ""))
        parts.append(f'<div class="side s{k}"><span class="v">{esc(side.get("value", ""))}</span>'
                     f'<span class="l" style="font-family:{_font(lab)}">{esc(lab)}</span></div>')
        if k == 0:
            parts.append('<i class="div"></i>')
    body = f'<div class="dev"><div class="split card">{"".join(parts)}</div></div>'
    return {"BODY_HTML": body, "DEVICE_CSS": "".join(css)}


BEAT_BUILDERS = {"flow-diagram": flow_diagram, "search-pill": search_pill,
                 "comparison-strike": comparison_strike, "stat-split": stat_split}

# Beat primitive -> template. step_checklist reuses the checklist device; ui_mockup the ui-steps demo (with surface).
PRIMITIVES = {"flow_diagram": "flow-diagram", "code_or_search_pill": "search-pill",
              "comparison_strike": "comparison-strike", "stat_split_card": "stat-split",
              "step_checklist": "checklist", "ui_mockup": "ui-steps"}
BUILDERS.update(BEAT_BUILDERS)


# The Phase 16 primitives register themselves into BUILDERS and PRIMITIVES (they import the helpers above).
import reels.render.primitives_html  # noqa: E402,F401
