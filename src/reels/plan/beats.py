"""`reels beats <slug>`: the Visual Beat Script, one picture for every idea the speaker explains.

Creator, 2026-12-10: a 50 s tutorial came out with two graphics, because the pipeline only pruned techniques and
never asked "what should the viewer SEE while this is said?". This stage asks it for every 4-6 s of kept speech.

How it works (language-agnostic: English, Telugu script with English loanwords recovered, Tenglish):
1. The kept words, as the viewer reads them (word_overrides, glossary, loanwords to English), on the output clock.
2. Windows of 4-6 s, cut at segment ends and pauses, so a beat never starts mid-phrase.
3. Each window is read for what it shows, by cue families scored on the words: a code or app name to type
   (code_or_search_pill), two numbers (stat_split_card), an old way and a better one (comparison_strike), money or
   data moving between things (flow_diagram), taps on a screen (ui_mockup), a numbered step (step_checklist).
4. Story rules decide which windows get a beat: the hook and the call to action stay on the face (a slow push on
   the hook); one focal graphic at a time; 6-10 beats per 45-60 s (density scales with length); adjacent screen
   steps merge into one continuous demo (up to 9 s); every bridge back to the face is a talking-head moment where
   the captions return (captions.display "hybrid").
5. Each beat carries a proposed template, data with word IDs for timing, a surface, a transition and a reason.

It never writes the plan. Claude reviews beats.md, fixes the data (exact labels, the real code), and adds the chosen
beats to edit_plan.json `inserts`; the creator approves. Anything the words do not settle (a code spelled as letter
names, a placeholder label) is listed under "needs confirmation".
"""
from __future__ import annotations

import re

from reels.render.beats_html import PRIMITIVES

WINDOW_S = (4.0, 6.0)
CARD_MAX_S = 9.0              # same limit as a docked-caption card (plan/inserts.CARD_DOCK_MAX_S)
HOOK_S = 3.0
MAX_RUN = 2                   # graphics in a row before the face checks in (creator, 2026-12-10: 3 felt like slides)
MAX_RUN_HARD = 3              # a longer run gives a whole window back to the face (a bridge with captions)
CHECK_IN_S = 1.5              # a face check-in: the next graphic waits this long on the face
MIN_BEAT_S = 2.5              # a graphic shorter than this after its check-in is not worth the entry

# Cue families. Each entry is matched against the reader-facing tokens (lower case, English recovered).
UI_VERBS = {"click", "tap", "select", "enter", "open", "type", "choose", "press", "install", "download", "login",
            "sign", "scroll", "option", "button", "settings", "menu", "search", "pay", "submit", "fill", "add",
            "details", "proceed", "confirm"}
FIELD_NOUNS = {"amount", "details", "account", "name", "number", "code", "pin", "otp", "upi", "ifsc", "phone", "email",
               "password", "address", "coupon"}
FILLER = {"the", "a", "an", "your", "here", "this", "and", "or", "to", "it", "in", "of"}
TYPE_VERBS = {"enter", "type", "fill"}          # a field filled in: shown being typed, never as a tap
ACTION_BUTTONS = {"pay": "Pay", "submit": "Submit", "proceed": "Proceed", "confirm": "Confirm", "send": "Send"}
ENTITIES = {"card": "card", "credit": "card", "debit": "card", "bank": "bank", "account": "bank", "wallet": "wallet",
            "app": "phone", "upi": "phone", "phone": "phone", "rent": "home", "tuition": "school", "school": "school",
            "bill": "bill", "money": "rupee", "cash": "rupee", "amount": "rupee", "store": "store"}
MOVE_WORDS = {"transfer", "send", "move", "pay", "deposit", "withdraw", "convert", "from", "to"}
BETTER_WORDS = {"zero", "free", "no", "without", "instead", "instant", "only", "save", "discount"}
COST_WORDS = {"fee", "fees", "charge", "charges", "cost", "interest", "convenience", "commission", "tax"}
STEP_WORDS = {"first", "next", "then", "after", "finally", "step", "second", "third", "last", "now"}
CODE_WORDS = {"code", "coupon", "promo", "referral", "voucher"}
CTA_WORDS = {"share", "follow", "comment", "subscribe", "save", "like", "link", "bio"}
HOOK_TOPIC = {"secret", "trick", "emergency", "problem", "mistake", "know"}

