"""Builders for data-driven insert devices: plan data (with word IDs for timing) -> HTML + timing CSS.

Each device template (hyperframes/templates/<name>/) keeps its static design CSS in index.html and declares
`"builder": "<name>"` in template.json. The builder writes the body and the per-reel timing: every move lands on the
word that motivates it (`"at": "w_0123"` in the data, resolved to seconds from the insert's start).

Principles the builders share (docs/creative-direction.md, "What the creator's own edit teaches"):
- one theme hue (from `reels look`) through every device; real-world semantics keep their colours (a battery under
  20% is red, Wi-Fi off is struck through) because the viewer already reads them that way
- motion has a reason: things arrive on their word, change on their word and leave before the next idea
- an entrance and an exit for everything; the leave finishes with the insert so nothing is cut mid-move
"""

from __future__ import annotations

import html
import re
from typing import Any, Callable

from reels.render.icons import svg

EASE = "cubic-bezier(.22, 1, .36, 1)"      # the reference's ease: fast out, long settle
ENTER_S = 0.38
LEAVE_S = 0.28

Resolver = Callable[[Any, float], float]


def esc(text: Any) -> str:
    return html.escape(str(text))


def _pct(t: float, total: float) -> str:
    return f"{max(0.0, min(100.0, 100 * t / max(total, 0.01))):.3f}%"


def _leave(total: float) -> float:
    return max(total - LEAVE_S, 0.4)


def _frame_css(total: float) -> str:
    """The device as a whole: rises in, leaves at the end."""
    return (f"  .dev {{ opacity: 0; transform: translateY(26px) scale(.96);"
            f" animation: dev-in {ENTER_S}s {EASE} .02s forwards, dev-out {LEAVE_S}s ease-in {_leave(total):.2f}s forwards; }}\n"
            "  @keyframes dev-in { to { opacity: 1; transform: none; } }\n"
            "  @keyframes dev-out { from { opacity: 1; transform: none; } to { opacity: 0; transform: translateY(-14px) scale(.97); } }\n")


# --- meter: volume / battery / brightness / progress, moving on its word -------------------------------------------

def battery_colour(p: float) -> str:
    """The colours every phone uses: green when healthy, amber when low, red when critical."""
    return "#34C759" if p >= 50 else "#FF9F0A" if p >= 20 else "#FF3B30"


