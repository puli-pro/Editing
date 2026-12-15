"""Phase 16 visual primitives: annotation, timeline, chart story, before/after wipe, definition card.

Same contract as beats_html.py (layout only, surface from `reels look`, every move on a word id via the resolver,
pure CSS animation so HyperFrames renders offline). Each builder returns BODY_HTML and DEVICE_CSS for the shared
template shell in hyperframes/templates/<name>/index.html.

Why these five (the gaps Revision 7 §7.1 found): a screen needs POINTING at (annotation), a process or a history
needs an ORDER (timeline), a number needs a SHAPE (chart story), a change needs a before and an after
(before-after wipe), and a new word needs its MEANING (definition card).
"""
from __future__ import annotations

from reels.render import beats_html
from reels.render.beats_html import POP, _base_css, _font, surface_tokens
from reels.render.devices_html import BUILDERS, EASE, Resolver, _frame_css, esc
from reels.render.icons import svg

MAX_ITEMS = {"timeline": 5, "chart-story": 5}


def _need(cond: bool, msg: str) -> None:
    if not cond:
        raise ValueError(msg)


# --- annotation: a ring or an arrow that points at one spot on a screen, with a short label -------------------------

def annotation(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    shape = str(data.get("shape", "ring"))
    _need(shape in ("ring", "arrow"), "annotation shape must be ring or arrow")
    label = str(data.get("label", "")).strip()
    s = surface_tokens(data, theme)
    t = at(data.get("at"), 0.3)
    w, h = 700, 360
    cx, cy = w / 2, 150
    css = [_base_css(s), _frame_css(total),
           "  .ann { position: relative; width: 700px; height: 360px; }\n"
           "  .ann svg { position: absolute; left: 0; top: 0; overflow: visible; }\n"
           f"  .mark {{ fill: none; stroke: {s['accent']}; stroke-width: 9; stroke-linecap: round; stroke-linejoin: round;"
           f" stroke-dasharray: 1000; stroke-dashoffset: 1000; filter: drop-shadow(0 4px 10px rgba(0,0,0,.45));"
           f" animation: draw .62s {EASE} {t:.2f}s forwards; }}\n"
           f"  .tag {{ position: absolute; left: 50%; top: 262px; transform: translateX(-50%); opacity: 0;"
           f" padding: 16px 32px; border-radius: 999px; font-weight: 600; font-size: 38px; white-space: nowrap;"
           f" animation: pop .4s {POP} {t + 0.45:.2f}s forwards; }}\n"]
    if shape == "ring":
        mark = f'<ellipse class="mark" cx="{cx}" cy="{cy}" rx="150" ry="104" transform="rotate(-4 {cx} {cy})"/>'
    else:                                       # a hand-drawn feeling arrow: a shaft and an open head, tip at the target
        mark = (f'<path class="mark" d="M{cx - 150} {cy - 100} C{cx - 90} {cy - 40} {cx - 50} {cy - 10} {cx - 8} {cy + 10}'
                f' M{cx - 8} {cy + 10} L{cx - 58} {cy + 6} M{cx - 8} {cy + 10} L{cx - 30} {cy - 36}"/>')
    tag = f'<div class="tag card" style="font-family:{_font(label)}">{esc(label)}</div>' if label else ""
    body = f'<div class="dev"><div class="ann"><svg width="{w}" height="{h}">{mark}</svg>{tag}</div></div>'
    return {"BODY_HTML": body, "DEVICE_CSS": "".join(css)}


# --- timeline: 2-5 moments on a line, each lighting on the word that names it --------------------------------------

def timeline(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    items = data.get("items") or []
    _need(2 <= len(items) <= MAX_ITEMS["timeline"], "timeline needs 2-5 items: [{label, when?, at?}]")
    s = surface_tokens(data, theme)
    n = len(items)
    step = 680 / (n - 1)
    css = [_base_css(s), _frame_css(total),
           "  .tl { position: relative; width: 900px; height: 300px; }\n"
           f"  .rail {{ position: absolute; left: 110px; top: 120px; width: 680px; height: 6px; border-radius: 3px;"
           f" background: {s['line']}; }}\n"
           f"  .fill {{ position: absolute; left: 110px; top: 120px; width: 680px; height: 6px; border-radius: 3px;"
           f" background: {s['accent']}; transform-origin: left; transform: scaleX(0); }}\n"
           f"  .dot {{ position: absolute; top: 105px; width: 36px; height: 36px; margin-left: -18px; border-radius: 50%;"
           f" box-sizing: border-box; border: 6px solid {s['accent']}; background: {s['card']}; opacity: 0; }}\n"
           f"  .cap {{ position: absolute; width: {min(int(step) - 12, 220)}px; margin-left: -{min(int(step) - 12, 220) // 2}px;"
           f" text-align: center; opacity: 0; }}\n"
           f"  .cap b {{ display: block; font: 800 34px/1.1 'Display'; color: {s['accent']}; letter-spacing: -.02em; }}\n"
           f"  .cap span {{ display: block; margin-top: 8px; font-weight: 600; font-size: 30px; line-height: 1.15; color: {s['ink']};"
           f" text-shadow: 0 2px 10px rgba(0,0,0,.35); }}\n"]
    parts = ['<div class="rail"></div><div class="fill f"></div>']
    t_prev = 0.15
    for k, it in enumerate(items):
        it = it if isinstance(it, dict) else {"label": str(it)}
        t = max(at(it.get("at"), 0.2 + 0.5 * k), t_prev)
        t_prev = t + 0.15
        x = round(110 + k * step)
        above = k % 2 == 0                       # captions alternate above and below the line so neighbours never touch
        lab, when = str(it.get("label", "")), str(it.get("when", ""))
        parts.append(f'<i class="dot d{k}" style="left:{x}px"></i>')
        parts.append(f'<div class="cap c{k}" style="left:{x}px;top:{4 if above else 158}px;font-family:{_font(lab)}">'
                     f'{f"<b>{esc(when)}</b>" if when else ""}<span>{esc(lab)}</span></div>')
        css.append(f"  .d{k} {{ animation: pop .36s {POP} {t:.2f}s forwards; }}\n"
                   f"  .c{k} {{ animation: pop .4s {POP} {t + 0.08:.2f}s forwards; }}\n")
    t_last = max(at(items[-1].get("at") if isinstance(items[-1], dict) else None, 0.2 + 0.5 * (n - 1)), 0.4)
    css.append(f"  .f {{ animation: grow {max(t_last - 0.15, 0.3):.2f}s {EASE} 0.15s forwards; }}\n")
    return {"BODY_HTML": f'<div class="dev"><div class="tl">{"".join(parts)}</div></div>', "DEVICE_CSS": "".join(css)}


# --- chart story: bars that grow (or a line that draws) with the last value in the accent --------------------------

def chart_story(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    items = data.get("items") or []
    _need(2 <= len(items) <= MAX_ITEMS["chart-story"], "chart-story needs 2-5 items: [{label, value, at?}]")
    kind = str(data.get("kind", "bars"))
    _need(kind in ("bars", "line"), "chart-story kind must be bars or line")
    try:
        vals = [float(i["value"]) for i in items]
    except (KeyError, TypeError, ValueError):
        raise ValueError("chart-story items need a numeric value") from None
    _need(all(v >= 0 for v in vals) and max(vals) > 0, "chart-story values must be zero or more, and not all zero")
    unit = str(data.get("unit", ""))
    s = surface_tokens(data, theme)
    n, top = len(items), max(vals)
    css = [_base_css(s), _frame_css(total),
           f"  .chart {{ position: relative; width: 900px; height: 340px; padding: 28px 40px 18px; box-sizing: border-box;"
           f" border-radius: 40px; }}\n"]
    parts = []
    if kind == "bars":
        bw = int(min(120, 760 / n - 30))
        css.append(f"  .bars {{ position: relative; display: flex; align-items: flex-end; justify-content: space-around;"
                   f" height: 292px; }}\n"
                   f"  .col {{ display: flex; flex-direction: column; align-items: center; justify-content: flex-end; height: 100%;"
                   f" width: {bw + 30}px; }}\n"
                   f"  .bar {{ width: {bw}px; border-radius: 16px 16px 6px 6px; background: {s['dim']}; transform-origin: bottom;"
                   f" transform: scaleY(0); }}\n"
                   f"  .col:last-child .bar {{ background: {s['accent']}; }}\n"
                   f"  .num {{ font: 800 40px/1 'Display'; letter-spacing: -.02em; margin-bottom: 10px; opacity: 0; }}\n"
                   f"  .lab {{ margin-top: 10px; font-weight: 600; font-size: 28px; color: {s['dim']}; opacity: 0; }}\n")
        for k, it in enumerate(items):
            t = at(it.get("at"), 0.2 + 0.4 * k)
            hpx = max(round(vals[k] / top * 190), 8)
            lab = str(it.get("label", ""))
            val = f"{vals[k]:g}{unit}"
            parts.append(f'<div class="col"><span class="num n{k}">{esc(val)}</span><div class="bar b{k}" style="height:{hpx}px"></div>'
                         f'<span class="lab l{k}" style="font-family:{_font(lab)}">{esc(lab)}</span></div>')
            css.append(f"  .b{k} {{ animation: up .55s {EASE} {t:.2f}s forwards; }}\n"
                       f"  .n{k}, .l{k} {{ animation: ch .3s {EASE} {t + 0.3:.2f}s forwards; }}\n")
        css.append("  @keyframes up { to { transform: scaleY(1); } }\n  @keyframes ch { to { opacity: 1; } }\n")
        body = f'<div class="chart card"><div class="bars">{"".join(parts)}</div></div>'
    else:
        w, h = 820, 190
        pts = [(round(40 + k * (w - 80) / (n - 1)), round(h - 10 - vals[k] / top * (h - 40))) for k in range(n)]
        d = "M" + " L".join(f"{x} {y}" for x, y in pts)
        t0 = at(items[0].get("at"), 0.25)
        t1 = max(at(items[-1].get("at"), 0.25 + 0.4 * n), t0 + 0.6)
        css.append(f"  .line {{ fill: none; stroke: {s['accent']}; stroke-width: 9; stroke-linecap: round; stroke-linejoin: round;"
                   f" stroke-dasharray: 1400; stroke-dashoffset: 1400; animation: draw {t1 - t0 + 0.2:.2f}s {EASE} {t0:.2f}s forwards; }}\n"
                   f"  .pt {{ fill: {s['card']}; stroke: {s['accent']}; stroke-width: 6; opacity: 0; }}\n"
                   f"  .cl {{ position: absolute; font-weight: 600; font-size: 28px; color: {s['dim']}; transform: translateX(-50%);"
                   f" opacity: 0; }}\n"
                   f"  .cv {{ position: absolute; font: 800 36px/1 'Display'; color: {s['ink']}; transform: translateX(-50%); opacity: 0; }}\n"
                   "  @keyframes ch { to { opacity: 1; } }\n")
        dots, caps = [], []
        for k, (x, y) in enumerate(pts):
            t = at(items[k].get("at"), t0 + (t1 - t0) * k / (n - 1))
            lab = str(items[k].get("label", ""))
            dots.append(f'<circle class="pt p{k}" cx="{x}" cy="{y}" r="13"/>')
            caps.append(f'<span class="cv v{k}" style="left:{x + 80}px;top:{max(y - 25, 4)}px">{esc(f"{vals[k]:g}{unit}")}</span>'
                        f'<span class="cl q{k}" style="left:{x + 80}px;top:{h + 38}px;font-family:{_font(lab)}">{esc(lab)}</span>')
            css.append(f"  .p{k}, .v{k}, .q{k} {{ animation: ch .3s {EASE} {t:.2f}s forwards; }}\n")
        body = (f'<div class="chart card"><svg width="{w}" height="{h + 20}" style="margin-left:40px;overflow:visible">'
                f'<path class="line" d="{d}"/>{"".join(dots)}</svg>{"".join(caps)}</div>')
    return {"BODY_HTML": f'<div class="dev">{body}</div>', "DEVICE_CSS": "".join(css)}


# --- before / after wipe: one canvas, the "after" revealed by a moving edge on its word ----------------------------

def before_after(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    before, after = data.get("before") or {}, data.get("after") or {}
    before = before if isinstance(before, dict) else {"text": str(before)}
    after = after if isinstance(after, dict) else {"text": str(after)}
    _need(before.get("text") and after.get("text"), "before-after needs data.before.text and data.after.text")
    s = surface_tokens(data, theme)
    t = at(after.get("at") or data.get("at"), 0.9)
    css = [_base_css(s), _frame_css(total),
           f"  .ba {{ position: relative; width: 900px; height: 300px; border-radius: 40px; overflow: hidden; }}\n"
           f"  .pane {{ position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center;"
           f" justify-content: center; gap: 16px; padding: 0 60px; text-align: center; }}\n"
           f"  .pane small {{ font-weight: 600; font-size: 26px; letter-spacing: .16em; text-transform: uppercase; color: {s['dim']}; }}\n"
           f"  .pane span {{ font: 800 76px/1.05 'Display'; letter-spacing: -.02em; }}\n"
           f"  .after {{ background: {s['accent']}; color: {s['on_accent']}; clip-path: inset(0 100% 0 0);"
           f" animation: wipe .7s {EASE} {t:.2f}s forwards; }}\n"
           f"  .after small {{ color: {s['on_accent']}; opacity: .7; }}\n"
           f"  .edge {{ position: absolute; top: 0; bottom: 0; width: 6px; background: {s['ink']}; left: 0; opacity: 0;"
           f" animation: sweep .7s {EASE} {t:.2f}s forwards; }}\n"
           f"  @keyframes sweep {{ 0% {{ opacity: 1; left: 0; }} 92% {{ opacity: 1; }} 100% {{ opacity: 0; left: 906px; }} }}\n"]
    b, a = str(before["text"]), str(after["text"])
    body = (f'<div class="dev"><div class="ba card"><div class="pane"><small>{esc(before.get("tag", "Before"))}</small>'
            f'<span style="font-family:{_font(b)}">{esc(b)}</span></div>'
            f'<div class="pane after"><small>{esc(after.get("tag", "After"))}</small>'
            f'<span style="font-family:{_font(a)}">{esc(a)}</span></div><i class="edge"></i></div></div>')
    return {"BODY_HTML": body, "DEVICE_CSS": "".join(css)}


# --- definition card: a term and what it means, the meaning typed on after the term lands ---------------------------

def definition_card(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    term, meaning = str(data.get("term", "")).strip(), str(data.get("meaning", "")).strip()
    _need(term and meaning, "definition-card needs data.term and data.meaning")
    _need(len(meaning) <= 90, "definition-card meaning is read in two seconds: keep it under 90 characters")
    s = surface_tokens(data, theme)
    t = at(data.get("at"), 0.25)
    t2 = max(at(data.get("meaning_at"), t + 0.6), t + 0.45)
    css = [_base_css(s), _frame_css(total),
           f"  .def {{ width: 860px; box-sizing: border-box; padding: 44px 56px 48px; border-radius: 40px; }}\n"
           f"  .term {{ display: block; font: 800 84px/1.05 'Display'; letter-spacing: -.025em; color: {s['accent']}; opacity: 0;"
           f" animation: pop .42s {POP} {t:.2f}s forwards; }}\n"
           f"  .rule {{ height: 4px; width: 110px; margin: 22px 0; border-radius: 2px; background: {s['line']}; transform-origin: left;"
           f" transform: scaleX(0); animation: grow .4s {EASE} {t + 0.3:.2f}s forwards; }}\n"
           f"  .mean {{ display: block; font-weight: 600; font-size: 44px; line-height: 1.22; color: {s['ink']}; opacity: 0;"
           f" animation: pop .45s {POP} {t2:.2f}s forwards; font-family: {_font(meaning)}; }}\n"]
    body = (f'<div class="dev"><div class="def card"><span class="term" style="font-family:{_font(term)}">{esc(term)}</span>'
            f'<div class="rule"></div><span class="mean">{esc(meaning)}</span></div></div>')
    return {"BODY_HTML": body, "DEVICE_CSS": "".join(css)}


# --- notification: a phone notification dropping in ("payment received", "OTP", "cashback credited") ----------------

def notification(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    title, body = str(data.get("title", "")).strip(), str(data.get("body", "")).strip()
    _need(title and body, "notification needs data.title and data.body")
    _need(len(body) <= 80, "notification body is one line: keep it under 80 characters")
    app = str(data.get("app", "")).strip()
    icon = str(data.get("icon", "bell"))
    s = surface_tokens(data, theme)
    t = at(data.get("at"), 0.3)
    css = [_base_css(s), _frame_css(total),
           f"  .note {{ display: flex; align-items: center; gap: 26px; width: 860px; box-sizing: border-box; padding: 28px 36px;"
           f" border-radius: 44px; opacity: 0; transform: translateY(-70px) scale(.94);"
           f" animation: drop .6s {POP} {t:.2f}s forwards; }}\n"
           f"  @keyframes drop {{ to {{ opacity: 1; transform: none; }} }}\n"
           f"  .tile {{ flex: none; width: 92px; height: 92px; border-radius: 24px; display: flex; align-items: center;"
           f" justify-content: center; background: {s['accent']}; color: {s['on_accent']}; }}\n"
           f"  .tile .ic {{ width: 52px; height: 52px; }}\n"
           f"  .txt {{ min-width: 0; flex: 1; }}\n"
           f"  .top {{ display: flex; justify-content: space-between; align-items: baseline; gap: 20px; font-weight: 600;"
           f" font-size: 25px; letter-spacing: .06em; text-transform: uppercase; color: {s['dim']}; }}\n"
           f"  .ttl {{ display: block; margin-top: 6px; font-weight: 600; font-size: 40px; line-height: 1.12; letter-spacing: -.01em; }}\n"
           f"  .bdy {{ display: block; margin-top: 4px; font-weight: 400; font-size: 33px; line-height: 1.2; color: {s['ink']}; opacity: .86; }}\n"]
    body_html = (f'<div class="dev"><div class="note card"><div class="tile">{svg(icon)}</div><div class="txt">'
                 f'<div class="top"><span>{esc(app or "Notification")}</span><span>now</span></div>'
                 f'<span class="ttl" style="font-family:{_font(title)}">{esc(title)}</span>'
                 f'<span class="bdy" style="font-family:{_font(body)}">{esc(body)}</span></div></div></div>')
    return {"BODY_HTML": body_html, "DEVICE_CSS": "".join(css)}


# --- Phase 16.5 (creative benchmark, docs/creative-benchmark.md): four more shapes the benchmarks use -------------------

def counter_stack(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    """2-4 stat chips that stack one by one ("292+ worked with", "2,000+ customers"): proof that accumulates."""
    items = data.get("items") or []
    _need(2 <= len(items) <= 4, "counter-stack needs 2-4 items: [{value, label?, at?}]")
    s = surface_tokens(data, theme)
    css = [_base_css(s), _frame_css(total),
           "  .stack { position: relative; width: 560px; display: flex; flex-direction: column; gap: 16px; align-items: flex-start; }\n"
           f"  .chip {{ display: flex; align-items: baseline; gap: 18px; padding: 16px 34px 18px; border-radius: 30px; opacity: 0;"
           f" background: {s['accent']}; color: {s['on_accent']}; box-shadow: {s['shadow']}; }}\n"
           "  .chip b { font: 800 66px/1 'Display'; letter-spacing: -.03em; }\n"
           "  .chip span { font-weight: 600; font-size: 30px; line-height: 1.1; opacity: .78; }\n"]
    parts, t_prev = [], 0.0
    for k, it in enumerate(items):
        it = it if isinstance(it, dict) else {"value": str(it)}
        val = str(it.get("value", "")).strip()
        _need(val, "counter-stack items need a value")
        t = max(at(it.get("at"), 0.3 + 0.5 * k), t_prev + 0.2)
        t_prev = t
        lab = str(it.get("label", ""))
        tilt = (-2.0, 1.5, -1.0, 2.0)[k]
        parts.append(f'<div class="chip c{k}"><b>{esc(val)}</b><span style="font-family:{_font(lab)}">{esc(lab)}</span></div>')
        css.append(f"  .c{k} {{ transform: rotate({tilt}deg) translateY(20px) scale(.92); animation: cs .42s {POP} {t:.2f}s forwards; }}\n")
    css.append("  @keyframes cs { to { opacity: 1; transform: none; } }\n")
    return {"BODY_HTML": f'<div class="dev" style="align-items:flex-start;justify-content:flex-start;padding:12px 0 0 16px"><div class="stack">{"".join(parts)}</div></div>',
            "DEVICE_CSS": "".join(css)}


def recap_pills(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    """The video's own parts as a closing list: each pill gets its tick on the word that names it."""
    items = data.get("items") or []
    _need(2 <= len(items) <= 4, "recap-pills needs 2-4 items: [{label, icon?, at?}]")
    s = surface_tokens(data, theme)
    css = [_base_css(s), _frame_css(total),
           "  .recap { display: flex; flex-direction: column; gap: 18px; width: 760px; }\n"
           f"  .rp {{ display: flex; align-items: center; gap: 22px; padding: 16px 28px 16px 18px; border-radius: 999px; opacity: 0;"
           f" transform: translateY(18px); }}\n"
           f"  .rp .tile {{ flex: none; width: 64px; height: 64px; border-radius: 50%; display: flex; align-items: center;"
           f" justify-content: center; background: {s['line']}; color: {s['accent']}; }}\n"
           "  .rp .tile .ic { width: 34px; height: 34px; }\n"
           "  .rp span { flex: 1; font-weight: 600; font-size: 40px; letter-spacing: -.01em; }\n"
           f"  .rp .tick {{ flex: none; width: 54px; height: 54px; border-radius: 50%; display: flex; align-items: center;"
           f" justify-content: center; border: 4px solid {s['line']}; color: transparent; }}\n"
           "  .rp .tick .ic { width: 30px; height: 30px; }\n"]
    parts, t_prev = [], 0.0
    for k, it in enumerate(items):
        it = it if isinstance(it, dict) else {"label": str(it)}
        lab = str(it.get("label", "")).strip()
        _need(lab, "recap-pills items need a label")
        t = max(at(it.get("at"), 0.3 + 0.55 * k), t_prev + 0.25)
        t_prev = t
        parts.append(f'<div class="rp card r{k}"><i class="tile">{svg(str(it.get("icon", "check")))}</i>'
                     f'<span style="font-family:{_font(lab)}">{esc(lab)}</span><i class="tick k{k}">{svg("check")}</i></div>')
        css.append(f"  .r{k} {{ animation: pop .4s {POP} {t:.2f}s forwards; }}\n"
                   f"  .k{k} {{ animation: tick .3s {EASE} {t + 0.35:.2f}s forwards; }}\n")
    css.append(f"  @keyframes tick {{ to {{ background: {s['accent']}; border-color: {s['accent']}; color: {s['on_accent']}; }} }}\n")
    return {"BODY_HTML": f'<div class="dev"><div class="recap">{"".join(parts)}</div></div>', "DEVICE_CSS": "".join(css)}


def device_screen(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    """A phone's lock screen (time, date) with one notification arriving on its word."""
    note = data.get("notification") or {}
    note = note if isinstance(note, dict) else {"title": str(note)}
    title = str(note.get("title", "")).strip()
    _need(title, "device-screen needs data.notification.title")
    s = surface_tokens(data, theme)
    t = at(note.get("at") or data.get("at"), 0.6)
    clock, date = str(data.get("time", "10:24")), str(data.get("date", ""))
    css = [_base_css(s), _frame_css(total),
           "  .phone { position: relative; width: 460px; height: 760px; box-sizing: border-box; border-radius: 70px; padding: 18px;"
           "   background: #0B0B0C; box-shadow: 0 30px 70px rgba(0,0,0,.5); }\n"
           f"  .scr {{ position: relative; width: 100%; height: 100%; border-radius: 54px; overflow: hidden; display: flex;"
           f" flex-direction: column; align-items: center; padding-top: 120px; box-sizing: border-box;"
           f" background: linear-gradient(170deg, {s['accent']} -40%, #101114 62%); color: #F4F4F5; }}\n"
           "  .scr::before { content: ''; position: absolute; top: 22px; left: 50%; width: 120px; height: 34px; margin-left: -60px;"
           "   border-radius: 17px; background: #000; }\n"
           "  .clk { font: 800 118px/1 'Display'; letter-spacing: -.04em; }\n"
           "  .dt { margin-top: 10px; font-weight: 600; font-size: 28px; opacity: .72; }\n"
           f"  .nt {{ position: absolute; left: 22px; right: 22px; bottom: 120px; display: flex; gap: 16px; align-items: center;"
           f" padding: 18px 20px; border-radius: 26px; background: rgba(255,255,255,.16); opacity: 0; transform: translateY(40px) scale(.95);"
           f" animation: nin .5s {POP} {t:.2f}s forwards; }}\n"
           "  @keyframes nin { to { opacity: 1; transform: none; } }\n"
           f"  .nt .tile {{ flex: none; width: 54px; height: 54px; border-radius: 15px; display: flex; align-items: center;"
           f" justify-content: center; background: {s['accent']}; color: {s['on_accent']}; }}\n"
           "  .nt .tile .ic { width: 30px; height: 30px; }\n"
           "  .nt b { display: block; font-weight: 600; font-size: 26px; line-height: 1.15; }\n"
           "  .nt span { display: block; font-size: 22px; line-height: 1.2; opacity: .75; margin-top: 2px; }\n"]
    nb = str(note.get("body", ""))
    body = (f'<div class="dev"><div class="phone"><div class="scr"><div class="clk">{esc(clock)}</div>'
            f'{f"<div class=dt>{esc(date)}</div>" if date else ""}'
            f'<div class="nt"><i class="tile">{svg(str(note.get("icon", "message")))}</i><div><b style="font-family:{_font(title)}">{esc(title)}</b>'
            f'{f"<span style=font-family:{_font(nb)}>{esc(nb)}</span>" if nb else ""}</div></div></div></div></div>')
    return {"BODY_HTML": body, "DEVICE_CSS": "".join(css)}


def waveform(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    """A sound drawn as bars. `levels` (0-1) come from the speaker's own loudness (planner), never invented here."""
    levels = data.get("levels") or []
    _need(isinstance(levels, list) and 6 <= len(levels) <= 48, "waveform needs data.levels: 6-48 numbers from 0 to 1")
    try:
        lv = [max(0.08, min(1.0, float(v))) for v in levels]
    except (TypeError, ValueError):
        raise ValueError("waveform levels must be numbers") from None
    s = surface_tokens(data, theme)
    t = at(data.get("at"), 0.3)
    n = len(lv)
    bw = int(min(26, 820 / n * 0.6))
    gap = (820 - n * bw) / max(n - 1, 1)
    css = [_base_css(s), _frame_css(total),
           f"  .wf {{ position: relative; width: 880px; height: 220px; display: flex; align-items: center; justify-content: center;"
           f" gap: {gap:.1f}px; }}\n"
           f"  .bar {{ width: {bw}px; border-radius: {bw // 2}px; background: {s['accent']}; transform: scaleY(0);"
           f" filter: drop-shadow(0 4px 10px rgba(0,0,0,.35)); }}\n"
           "  @keyframes rise { to { transform: scaleY(1); } }\n"
           "  @keyframes beat { 0%, 100% { transform: scaleY(1); } 50% { transform: scaleY(.62); } }\n"]
    parts = []
    for k, v in enumerate(lv):
        h = round(40 + v * 170)
        parts.append(f'<i class="bar b{k}" style="height:{h}px"></i>')
        css.append(f"  .b{k} {{ animation: rise .32s {EASE} {t + 0.035 * k:.2f}s forwards, beat {0.5 + (k % 5) * 0.09:.2f}s ease-in-out"
                   f" {t + 0.035 * k + 0.35:.2f}s infinite; }}\n")
    return {"BODY_HTML": f'<div class="dev"><div class="wf">{"".join(parts)}</div></div>', "DEVICE_CSS": "".join(css)}


PRIMITIVE_BUILDERS = {"notification": notification, "annotation": annotation, "timeline": timeline, "chart-story": chart_story,
                      "before-after": before_after, "definition-card": definition_card,
                      "counter-stack": counter_stack, "recap-pills": recap_pills, "device-screen": device_screen, "waveform": waveform}
NEW_PRIMITIVES = {"notification": "notification", "kinetic_text": "kinetic-text", "count_up": "kinetic-text", "annotation": "annotation", "timeline": "timeline", "chart_story": "chart-story",
                  "before_after_wipe": "before-after", "definition_card": "definition-card",
                  "counter_stack": "counter-stack", "recap_pills": "recap-pills", "device_screen": "device-screen", "waveform": "waveform",
                  "state_toggles": "prop-toggles", "level_meter": "prop-meter", "follow_pill": "follow-profile", "series_title": "title-header",
                  "follow_button": "follow-cta"}
SIZES = {"notification": [960, 260], "annotation": [700, 360], "timeline": [900, 300], "chart-story": [900, 340], "before-after": [900, 300],
         "definition-card": [860, 320], "counter-stack": [600, 640], "recap-pills": [800, 520],
         "device-screen": [500, 800], "waveform": [900, 240]}
BUILDERS.update(PRIMITIVE_BUILDERS)
beats_html.PRIMITIVES.update(NEW_PRIMITIVES)