# English letter names as Telugu speakers write them: a spoken code ("హెచ్ఎస్") becomes letters ("HS").
LETTER_NAMES = {"ఏ": "A", "బీ": "B", "సీ": "C", "డీ": "D", "ఈ": "E", "ఎఫ్": "F", "జీ": "G", "హెచ్": "H", "ఐ": "I",
                "జే": "J", "కే": "K", "ఎల్": "L", "ఎమ్": "M", "ఎం": "M", "ఎన్": "N", "ఓ": "O", "పీ": "P", "క్యూ": "Q",
                "ఆర్": "R", "ఎస్": "S", "టీ": "T", "యూ": "U", "వీ": "V", "డబ్ల్యూ": "W", "ఎక్స్": "X", "వై": "Y",
                "జెడ్": "Z"}
# Cue words as Telugu speakers write them, inflected ("బ్యాంకుకోనికైనా" = "to any bank"): a prefix names the cue.
# Only used to READ the window; labels shown on screen still come from the words (or Claude fills them).
TE_CUES = {"బ్యాంక": "bank", "కార్డ": "card", "క్రెడిట": "credit", "వాలెట": "wallet", "వ్యాలెట": "wallet",
           "యాప": "app", "మనీ": "money", "మన్నీ": "money", "మన్షీ": "money", "ట్రాన్స్ఫర": "transfer",
           "అమౌంట": "amount", "అమ్మోన": "amount", "నెక్స్ట": "next", "నెక్ట": "next", "ఫస్ట": "first",
           "తర్వాత": "then", "తరువాత": "then", "ఇప్పుడు": "now", "ఎంట్రీ": "enter", "ఎంటర": "enter", "ఎంట్ర": "enter",
           "క్లిక": "click", "క్లీడ": "click", "సెలెక": "select", "సెలెట": "select", "ఓపెన": "open", "ఒప్పం": "open", "ఒప్పంద": "agreement",
           "డౌన": "download", "డిటైల": "details", "డీటైల": "details", "జీరో": "zero", "ఫ్రీ": "free",
           "ఫీ": "fee", "కోడ": "code", "డిస్కౌంట": "discount", "డిస్కోన": "discount", "షేర": "share",
           "షేడ": "share", "ఫాలో": "follow", "సబ్స్క్ర": "subscribe", "స్టోర": "store", "ప్లే": "play"}


def cue_of(token: str) -> str:
    """The cue a token stands for: itself when Latin, else the longest Telugu prefix in TE_CUES."""
    if not re.search(r"[\u0C00-\u0C7F]", token):
        return token
    hit = max((k for k in TE_CUES if token.startswith(k)), key=len, default=None)
    return TE_CUES[hit] if hit else token


CODE_RE = re.compile(r"^(?=.*\d)(?=.*[a-z])[a-z0-9]{3,12}$")


def spoken_letters(word: str) -> str | None:
    """'హెచ్ఎస్' -> 'HS' when the whole word is a run of English letter names (2+ letters), else None."""
    out, i = "", 0
    names = sorted(LETTER_NAMES, key=len, reverse=True)
    while i < len(word):
        hit = next((n for n in names if word.startswith(n, i)), None)
        if not hit:
            return None
        out, i = out + LETTER_NAMES[hit], i + len(hit)
    return out if len(out) >= 2 else None


def windows(kept: list, times: dict, seg_ends: set, gaps: dict) -> list[list]:
    """Groups of kept words, 4-6 s each, cut at a segment end or a pause where possible."""
    out, cur = [], []
    for k, w in enumerate(kept):
        cur.append(w)
        dur = times[cur[-1].id][1] - times[cur[0].id][0]
        nxt = kept[k + 1] if k + 1 < len(kept) else None
        boundary = w.id in seg_ends or gaps.get(w.id, 0) > 0.3
        if nxt is None or (dur >= WINDOW_S[0] and boundary) or dur >= WINDOW_S[1]:
            out.append(cur)
            cur = []
    if len(out) > 1 and times[out[-1][-1].id][1] - times[out[-1][0].id][0] < 1.5:
        tail = out.pop()                           # a sliver at the end joins the window before it
        out[-1] += tail
    return out