def meter(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    kind = str(data.get("kind", "progress")).lower()
    p0, p1 = float(data.get("from", 0)), float(data.get("to", 100))
    t = at(data.get("at"), 0.45)
    move = float(data.get("move_s", 0.9 if abs(p1 - p0) > 30 else 0.6))
    if kind == "battery":
        body = (f'<div class="dev meter battery"><div class="shell"><div class="fill"></div>'
                f'<span class="num"></span></div><div class="nub"></div></div>')
        fill = (f"  .fill {{ width: {p0:.0f}%; background: {battery_colour(p0)};"
                f" animation: fill {move:.2f}s {EASE} {t:.2f}s forwards; }}\n"
                f"  @keyframes fill {{ to {{ width: {p1:.0f}%; background: {battery_colour(p1)}; }} }}\n")
    else:
        icon = {"volume": "volume", "brightness": "sun", "sound": "volume"}.get(kind)
        tile = f'<div class="tile">{svg(icon)}</div>' if icon else ""
        body = (f'<div class="dev meter bar">{tile}<div class="track"><div class="fill"></div></div>'
                f'<span class="num"></span></div>')
        fill = (f"  .fill {{ width: {p0:.0f}%; animation: fill {move:.2f}s {EASE} {t:.2f}s forwards; }}\n"
                f"  @keyframes fill {{ to {{ width: {p1:.0f}%; }} }}\n")
    # The number counts with the bar (an animated integer custom property drives a CSS counter).
    count = ("  @property --n { syntax: '<integer>'; inherits: false; initial-value: 0; }\n"
             f"  .num {{ --n: {p0:.0f}; counter-reset: n var(--n); animation: count {move:.2f}s {EASE} {t:.2f}s forwards; }}\n"
             "  .num::after { content: counter(n) '%'; }\n"
             f"  @keyframes count {{ to {{ --n: {p1:.0f}; }} }}\n")
    return {"BODY_HTML": body, "DEVICE_CSS": _frame_css(total) + fill + count}


# --- toggles: tiles that switch on or off on their word -------------------------------------------------------------

def toggles(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    items = data.get("items") or []
    if not items:
        raise ValueError("toggles needs data.items: [{icon, to: on|off, at}]")
    tiles, css = [], [_frame_css(total)]
    for k, it in enumerate(items):
        to_off = str(it.get("to", "off")).lower() == "off"
        t = at(it.get("at"), 0.5 + 0.35 * k)
        state0, state1 = ("on", "off") if to_off else ("off", "on")
        tiles.append(f'<div class="tl t{k} {state0}"><div class="face">{svg(it.get("icon", "wifi"))}'
                     f'<i class="slash"></i></div><b class="badge"><span class="b0">{state0.upper()}</span>'
                     f'<span class="b1">{state1.upper()}</span></b></div>')
        if to_off:
            css.append(f"  .t{k} .slash {{ animation: slash .28s {EASE} {t:.2f}s forwards; }}\n"
                       f"  .t{k} .face .ic {{ animation: dim .3s ease-out {t:.2f}s forwards; }}\n")
        else:
            css.append(f"  .t{k} .slash {{ transform: rotate(-45deg) scaleX(1); animation: unslash .28s {EASE} {t:.2f}s forwards; }}\n"
                       f"  .t{k} .face .ic {{ opacity: .55; animation: lit .3s ease-out {t:.2f}s forwards; }}\n")
        css.append(f"  .t{k} .b0 {{ animation: gone .16s ease-in {t:.2f}s forwards; }}\n"
                   f"  .t{k} .b1 {{ animation: come .2s {EASE} {t + 0.1:.2f}s forwards; }}\n"
                   f"  .t{k} .badge {{ animation: {'badge-off' if to_off else 'badge-on'} .2s ease-out {t:.2f}s forwards; }}\n")
    return {"BODY_HTML": f'<div class="dev row">{"".join(tiles)}</div>', "DEVICE_CSS": "".join(css)}


# --- tap: action buttons (like, save, share, follow bell) pressed on their word, a cursor doing it ------------------

def tap(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    items = data.get("items") or []
    if not items:
        raise ValueError("tap needs data.items: [{icon, label, at}]")
    gap = 250
    x0 = 500 - gap * (len(items) - 1) / 2
    btns, css = [], [_frame_css(total)]
    stops = []
    for k, it in enumerate(items):
        t = at(it.get("at"), 0.6 + 0.5 * k)
        label = it.get("label", "")
        btns.append(f'<div class="bt b{k}" style="left:{x0 + gap * k - 80:.0f}px"><div class="disc">'
                    f'{svg(it.get("icon", "heart"))}<i class="ring"></i></div><span>{esc(label)}</span></div>')
        css.append(f"  .b{k} .disc {{ animation: press .34s {EASE} {t:.2f}s forwards; }}\n"
                   f"  .b{k} .ring {{ animation: ring .5s ease-out {t:.2f}s forwards; }}\n")
        if str(it.get("icon", "heart")).lower() in ("heart", "like", "bookmark", "save", "bell", "notification"):
            css.append(f"  .b{k} .ic {{ animation: fillic .2s ease-out {t + 0.1:.2f}s forwards; }}\n")   # a liked heart fills
        stops.append((t, x0 + gap * k + 30, 128))
    cursor = ""
    if data.get("cursor", True) and stops:
        cursor = f'<div class="cur">{svg("cursor")}</div>'
        frames = [f"0% {{ transform: translate({stops[0][1] + 260:.0f}px, 330px); opacity: 0; }}"]
        first = max(stops[0][0] - 0.45, 0.05)
        frames.append(f"{_pct(first - 0.05, total)} {{ transform: translate({stops[0][1] + 260:.0f}px, 330px); opacity: 0; }}")
        frames.append(f"{_pct(first + 0.05, total)} {{ opacity: 1; }}")
        for t, x, y in stops:
            frames.append(f"{_pct(max(t - 0.06, 0), total)} {{ transform: translate({x:.0f}px, {y}px) scale(1); opacity: 1; }}")
            frames.append(f"{_pct(t + 0.05, total)} {{ transform: translate({x:.0f}px, {y}px) scale(.82); opacity: 1; }}")
            frames.append(f"{_pct(t + 0.16, total)} {{ transform: translate({x:.0f}px, {y}px) scale(1); opacity: 1; }}")
        css.append(f"  .cur {{ animation: cur {total:.2f}s linear forwards; }}\n"
                   f"  @keyframes cur {{ {' '.join(frames)} 100% {{ transform: translate({stops[-1][1]:.0f}px, {stops[-1][2]}px); opacity: 1; }} }}\n")
    return {"BODY_HTML": f'<div class="dev pad">{"".join(btns)}{cursor}</div>', "DEVICE_CSS": "".join(css)}


# --- checklist: the recap, one item ticked on each word -------------------------------------------------------------

def checklist(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    items = data.get("items") or []
    if not items:
        raise ValueError("checklist needs data.items: [{text, at}]")
    rows, css = [], []
    for k, it in enumerate(items):
        t = at(it.get("at"), 0.3 + 0.55 * k)
        rows.append(f'<div class="it i{k}"><b class="tick">{svg("check")}</b><span>{esc(it.get("text", ""))}</span></div>')
        css.append(f"  .i{k} {{ animation: item-in .4s {EASE} {t:.2f}s forwards; }}\n"
                   f"  .i{k} .tick {{ animation: tick .3s ease-out {t + 0.22:.2f}s forwards; }}\n"
                   f"  .i{k} .tick path {{ animation: draw .3s ease-out {t + 0.28:.2f}s forwards; }}\n")
    css.append(f"  .list {{ animation: dev-out {LEAVE_S}s ease-in {_leave(total):.2f}s forwards; }}\n"
               "  @keyframes dev-out { to { opacity: 0; transform: translateY(-14px); } }\n")
    return {"BODY_HTML": f'<div class="list">{"".join(rows)}</div>', "DEVICE_CSS": "".join(css)}


# --- profile: a follow pill that a cursor taps on the ask ------------------------------------------------------------

def initials(handle: str) -> str:
    name = re.sub(r"[^A-Za-z0-9 ]", " ", handle).strip()
    parts = re.findall(r"[A-Z][a-z]*|[a-z]+|\d+", name) or [name or "?"]
    return (parts[0][0] + (parts[1][0] if len(parts) > 1 else "")).upper()


def profile(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    handle = str(data.get("handle") or "").strip()
    if not handle:
        raise ValueError("profile needs data.handle (or brief handle)")
    handle = handle if handle.startswith("@") else "@" + handle
    t = at(data.get("at"), min(1.1, total * 0.5))
    body = (f'<div class="dev pill"><b class="av">{esc(data.get("initials") or initials(handle[1:]))}</b>'
            f'<span class="h">{esc(handle)}</span><span class="btn"><span class="f0">{esc(data.get("follow", "Follow"))}</span>'
            f'<span class="f1">{esc(data.get("following", "Following"))} {svg("check")}</span></span>'
            f'<div class="cur">{svg("cursor")}</div></div>')
    css = (_frame_css(total)
           + f"  .btn {{ animation: btn .25s ease-out {t:.2f}s forwards; }}\n"
             f"  .f0 {{ animation: gone .12s ease-in {t:.2f}s forwards; }}\n"
             f"  .f1 {{ animation: come .25s {EASE} {t + 0.08:.2f}s forwards; }}\n"
             f"  .cur {{ animation: cur-in .5s {EASE} {max(t - 0.55, 0.15):.2f}s forwards, cur-tap .22s ease-in-out {t - 0.04:.2f}s 1,"
             f" cur-out .3s ease-in {t + 0.45:.2f}s forwards; }}\n")
    return {"BODY_HTML": body, "DEVICE_CSS": css}


# --- word swap: a small lead and one big word that changes on each spoken name ---------------------------------------

def word_swap(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    words = data.get("words") or []
    if not words:
        raise ValueError("word-swap needs data.words: [{text, at}]")
    longest = max(len(str(w.get("text", ""))) for w in words)
    size = min(190, int(900 / (0.72 * max(longest, 1))))          # caps in the display face run ~0.72 em
    times = [at(w.get("at"), 0.15 + 0.6 * k) for k, w in enumerate(words)]
    spans, css = [], []
    for k, (w, t) in enumerate(zip(words, times)):
        end = times[k + 1] if k + 1 < len(times) else None
        spans.append(f'<span class="wd w{k}">{esc(str(w.get("text", "")).upper())}</span>')
        anim = f"wd-in .32s {EASE} {t:.2f}s forwards"
        if end is not None:
            anim += f", wd-out .22s ease-in {max(end - 0.04, t + 0.2):.2f}s forwards"
        css.append(f"  .w{k} {{ animation: {anim}; }}\n")
    lead = data.get("lead", "")
    body = (f'<div class="dev swap"><span class="lead">{esc(lead)}</span>'
            f'<div class="stage" style="font-size:{size}px">{"".join(spans)}</div></div>')
    return {"BODY_HTML": body, "DEVICE_CSS": _frame_css(total) + "".join(css)}


# --- title header: the promise ("3 SETTINGS") held above the head ----------------------------------------------------

def title_header(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    text = str(data.get("text") or "").strip()
    if not text:
        raise ValueError("title-header needs data.text (or --text)")
    m = re.match(r"^\s*(\d+)\s*(.*)$", text)
    num, rest = (m.group(1), m.group(2)) if m else ("", text)
    size = min(150, int(860 / (0.7 * max(len(rest) + (len(num) * 1.3 if num else 0), 1))))
    body = (f'<div class="dev head" style="font-size:{size}px">'
            + (f'<span class="num">{esc(num)}</span>' if num else "")
            + f'<span class="word">{esc(rest.upper())}</span></div>')
    return {"BODY_HTML": body, "DEVICE_CSS": _frame_css(total)}


# --- chapter card: speaker blurred behind, a lead word, a big numeral, progress pills, a spaced label ----------------

def chapter_card(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    n = int(data.get("number", 1))
    of = int(data.get("total", max(n, 1)))
    pills = "".join(f'<i class="{"on" if k + 1 == n else ""}">{k + 1:02d}</i>' for k in range(of))
    body = (f'<div class="bg"><video src="pip.mp4" muted playsinline class="clip" data-start="0" '
            f'data-duration="{total:g}" data-track-index="1"></video></div>'
            f'<div class="mark"><span class="lead">{esc(data.get("lead", "Step"))}</span>'
            f'<span class="big">{n:02d}</span></div><div class="pills">{pills}</div>'
            f'<div class="label">{esc(str(data.get("label", "")).upper())}</div>')
    back = max(total - 0.38, 0.6)
    css = (f"  .bg video {{ animation: blur-in .42s {EASE} 0s forwards, blur-out .36s ease-in {back:.2f}s forwards; }}\n"
           f"  .mark, .pills, .label {{ animation: up .45s {EASE} .12s forwards, fade-out .26s ease-in {back:.2f}s forwards; }}\n"
           f"  .pills {{ animation-delay: .22s, {back:.2f}s; }} .label {{ animation-delay: .3s, {back:.2f}s; }}\n")
    return {"BODY_HTML": body, "DEVICE_CSS": css, "NEEDS_CLIP": True}


# --- ui steps: a themed card with a UI panel; a cursor performs each spoken step -------------------------------------

ROW_ICONS = [("credit", "card"), ("card", "card"), ("debit", "card"), ("bank", "bank"), ("wallet", "wallet"),
             ("pay", "rupee"), ("money", "rupee"), ("fee", "rupee"), ("amount", "rupee"), ("transfer", "rupee"),
             ("tuition", "school"), ("school", "school"), ("rent", "home"), ("home", "home"), ("bill", "bill"),
             ("receipt", "bill"), ("offer", "gift"), ("reward", "gift"), ("coupon", "gift"),
             ("wi-fi", "wifi"), ("wifi", "wifi"), ("bluetooth", "bluetooth"), ("display", "display"),
             ("sound", "volume"), ("audio", "volume"), ("volume", "volume"), ("battery", "battery"),
             ("accessib", "accessibility"), ("notif", "bell"), ("privacy", "lock"), ("security", "lock"),
             ("location", "location"), ("light", "sun"), ("bright", "sun"), ("hearing", "volume"),
             ("camera", "camera"), ("mic", "mic"), ("message", "message"), ("do not disturb", "moon"),
             ("focus", "moon"), ("airplane", "airplane"), ("flight", "airplane")]
# System-settings tile colours: a UI mock-up reads as a phone because its tiles look like a phone's.
TILE_COLOURS = ["#2F7CF6", "#2563EB", "#F59E0B", "#EC4899", "#22C55E", "#6366F1", "#EF4444", "#14B8A6", "#8B5CF6"]
PANEL_TOP, HEAD_H, ROW_H, PANEL_X, PANEL_W = 540, 210, 104, 150, 780


def row_icon(label: str) -> str:
    low = label.lower()
    return next((ic for key, ic in ROW_ICONS if key in low), "settings")


def ui_steps(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    screens = data.get("screens") or []
    steps = data.get("steps") or []
    if not screens:
        raise ValueError("ui-steps needs data.screens: [{title, search, rows: [label | {label, toggle}]}]")
    # When each screen shows: screen 0 from the start, others from the step that opens them.
    starts = {0: 0.0}
    resolved = []
    for k, st in enumerate(steps):
        t = at(st.get("at"), 0.6 + 0.8 * k)
        resolved.append((t, st))
        if "open" in st:
            # A tap opens after the press lands; a search shows its results once the typing is done.
            typing = 0.07 * max(len(str(st.get("text", ""))), 1) + 0.12
            starts[int(st["open"])] = t + (0.32 if st.get("do") in ("tap", "toggle") else typing)
    order = sorted(starts.items(), key=lambda kv: kv[1])

    def screen_at(t: float, st: dict) -> int:
        return int(st.get("screen", max((s for s, ts in order if ts <= t + 1e-6), default=0)))

    # What gets typed into each screen's search field (the step's text, else the screen's own query).
    type_text = {screen_at(t, st): str(st.get("text", "")) for t, st in resolved if st.get("do") == "type"}
    html_screens, css = [], []
    for si, sc in enumerate(screens):
        rows = [r if isinstance(r, dict) else {"label": r} for r in sc.get("rows") or []]
        search = sc.get("search")
        top_rows = HEAD_H + (78 if search is not None else 0)
        row_html = []
        for ri, r in enumerate(rows):
            colour = TILE_COLOURS[(sum(map(ord, r["label"])) + ri) % len(TILE_COLOURS)]
            sw = '<i class="sw"><b></b></i>' if "toggle" in r else '<i class="chev">›</i>'
            row_html.append(f'<div class="r s{si}r{ri}{" on" if r.get("toggle") is True else ""}" style="top:{top_rows + ri * ROW_H}px">'
                            f'<b class="tile" style="background:{colour}">{svg(r.get("icon") or row_icon(r["label"]))}</b>'
                            f'<span>{esc(r["label"])}</span>{sw}</div>')
        field = ""
        if search is not None:
            field = (f'<div class="search">{svg("search")}<span class="ph">{esc(sc.get("placeholder", "Search settings"))}</span>'
                     f'<span class="typed" data-s="{si}">{esc(type_text.get(si, search))}</span></div>')
        dots = '<div class="dots"><i></i><i></i><i></i></div>'
        html_screens.append(f'<div class="scr scr{si}" style="height:{top_rows + max(len(rows), 3) * ROW_H + 40}px">{dots}'
                            f'<h3>{esc(sc.get("title", ""))}</h3>{field}{"".join(row_html)}</div>')
        t_on = starts.get(si)
        if t_on is None:
            css.append(f"  .scr{si} {{ display: none; }}\n")
            continue
        nxt = [t for s, t in order if t > t_on]
        anim = f"scr-in .3s {EASE} {t_on:.2f}s forwards" if si else ""
        if nxt:
            anim += (", " if anim else "") + f"scr-out .2s ease-in {nxt[0]:.2f}s forwards"
        css.append(f"  .scr{si} {{ {'opacity: 0; ' if si else ''}animation: {anim or 'none'}; }}\n")
    # Steps: typing, row taps (highlight), toggles (knob across, track in the theme); the cursor visits each target.
    stops, typed_screens = [], set()
    for t, st in resolved:
        do = st.get("do")
        si = screen_at(t, st)
        sc = screens[si] if si < len(screens) else screens[0]
        rows = [r if isinstance(r, dict) else {"label": r} for r in sc.get("rows") or []]
        top_rows = HEAD_H + (78 if sc.get("search") is not None else 0)
        if do == "type":
            text = str(st.get("text", sc.get("search") or ""))
            n = max(len(text), 1)
            css.append(f"  .scr{si} .typed {{ max-width: 0; animation: type{si} {0.07 * n:.2f}s steps({n}) {t:.2f}s forwards; }}\n"
                       f"  @keyframes type{si} {{ to {{ max-width: {n * 0.62 + 0.2:.2f}em; }} }}\n"
                       f"  .scr{si} .ph {{ animation: gone .1s linear {t:.2f}s forwards; }}\n")
            typed_screens.add(si)
            stops.append((t - 0.1, PANEL_X + 120, PANEL_TOP + HEAD_H + 30))
            continue
        label = str(st.get("row", ""))
        ri = next((i for i, r in enumerate(rows) if r["label"].lower() == label.lower()), None)
        if ri is None:
            raise ValueError(f"ui-steps: step row {label!r} is not on screen {si} ({[r['label'] for r in rows]})")
        y = PANEL_TOP + top_rows + ri * ROW_H + 46          # the row's visual centre (92 px tall)
        if do == "toggle":
            css.append(f"  .s{si}r{ri} .sw {{ animation: sw-on .26s {EASE} {t:.2f}s forwards; }}\n"
                       f"  .s{si}r{ri} .sw b {{ animation: knob .26s {EASE} {t:.2f}s forwards; }}\n"
                       f"  .s{si}r{ri} {{ animation: hl .3s ease-out {t:.2f}s forwards; }}\n")
            stops.append((t, PANEL_X + PANEL_W - 70, y))
        else:
            css.append(f"  .s{si}r{ri} {{ animation: hl .25s ease-out {t:.2f}s forwards; }}\n")
            stops.append((t, PANEL_X + PANEL_W - 150, y))     # tap in the open space before the chevron: the label stays readable (frame review)
    if stops:
        frames = [f"0% {{ transform: translate(900px, 1700px); opacity: 0; }}"]
        first = max(stops[0][0] - 0.5, 0.05)
        frames.append(f"{_pct(first, total)} {{ transform: translate(900px, 1700px); opacity: 0; }}")
        for t, x, y in stops:
            frames.append(f"{_pct(max(t - 0.07, 0), total)} {{ transform: translate({x:.0f}px, {y:.0f}px) scale(1); opacity: 1; }}")
            frames.append(f"{_pct(t + 0.04, total)} {{ transform: translate({x:.0f}px, {y:.0f}px) scale(.82); opacity: 1; }}")
            frames.append(f"{_pct(t + 0.16, total)} {{ transform: translate({x:.0f}px, {y:.0f}px) scale(1); opacity: 1; }}")
        css.append(f"  .cur {{ animation: cur {total:.2f}s linear forwards; }}\n"
                   f"  @keyframes cur {{ {' '.join(frames)} 100% {{ transform: translate({stops[-1][1]:.0f}px, {stops[-1][2]:.0f}px); opacity: 1; }} }}\n")
    for si, sc in enumerate(screens):
        # A screen that arrives already searched (no typing step) shows the query, not the placeholder.
        if sc.get("search") and si not in typed_screens:
            css.append(f"  .scr{si} .ph {{ display: none; }}\n")
    label = data.get("label", "")
    crumb = f'<div class="crumb">{esc(str(label).upper())}</div>' if label else ""
    body = (f'{crumb}<div class="panel" style="top:{PANEL_TOP}px">{"".join(html_screens)}</div>'
            f'<div class="cur">{svg("cursor")}</div>')
    back = max(total - 0.3, 0.5)
    css.append(f"  .panel {{ animation: panel-in .45s {EASE} .05s forwards, panel-out .28s ease-in {back:.2f}s forwards; }}\n")
    return {"BODY_HTML": body, "DEVICE_CSS": "".join(css)}


def handle_mark(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    handle = str(data.get("handle") or "").strip()
    if not handle:
        raise ValueError("handle-mark needs data.handle (or brief handle)")
    handle = handle if handle.startswith("@") else "@" + handle
    return {"BODY_HTML": f'<div class="mark">{esc(handle)}</div>', "DEVICE_CSS": ""}


# --- kinetic text: one parameterised template for 8 core kinetic typography effects ----------------------------------

KINETIC_EFFECTS = (
    "fade-up",
    "blur-in",
    "tracking-expand",
    "split-reveal",
    "marker-highlight",
    "word-stagger",
    "number-count-up",
    "typewriter",
)
LATIN_ONLY_EFFECTS = ("tracking-expand", "typewriter")
TELUGU_RE = re.compile(r"[\u0C00-\u0C7F]")


def _fit_text_px(text: str, base_max: int = 86, base_min: int = 44, width: int = 860) -> int:
    longest_line = max((len(line) for line in text.splitlines() if line.strip()), default=len(text))
    return max(base_min, min(base_max, int(width / (0.62 * max(longest_line, 1)))))


def _highlight_phrase(text: str, emph: str | None, cls: str, latin_only: bool) -> str:
    if not emph:
        return esc(text)
    tokens = text.split()
    out = []
    target = emph.strip(".,!?").lower()
    matched = False
    for tok in tokens:
        if tok.strip(".,!?").lower() == target:
            matched = True
            extra = " serif" if (latin_only and not TELUGU_RE.search(tok) and cls == "emph") else ""
            out.append(f'<span class="{cls}{extra}">{esc(tok)}</span>')
        else:
            out.append(esc(tok))
    if not matched and tokens:
        return f'<span class="{cls}">{esc(text)}</span>'
    return " ".join(out)


def kinetic_text(data: dict, at: Resolver, total: float, theme: dict) -> dict:
    effect = str(data.get("effect") or "fade-up").strip().lower()
    if effect not in KINETIC_EFFECTS:
        raise ValueError(f"kinetic-text: unknown effect {effect!r} (have: {', '.join(KINETIC_EFFECTS)})")
    text = str(data.get("text") or "").strip()
    words = data.get("words") or []
    if not text and words:
        text = " ".join(str(w.get("text", "")).strip() for w in words if str(w.get("text", "")).strip())
    if not text and effect != "number-count-up":
        raise ValueError(f"kinetic-text ({effect}) needs data.text (or data.words)")
    if effect in LATIN_ONLY_EFFECTS and TELUGU_RE.search(text):
        raise ValueError(
            f"kinetic-text {effect!r} modifies character spacing/splitting and requires Latin-only text; "
            "use fade-up, blur-in, split-reveal, marker-highlight, word-stagger or number-count-up for Telugu"
        )

    emph = str(data.get("emph") or "").strip() or None
    t0 = at(data.get("at"), 0.14) if "at" in data else 0.12
    out_at = _leave(total)
    out_css = f"  .kt {{ animation: kt-out {LEAVE_S}s ease-in {out_at:.2f}s forwards; }}\n"
    size = int(data.get("size_px") or _fit_text_px(text or "100%"))

    if effect in ("fade-up", "blur-in"):
        inner = _highlight_phrase(text, emph, "emph", not TELUGU_RE.search(text))
        body = f'<div class="kt kt-{effect}"><div class="block line" style="font-size:{size}px">{inner}</div></div>'
        css = out_css + f"  .kt-{effect} .block {{ animation: kt-{effect} .46s {EASE} {t0:.2f}s forwards; }}\n"
        return {"BODY_HTML": body, "DEVICE_CSS": css}

    if effect == "tracking-expand":
        size = int(data.get("size_px") or _fit_text_px(text, base_max=76, width=780))
        body = f'<div class="kt kt-tracking-expand"><div class="block line" style="font-size:{size}px">{esc(text)}</div></div>'
        css = out_css + f"  .kt-tracking-expand .line {{ animation: kt-track .62s {EASE} {t0:.2f}s forwards; }}\n"
        return {"BODY_HTML": body, "DEVICE_CSS": css}

    if effect == "split-reveal":
        vert = str(data.get("direction", "horizontal")).lower() == "vertical"
        inner = _highlight_phrase(text, emph, "emph", not TELUGU_RE.search(text))
        cls = "kt kt-split-reveal vert" if vert else "kt kt-split-reveal"
        body = f'<div class="{cls}"><div class="block line" style="font-size:{size}px">{inner}</div></div>'
        css = out_css + f"  .kt-split-reveal .block {{ animation: kt-split .48s {EASE} {t0:.2f}s forwards; }}\n"
        return {"BODY_HTML": body, "DEVICE_CSS": css}

    if effect == "marker-highlight":
        sweep_at = at(data.get("at"), min(0.32, out_at - 0.2))
        inner = _highlight_phrase(text, emph or text, "hl", False)
        body = (f'<div class="kt kt-marker-highlight">'
                f'<div class="block line" style="font-size:{size}px; opacity:0; transform:translateY(14px)">{inner}</div></div>')
        css = (out_css
               + f"  .kt-marker-highlight .block {{ animation: kt-fade-up .34s {EASE} 0.06s forwards; }}\n"
               + f"  .kt-marker-highlight .hl {{ animation: kt-mark-ink .22s ease-out {sweep_at + 0.08:.2f}s forwards; }}\n"
               + f"  .kt-marker-highlight .hl::before {{ animation: kt-mark .42s {EASE} {sweep_at:.2f}s forwards; }}\n")
        return {"BODY_HTML": body, "DEVICE_CSS": css}

    if effect == "word-stagger":
        items = words if words else [{"text": w} for w in text.split()]
        stagger = float(data.get("stagger_s", 0.11))
        spans, css_items = [], []
        for k, it in enumerate(items):
            w_txt = str(it.get("text", "")).strip()
            wt = at(it.get("at"), 0.12 + k * stagger) if "at" in it else round(min(t0 + k * stagger, max(out_at - 0.25, 0.15)), 3)
            is_emph = bool(emph and w_txt.strip(".,!?").lower() == emph.lower())
            extra = " emph serif" if (is_emph and not TELUGU_RE.search(w_txt)) else (" emph" if is_emph else "")
            spans.append(f'<span class="wd w{k}{extra}">{esc(w_txt)}</span>')
            css_items.append(f"  .w{k} {{ animation: kt-wd .36s {EASE} {wt:.2f}s forwards; }}\n")
        body = f'<div class="kt kt-word-stagger"><div class="line" style="font-size:{size}px">{"".join(spans)}</div></div>'
        return {"BODY_HTML": body, "DEVICE_CSS": out_css + "".join(css_items)}

    if effect == "number-count-up":
        m = re.search(r"(-?\d+)", text)
        n0 = int(data.get("from", 0))
        n1 = int(data.get("to", int(m.group(1)) if m else 100))
        prefix = str(data.get("prefix", text[:m.start()] if m and "to" not in data else ""))
        suffix = str(data.get("suffix", text[m.end():] if m and "to" not in data else ""))
        label = str(data.get("label") or "").strip()
        if not label and suffix and len(suffix.strip()) > 3:
            # e.g. "1550+ creators" -> suffix "+" and label "creators"
            sm = re.match(r"^([^\w\s]{1,3}|[kKmMbBxX%]+)?\s*(.*)$", suffix)
            if sm and sm.group(2):
                suffix, label = (sm.group(1) or ""), sm.group(2).strip()
        move = float(data.get("move_s", min(max(total * 0.55, 0.55), 1.35)))
        num_px = int(data.get("size_px") or 124)
        sub_html = f'<div class="sub">{esc(label)}</div>' if label else ""
        body = (f'<div class="kt kt-number-count-up">'
                f'<div class="numline" style="font-size:{num_px}px">{esc(prefix)}<span class="cnt"></span>{esc(suffix)}</div>'
                f'{sub_html}</div>')
        css = (out_css
               + f"  .cnt {{ --n: {n0}; animation: kt-count {move:.2f}s {EASE} {t0:.2f}s forwards; }}\n"
               + f"  @keyframes kt-count {{ to {{ --n: {n1}; }} }}\n"
               + (f"  .sub {{ animation: kt-fade-up .38s {EASE} {t0 + 0.08:.2f}s forwards; }}\n" if label else ""))
        return {"BODY_HTML": body, "DEVICE_CSS": css}

    # typewriter (Latin only)
    span_budget = max(out_at - t0 - 0.18, 0.35)
    n_chars = max(sum(len(w) for w in text.split()), 1)
    step = min(float(data.get("step_s", 0.045)), span_budget / n_chars)
    idx = 0
    word_html, css_chars = [], []
    for wd in text.split():
        chs = []
        for ch in wd:
            chs.append(f'<span class="ch c{idx}">{esc(ch)}</span>')
            css_chars.append(f"  .c{idx} {{ animation: kt-ch .04s linear {t0 + idx * step:.3f}s forwards; }}\n")
            idx += 1
        word_html.append(f'<span class="tw-wd">{"".join(chs)}</span>')
    body = (f'<div class="kt kt-typewriter">'
            f'<div class="line" style="font-size:{size}px">{"".join(word_html)}<span class="caret"></span></div></div>')
    css = out_css + "  .caret { animation: kt-blink .65s steps(1) infinite; }\n" + "".join(css_chars)
    return {"BODY_HTML": body, "DEVICE_CSS": css}


BUILDERS: dict[str, Callable[..., dict]] = {
    "meter": meter, "toggles": toggles, "tap": tap, "checklist": checklist, "profile": profile,
    "word-swap": word_swap, "title-header": title_header, "chapter-card": chapter_card, "ui-steps": ui_steps,
    "handle-mark": handle_mark, "kinetic-text": kinetic_text,
}


def word_refs(data: Any) -> list[str]:
    """Every word ID the data refers to (in `at` fields), so they can be resolved in one pass."""
    out = []
    if isinstance(data, dict):
        for k, v in data.items():
            if k == "at" and isinstance(v, str) and re.fullmatch(r"w_\d+", v):
                out.append(v)
            else:
                out += word_refs(v)
    elif isinstance(data, list):
        for v in data:
            out += word_refs(v)
    return out


def make_resolver(offsets: dict[str, float], total: float) -> Resolver:
    """`at` -> seconds from the insert's start: a word ID (its start), a number (seconds), or the default.
    Clamped so a move never happens before the entrance settles or after the exit begins."""
    lo, hi = 0.12, max(_leave(total) - 0.1, 0.2)

    def at(value: Any, default: float) -> float:
        if isinstance(value, str):
            if value not in offsets:
                raise ValueError(f"{value} is not a kept word inside this insert's window")
            t = offsets[value]
        elif isinstance(value, (int, float)):
            t = float(value)
        else:
            t = default
        return round(min(max(t, lo), hi), 3)

    return at