def read_window(toks: list[tuple[str, str, str]]) -> list[dict]:
    """Candidate beats for one window: [{primitive, score, data, cues, confirm}], best first.
    toks: (word_id, reader-facing token, raw text)."""
    shown = [t for _, t, _ in toks]
    words = [cue_of(t) for t in shown]
    ids = [i for i, _, _ in toks]
    latin = lambda j: 0 <= j < len(shown) and re.fullmatch(r"[a-z][a-z0-9 .-]{1,}", shown[j]) is not None
    cands = []

    # code or search pill: a code-shaped token, letter names, or "code"/"app" with a name beside it
    code, code_id, confirm = None, None, []
    for (wid, t, raw) in toks:
        if CODE_RE.match(t):
            code, code_id = t.upper(), wid
            break
        letters = spoken_letters(raw)
        if letters:
            code, code_id = letters, wid
            confirm.append(f"{wid} '{raw}' read as the letters {letters}: confirm the exact code (digits may follow)")
            break
    if code or any(t in CODE_WORDS for t in words):
        at = code_id or ids[next(i for i, t in enumerate(words) if t in CODE_WORDS)]
        if not code:
            confirm.append(f"{at}: a code is mentioned but not spelled in the words; fill data.text")
        cands.append({"primitive": "code_or_search_pill", "score": 3.0 if code else 2.0,
                      "data": {"text": code or "?", "kind": "code", "at": at},
                      "cues": [t for t in words if t in CODE_WORDS] or [code], "confirm": confirm})
    elif "app" in words and any(t in {"download", "install", "store", "playstore", "search"} for t in words):
        k = words.index("app")
        name = words[k - 1] if k and words[k - 1] not in {"the", "this", "a", "ఈ"} else "?"
        cands.append({"primitive": "code_or_search_pill", "score": 2.4,
                      "data": {"text": name.title() if name != "?" else "?", "kind": "app", "at": ids[k]},
                      "cues": ["app", "download"],
                      "confirm": [] if name != "?" else [f"{ids[k]}: which app? fill data.text"]})

    # stat split: two numbers worth showing
    nums = [(i, t) for i, t in enumerate(words) if re.fullmatch(r"\d{2,}%?", t)]
    if len(nums) >= 2:
        (a, va), (b, vb) = nums[0], nums[1]
        lab = lambda i: next((shown[j] for j in range(i + 1, min(i + 3, len(shown))) if not re.fullmatch(r"\d+%?", shown[j])), "")
        cands.append({"primitive": "stat_split_card", "score": 2.6,
                      "data": {"sides": [{"value": va, "label": lab(a), "at": ids[a]},
                                         {"value": vb, "label": lab(b), "at": ids[b]}], "focus": 1},
                      "cues": [va, vb], "confirm": []})

    # comparison strike: a better way against a cost ("zero convenience fee")
    better = [i for i, t in enumerate(words) if t in BETTER_WORDS]
    cost = [i for i, t in enumerate(words) if t in COST_WORDS]
    if better and cost and min(abs(b - c) for b in better for c in cost) <= 4:
        b = min(better, key=lambda i: min(abs(i - c) for c in cost))
        c = min(cost, key=lambda i: abs(i - b))
        phrase = " ".join(words[min(b, c):max(b, c) + 1])
        cands.append({"primitive": "comparison_strike", "score": 2.5,
                      "data": {"old": {"text": "?", "at": ids[max(0, b - 1)]},
                               "new": {"text": phrase.capitalize(), "at": ids[b]}},
                      "cues": [words[b], words[c]],
                      "confirm": [f"{ids[b]}: what is the old way being replaced (e.g. the usual fee)? fill data.old.text"]})

    # flow diagram: money or data moving between two or more things
    # Nodes are places money or data sits (card, app, bank, wallet); the money itself moves along the arrows.
    ents = []
    for i, t in enumerate(words):
        if t in ENTITIES and ENTITIES[t] != "rupee" and ENTITIES[t] not in [e[1] for e in ents]:
            pair = t == "credit" and i + 1 < len(words) and words[i + 1] == "card"
            ents.append((i, ENTITIES[t], "credit card" if pair else t))
    if len(ents) >= 2 and any(t in MOVE_WORDS for t in words):
        nodes = [{"label": (t if " " in t or not latin(i) else shown[i]).capitalize(), "icon": icon, "at": ids[i]}
                 for i, icon, t in ents[:3]]
        fd = {"nodes": nodes}
        # Money moving: a rupee token travels each arrow when money is said or a payment entity starts the flow, so a
        # transfer is shown happening, not only drawn as boxes (creator, 2026-12-14).
        if any(ENTITIES.get(t) == "rupee" for t in words) or {e[1] for e in ents} & {"card", "bank", "wallet"}:
            fd["payload"] = "rupee"
        cands.append({"primitive": "flow_diagram", "score": 2.2 + 0.2 * len(nodes),
                      "data": fd, "cues": [t for _, _, t in ents] + [t for t in words if t in MOVE_WORDS][:1],
                      "confirm": []})

    # ui mockup: taps on a screen
    ui = [i for i, t in enumerate(words) if t in UI_VERBS]
    if len(ui) >= 1:
        def target(i: int) -> str:          # the thing tapped: the nearest English noun before the verb
            return next((shown[j].title() for j in (i - 1, i - 2, i - 3) if latin(j) and words[j] not in UI_VERBS), "?")
        def field(i: int) -> str:
            """What is typed: a field noun next to "enter" (after it in English, before it in Telugu word order),
            else the nearest other English word that is not a step, verb or filler word."""
            order = (i + 1, i - 1, i + 2, i - 2, i - 3)
            noun = next((j for j in order if latin(j) and (words[j] in FIELD_NOUNS or words[j] in ENTITIES)), None)
            if noun is None:
                noun = next((j for j in order if latin(j) and words[j] not in UI_VERBS - {"details"}
                             and words[j] not in STEP_WORDS | FILLER), None)
            return shown[noun].title() if noun is not None else "?"
        taps = []
        for i in ui:
            if words[i] in TYPE_VERBS:
                taps.append({"row": field(i), "at": ids[i], "do": "type"})
            elif words[i] in ACTION_BUTTONS:
                taps.append({"row": ACTION_BUTTONS[words[i]], "at": ids[i], "do": "button"})
            else:
                taps.append({"row": target(i), "at": ids[i]})
        taps = taps[:5]
        domain = ("payment" if {ENTITIES.get(t) for t in words} & {"card", "bank", "rupee", "wallet"} or set(words) & {"pay", "transfer"}
                  else "settings" if set(words) & {"settings", "wifi", "bluetooth", "display", "accessibility"} else "app")
        cands.append({"primitive": "ui_mockup", "score": 1.6 + 0.4 * len(ui),
                      "data": {"rows": list(dict.fromkeys(t["row"] for t in taps if t["row"] != "?" and t.get("do") != "button")) or ["?"],
                               "taps": taps, "domain": domain},
                      "cues": [words[i] for i in ui], "confirm": []})

    # step checklist: a numbered step said aloud
    steps = [i for i, t in enumerate(words) if t in STEP_WORDS]
    if steps:
        cands.append({"primitive": "step_checklist", "score": 1.2,
                      "data": {"items": [{"text": " ".join(words[steps[0] + 1:steps[0] + 4]), "at": ids[steps[0]]}]},
                      "cues": [words[i] for i in steps], "confirm": []})
    return sorted(cands, key=lambda c: -c["score"])


def target_beats(total_s: float) -> tuple[int, int]:
    """How many beats a reel of this length carries: 6-10 per 45-60 s, scaled (about one per 6-8 s)."""
    return max(1, round(total_s / 8.0)), max(1, round(total_s / 6.0))


def script(words: list, segments: list, overrides: dict | None = None, glossary: tuple = (),
           story: dict | None = None) -> dict:
    """The beat script: {total_s, target, beats: [...], confirm: [...]}. Each beat: id, kind ("beat" | "bridge"),
    from_word, to_word, start, end, text, primitive, template, data, surface, transition, zoom, reason."""
    from reels.plan.inserts import output_times
    from reels.plan.story import node_at
    from reels.render.loanwords import to_english

    overrides = overrides or {}
    by_id = {w.id: w for w in words}
    kept = [by_id[wid] for s in segments for wid in s.word_ids if wid in by_id]
    if not kept:
        return {"total_s": 0.0, "target": [0, 0], "beats": [], "confirm": []}
    times = output_times(segments, words)
    total = sum(s.duration for s in segments)
    seg_ends = {s.word_ids[-1] for s in segments if s.word_ids}
    order = {w.id: i for i, w in enumerate(words)}
    if story:                                      # an idea ends where the story says, not where the clock does
        seg_ends |= {n["to_word"] for n in story.get("nodes", [])}
    gaps = {a.id: times[b.id][0] - times[a.id][1] for a, b in zip(kept, kept[1:])}

    def shown(w) -> str:
        return (overrides.get(w.id) or to_english(w.text, glossary) or w.text).strip(".,!?\"'")

    wins = windows(kept, times, seg_ends, gaps)
    rows = []
    for k, win in enumerate(wins):
        toks = []
        for w in win:
            for part in shown(w).lower().split() or [shown(w).lower()]:
                toks.append((w.id, part, w.text))
        start, end = times[win[0].id][0], times[win[-1].id][1]
        cands = read_window(toks)
        from reels.plan.beats import cue_of as _cue

        lower = {_cue(t) for _, t, _ in toks}
        role = ("hook" if start < HOOK_S else
                "cta" if k == len(wins) - 1 and lower & CTA_WORDS else "body")
        node = node_at(story, win[0].id, order)
        if node:                                   # the story's reading wins over the cue guess
            role = {"hook": "hook", "cta": "cta"}.get(node["role"], "body")
        rows.append({"win": win, "start": start, "end": end, "text": " ".join(shown(w) for w in win),
                     "cands": cands, "role": role, "lower": lower})

    lo, hi = target_beats(total)
    body = [r for r in rows if r["role"] == "body" and r["cands"]]
    body.sort(key=lambda r: -r["cands"][0]["score"])
    chosen = {id(r) for r in body[:hi]}
    # Give the viewer the face back: never more than MAX_RUN graphics in a row. The weakest beat of a long run
    # becomes a bridge (captions return), as long as the reel stays at its lower target.
    def runs() -> list[list]:
        out, cur = [], []
        for r in rows:
            if id(r) in chosen:
                cur.append(r)
            else:
                out, cur = out + ([cur] if cur else []), []
        return out + ([cur] if cur else [])

    while len(chosen) > lo:
        longest = max(runs(), key=len, default=[])
        if len(longest) <= MAX_RUN_HARD:
            break
        weakest = min(longest[1:-1], key=lambda x: x["cands"][0]["score"])
        chosen.discard(id(weakest))

    beats, confirm, prev_beat = [], [], False
    for k, r in enumerate(rows):
        bid = f"b{k + 1:02d}"
        base = {"id": bid, "from_word": r["win"][0].id, "to_word": r["win"][-1].id,
                "start": round(r["start"], 2), "end": round(r["end"], 2), "text": r["text"]}
        if id(r) in chosen:
            c = r["cands"][0]
            prim = c["primitive"]
            card = prim == "ui_mockup"
            beats.append({**base, "kind": "beat", "primitive": prim, "template": PRIMITIVES[prim], "data": c["data"],
                          "surface": "auto (glass_dark on most footage, clean_light in a light room)",
                          "transition": ("blur-through: speaker blurs under a dark scrim, panel slides up 180 ms"
                                         if card else "eased slide-up 180 ms with a soft pop; captions step aside"),
                          "zoom": "1.00 (the graphic carries the moment)",
                          "reason": f"says {', '.join(map(str, c['cues'][:3]))}: {prim.replace('_', ' ')} shows it",
                          "alternatives": [x["primitive"] for x in r["cands"][1:3]]})
            confirm += c["confirm"]
            prev_beat = True
            continue
        if r["role"] == "hook":
            zoom, why = "slow push 1.00 -> 1.12 across the line", "hook: the face sells the promise; a slow push adds intent"
        elif r["role"] == "cta":
            zoom, why = "1.00", "call to action: eye contact, captions on"
        elif prev_beat:
            zoom, why = "punch-in 1.18-1.22 on the first word", "back from a graphic: a clean punch marks the return"
        else:
            zoom, why = "1.00", "talking-head bridge: captions carry it"
        beats.append({**base, "kind": "bridge", "primitive": None, "template": None, "data": None, "surface": None,
                      "transition": "cut", "zoom": zoom, "reason": why})
        prev_beat = False

    # Adjacent screen steps become one continuous demo (one card, many taps), within the card limit.
    merged = []
    for b in beats:
        last = merged[-1] if merged else None
        if (last and b["kind"] == last["kind"] == "beat" and b["primitive"] == last["primitive"] == "ui_mockup"
                and b["end"] - last["start"] <= CARD_MAX_S):
            last["to_word"], last["end"], last["text"] = b["to_word"], b["end"], last["text"] + " / " + b["text"]
            last["data"] = {"rows": list(dict.fromkeys(last["data"]["rows"] + b["data"]["rows"]))[:5],
                            "taps": (last["data"]["taps"] + b["data"]["taps"])[:6]}
            last["reason"] += "; continues into the next step (one demo, not two cards)"
            continue
        merged.append(b)
    # Face check-ins: after MAX_RUN graphics in a row the next one waits ~1.5 s on the face (captions back for that
    # moment), so a run of beats reads as a person explaining, not a slide deck.
    kept_ids = [w.id for w in kept]
    run = 0
    for b in merged:
        if b["kind"] != "beat":
            run = 0
            continue
        run += 1
        if run <= MAX_RUN:
            continue
        span = kept_ids[kept_ids.index(b["from_word"]):kept_ids.index(b["to_word"]) + 1]
        late = next((i for i in span if times[i][0] >= b["start"] + CHECK_IN_S and b["end"] - times[i][0] >= MIN_BEAT_S), None)
        if late is None:
            b["note"] = "third graphic in a row and too short for a face check-in: consider a bridge here"
            continue
        b["check_in"] = {"from_word": b["from_word"], "face_s": round(times[late][0] - b["start"], 2)}
        b["from_word"], b["start"] = late, round(times[late][0], 2)
        b["reason"] += f"; face check-in first ({b['check_in']['face_s']} s on the face, captions on)"
        run = 1
    n_beats = sum(1 for b in merged if b["kind"] == "beat")
    return {"total_s": round(total, 1), "target": [lo, hi], "beats": merged, "confirm": confirm,
            "count": n_beats, "under_target": n_beats < lo}


def markdown(slug: str, res: dict) -> str:
    lines = [f"# Visual beat script: {slug}", "",
             f"{res['total_s']} s of kept speech; target {res['target'][0]}-{res['target'][1]} beats, proposed {res.get('count', 0)}.",
             "One focal graphic at a time; after two in a row the face checks in for ~1.5 s. Bridges return to the face",
             "with captions (captions.display: hybrid).",
             "Review, fill the `?` fields, then add the chosen beats to edit_plan.json `inserts`",
             "({id, template, data, from_word, to_word, reason}); surfaces and colours come from this video, not a reference.", ""]
    if res.get("under_target"):
        lines += ["> Fewer beats than the target: the words carry few showable ideas. Consider a step checklist or",
                  "> kinetic text on the key phrases before adding filler.", ""]
    lines += ["| beat | time | kind | primitive | words | says |", "|---|---|---|---|---|---|"]
    for b in res["beats"]:
        lines.append(f"| {b['id']} | {b['start']:.1f}-{b['end']:.1f} | {b['kind']} | {b['primitive'] or '-'} | "
                     f"{b['from_word']}..{b['to_word']} | {b['text'][:60]} |")
    lines.append("")
    for b in res["beats"]:
        lines.append(f"## {b['id']} {b['kind']}: {b['primitive'] or 'face'} ({b['start']:.1f}-{b['end']:.1f} s)")
        lines.append(f"- why: {b['reason']}")
        lines.append(f"- zoom: {b['zoom']}; transition: {b['transition']}")
        if b.get("check_in"):
            lines.append(f"- face check-in: {b['check_in']['from_word']} on the face for {b['check_in']['face_s']} s, "
                         f"then the graphic from {b['from_word']}")
        if b.get("note"):
            lines.append(f"- note: {b['note']}")
        if b["kind"] == "beat":
            lines.append(f"- template `{b['template']}`, surface {b['surface']}")
            lines.append(f"- data: `{b['data']}`")
            if b.get("alternatives"):
                lines.append(f"- also fits: {', '.join(b['alternatives'])}")
        lines.append("")
    if res["confirm"]:
        lines += ["## Needs confirmation", ""] + [f"- {c}" for c in res["confirm"]] + [""]
    return "\n".join(lines)
