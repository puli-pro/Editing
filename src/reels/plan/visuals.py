"""`reels visuals <slug>`: the Visual Plan. For every idea of the Story Graph, what the viewer should SEE (Phase 16).

    idea (story node) -> intent -> primitive or asset (with a fallback chain) -> layout mode -> reason

It replaces the 4-6 s windows of `reels beats` as the planner: the length of a picture is the length of the idea.
Code measures and proposes; Claude reviews `visuals.md`, fixes the `?` fields, and adds the chosen items to
edit_plan.json `inserts`; the creator approves. Nothing here writes the plan.

Intents: process (a screen or a flow), quantity (a number's size), comparison (old vs new), sequence (an order or
a history), definition (a new term), lookup (a code or a name to type), none (the face carries it).

Restraint rules (same spirit as Phase 14, now measured against ideas): hook and call to action stay on the face; no
primitive twice in a row; after two graphics the face checks in; 6-10 beats per 45-60 s; one focal graphic at a time.

`check()` is the pre-compose validator: it runs on the visual plan (and the plan's inserts) BEFORE anything renders
and scores slideshow risk, focal pile-ups, missing assets and covered faces.
"""
from __future__ import annotations

import re

from reels.plan import assets as AS
from reels.plan import beats as B
from reels.plan import sources as SRC
from reels.plan.assets import Asset, match
from reels.render.primitives_html import NEW_PRIMITIVES  # noqa: F401  (registers the new primitives' templates)

INTENTS = ("process", "quantity", "comparison", "sequence", "definition", "lookup", "notice", "emphasis", "state", "level", "sound",
           "recap", "cta", "none")
LAYOUTS = ("full_bleed", "lower_stage", "split_50_50", "blur_chapter", "cutout_foreground", "before_after_canvas")
PRIM_INTENT = {"flow_diagram": "process", "ui_mockup": "process", "step_checklist": "sequence",
               "code_or_search_pill": "lookup", "stat_split_card": "quantity", "comparison_strike": "comparison"}
NEED_INTENT = {"demo": "process", "metric": "quantity", "contrast": "comparison", "list": "sequence"}
INTENT_CHAIN = {
    "process": ["ui_mockup", "flow_diagram", "step_checklist"],
    "quantity": ["stat_split_card", "chart_story", "count_up"],
    "comparison": ["comparison_strike", "before_after_wipe", "stat_split_card"],
    "sequence": ["timeline", "step_checklist"],
    "definition": ["definition_card"],
    "lookup": ["code_or_search_pill"],
    "notice": ["notification"],
    "emphasis": ["kinetic_text"],
    "none": [],
}
STOP = {"that", "this", "with", "from", "have", "your", "they", "them", "then", "what", "when", "there", "were", "been", "just", "like", "very"}
NOTICE_WORDS = {"notification", "notify", "alert", "otp", "sms", "credited", "debited", "received"}
DEFINE_WORDS = {"means", "called", "stands", "known", "definition", "meaning"}
DEICTIC = {"here", "this", "these", "tap", "click", "ఇక్కడ"}
CHECK_IN_S = B.CHECK_IN_S
STATE_ICONS = {"wifi": "wifi", "wi-fi": "wifi", "bluetooth": "bluetooth", "airplane": "airplane", "location": "location"}
OFF_WORDS, ON_WORDS = {"off", "disable", "disabled", "stop", "ఆఫ్"}, {"on", "enable", "enabled", "ఆన్"}
LEVEL_KINDS = {"volume": "volume", "sound": "volume", "battery": "battery", "brightness": "brightness", "charge": "battery",
               "charging": "battery"}
LEVEL_UP = {"full", "max", "maximum", "increase", "louder", "boost", "charge", "charging"}
LEVEL_DOWN = {"drain", "drains", "draining", "low", "decrease", "lower"}
SOUND_WORDS = {"hear", "listen", "louder", "clearer", "audio", "sound"}
LOCK_WORDS = {"lock", "screen", "display", "always"}
CTA_ACTIONS = {"follow", "subscribe", "like", "share", "comment", "save"}
TE_NUMS = {"వన్": 1, "టూ": 2, "త్రీ": 3, "ఫోర్": 4, "ఫైవ్": 5, "సిక్స్": 6, "సెవెన్": 7, "ఒకటి": 1, "రెండు": 2, "మూడు": 3, "నాలుగు": 4,
           "ఐదు": 5}
NUM_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}

MIN_GRAPHIC_S = B.MIN_BEAT_S
MIN_TAPS = 2                    # one tap word is not a screen demo: "you" and "now" are not UI
FOCAL_WINDOW_S = 0.5            # two different attention grabs inside this window fight each other
LIGHT = {"follow_pill", "follow_button"}
STATIC_HOLD_S = 7.0             # a graphic with one move held this long is a slide
IMPORTANCE_KEEP = {"trimmable": 0, "supporting": 1, "core": 2}   # restraint drops a supporting picture before a core one
DELIVERS = {"answers", "delivers"}   # the idea that pays off an earlier question or promise keeps its picture like a core one


def _keep(it: dict) -> int:
    return max(IMPORTANCE_KEEP.get(it.get("importance"), 1), 2 if it.get("delivers") else 0)


def _links_of(n: dict) -> list[dict]:
    from reels.plan.story import links_of

    return links_of(n)
FOOTAGE_WINDOW = "composition-speaker-below-graphic"   # the technique a library clip plays in (lower_stage)


def _tokens(words, overrides, glossary):
    from reels.render.loanwords import to_english

    def shown(w) -> str:
        return (overrides.get(w.id) or to_english(w.text, glossary) or w.text).strip(".,!?\"'")

    # A word an override hides ("text": "", e.g. the second half of a joined "plus-size") is not on screen at all.
    return [(w.id, p, w.text) for w in words if overrides.get(w.id, None) != ""
            for p in (shown(w).lower().split() or [shown(w).lower()])]


def data_for(prim: str, cands: list[dict], toks: list, words_cues: list[str]) -> tuple[dict | None, list[str]]:
    """Data for one primitive from what this idea says, plus what still needs confirming ('?' fields)."""
    by = {c["primitive"]: c for c in cands}
    ids = [i for i, _, _ in toks]
    if prim in by and prim in B.PRIMITIVES:
        conf = list(by[prim]["confirm"])
        if prim == "step_checklist":                       # the item text is raw words (often a mid-sentence fragment)
            conf.append(f"{ids[0]}: checklist wording is copied from the speech; rewrite each item as a short step")
        return by[prim]["data"], conf
    if prim == "chart_story" and "stat_split_card" in by:
        sides = by["stat_split_card"]["data"]["sides"]
        return {"items": [{"label": s["label"] or "?", "value": re.sub(r"\D", "", s["value"]) or "0", "at": s["at"]}
                          for s in sides]}, ["chart labels and the unit: check what each number measures"]
    if prim == "before_after_wipe" and "comparison_strike" in by:
        d = by["comparison_strike"]["data"]
        return ({"before": {"text": d["old"]["text"], "at": d["old"]["at"]}, "after": {"text": d["new"]["text"], "at": d["new"]["at"]}},
                list(by["comparison_strike"]["confirm"]))
    if prim == "notification":
        k = next((i for i, t in enumerate(words_cues) if t in NOTICE_WORDS), None)
        if k is None:
            return None, []
        return {"title": "?", "body": "?", "app": "?", "icon": "bell", "at": ids[k]}, \
               [f"{ids[k]}: what does the notification say (title, one line of body) and from which app?"]
    if prim == "count_up":
        # One number said once: it counts up on its word (kinetic-text `number-count-up`, the existing effect).
        nums = [(i, t) for i, (_, t, _) in enumerate(toks) if re.fullmatch(r"\d{2,}%?", t)]
        if len(nums) != 1:
            return None, []
        i, t = nums[0]
        label = " ".join(x for _, x, _ in toks[i + 1:i + 3] if not re.fullmatch(r"\d+%?", x))
        d = {"effect": "number-count-up", "from": 0, "to": int(t.rstrip("%")), "at": ids[i]}
        if t.endswith("%"):
            d["suffix"] = "%"
        if label:
            d["label"] = label
        return d, [] if label else [f"{ids[i]}: what does the number measure? add data.label"]
    if prim == "kinetic_text":
        return None, []                                  # built in plan(): it needs the story's emphasis word
    if prim == "timeline":
        steps = [k for k, t in enumerate(words_cues) if t in B.STEP_WORDS]
        if len(steps) >= 2:
            return {"items": [{"label": "?", "when": words_cues[k].title(), "at": ids[k]} for k in steps[:5]]}, \
                   ["timeline labels: what happens at each step"]
        return None, []
    if prim == "definition_card":
        k = next((i for i, t in enumerate(words_cues) if t in DEFINE_WORDS), None)
        if k is None:
            return None, []
        return {"term": "?", "meaning": "?", "at": ids[k]}, [f"{ids[k]}: which term is being defined, and what does it mean (under 90 characters)"]
    return None, []


def _key_phrase(toks: list, node: dict) -> dict | None:
    """Kinetic text for a claim: up to 5 Latin words around the speaker's stressed word, preserving original casing for
    proper names and timing multi-word lists word-by-word (`word-stagger`). Telugu script is skipped."""
    emph_ids = list(node.get("emphasis") or [])
    for e in emph_ids:
        k = next((i for i, (wid, _, _) in enumerate(toks) if wid == e), None)
        if k is None or not re.fullmatch(r"[a-z][a-z'-]{3,}", toks[k][1]) or toks[k][1] in STOP:
            continue
        j = k
        while j > max(0, k - 3) and re.fullmatch(r"[a-z][a-z'-]+", toks[j - 1][1]):
            j -= 1
        end = k
        while end + 1 < len(toks) and end - j + 1 < 5 and re.fullmatch(r"[a-z][a-z'-]+", toks[end + 1][1]):
            end += 1
        phrase = toks[j:end + 1]
        if len(phrase) >= 2:
            raws = [raw.strip(".,!?\"'") or t for _, t, raw in phrase]
            mixed = any(any(ch.isupper() for ch in r) for r in raws)
            shown = [r if mixed else t for (_, t, _), r in zip(phrase, raws)]
            text = " ".join(shown) if mixed else " ".join(shown).capitalize()
            if len(phrase) >= 3 and len(emph_ids) >= 2:
                return {"effect": "word-stagger", "text": text, "words": [{"text": s, "at": wid} for (wid, _, _), s in zip(phrase, shown)],
                        "emph": toks[k][1], "at": phrase[0][0]}
            return {"effect": "marker-highlight", "text": text, "emph": toks[k][1], "at": phrase[0][0]}
    return None


def _stress_phrase(toks: list, pros: dict) -> dict | None:
    """Kinetic text from the speaker's loudest stressed word (any script). Latin: up to 4 words ending on it. Telugu: the
    word itself with the one before it, with the non-splitting `marker-highlight` effect (it never cuts a conjunct)."""
    best = max((i for i, (wid, _, _) in enumerate(toks) if (pros.get(wid) or {}).get("stress")),
               key=lambda i: (pros.get(toks[i][0]) or {}).get("rel_db", 0), default=None)
    if best is None or len(toks[best][1]) < 3 or toks[best][1] in STOP:
        return None
    latin = bool(re.fullmatch(r"[a-z][a-z'-]{2,}", toks[best][1]))
    j = max(best - (3 if latin else 1), 0)
    while j < best and (toks[j][1] in STOP or (latin and not re.fullmatch(r"[a-z][a-z'-]+", toks[j][1]))):
        j += 1
    phrase = toks[j:best + 1]
    return {"effect": "marker-highlight", "text": " ".join(t for _, t, _ in phrase).capitalize() if latin else " ".join(t for _, t, _ in phrase),
            "emph": toks[best][1], "at": phrase[0][0]}


def _first(toks: list, wanted) -> str | None:
    """The word ID of the first token that is one of `wanted` (a set of lower-case words or Telugu prefixes)."""
    for wid, tok, raw in toks:
        if tok in wanted or any(raw.startswith(w) for w in wanted if not w.isascii()):
            return wid
    return None


def _levels(span: list, pros: dict, bars: int = 24) -> list[float] | None:
    """The speaker's own loudness over these words, 0-1, resampled to `bars` (None when too few measured words)."""
    db = [pros[w.id]["rel_db"] for w in span if w.id in pros and "rel_db" in pros[w.id]]
    if len(db) < 4:
        return None
    vals = [max(0.0, min(1.0, (d + 12) / 24)) for d in db]
    return [round(vals[min(int(k * (len(vals) - 1) / (bars - 1) + 0.5), len(vals) - 1)], 2) for k in range(bars)]


def _extra_picture(role: str, span: list, toks: list, cues: list[str], pros: dict,
                   has_ui: bool = False) -> tuple[str, str, dict, list[str]] | None:
    """Phase 16.5: pictures the creative benchmarks use beyond the Phase 16 set. Returns (intent, primitive, data, confirm)."""
    cset = set(cues) | {t for _, t, _ in toks}
    nums = [(wid, tok) for wid, tok, raw in toks if any(ch.isdigit() for ch in tok) and len(tok) <= 8]
    if len(nums) >= 3:                                       # three or more numbers said: proof that accumulates
        items = []
        for k, (wid, tok) in enumerate(nums[:4]):
            nxt = next((t for w, t, _ in toks if w > wid and not any(ch.isdigit() for ch in t) and t not in STOP), "")
            items.append({"value": tok, "label": nxt, "at": wid})
        return "quantity", "counter_stack", {"items": items}, []
    if has_ui:                                               # a UI demo the words really describe wins over the rules below
        return None
    icons = [(wid, STATE_ICONS[tok]) for wid, tok, _ in toks if tok in STATE_ICONS]
    if icons and (cset & (OFF_WORDS | ON_WORDS) or _first(toks, OFF_WORDS | ON_WORDS)):
        to = "off" if (cset & OFF_WORDS or _first(toks, {"ఆఫ్"})) else "on"
        seen, items = set(), []
        for wid, icon in icons:
            if icon not in seen:
                seen.add(icon)
                items.append({"icon": icon, "to": to, "at": wid})
        return "state", "state_toggles", {"items": items[:3]}, []
    kind = next((LEVEL_KINDS[t] for _, t, _ in toks if t in LEVEL_KINDS), None)
    if kind and cset & (LEVEL_UP | LEVEL_DOWN):
        up = bool(cset & LEVEL_UP) and not (cset & LEVEL_DOWN)
        p0, p1 = (40, 100) if up and kind != "battery" else (15, 100) if up else (80, 15) if kind == "battery" else (100, 40)
        at = _first(toks, set(LEVEL_KINDS))
        return "level", "level_meter", {"kind": kind, "from": p0, "to": p1, "at": at}, \
            [f"{at}: {kind} meter runs {p0}% to {p1}%: confirm the numbers the speaker means"]
    if role in ("claim", "step") and cset & SOUND_WORDS:
        lv = _levels(span, pros)
        if lv:
            return "sound", "waveform", {"levels": lv, "at": _first(toks, SOUND_WORDS)}, []
    return None


CTA_LABEL = {"follow": "Follow", "subscribe": "Subscribe", "like": "Like", "share": "Share", "comment": "Comment",
             "save": "Save"}


def _cta_pill(span: list, toks: list, handle: str | None) -> tuple[str, dict, list[str]] | None:
    """(primitive, data, confirm) for the spoken ask. With a handle: the profile pill a cursor taps. Without one: the
    button that says the spoken verb and presses itself (follow-cta). Before, a missing handle dropped the ask to the
    face, though the handle-free button was built and in the recipe (two-tutorials)."""
    at = _first(toks, CTA_ACTIONS)
    if not at:
        return None
    verb = next((B.cue_of(t) for wid, t, _ in toks if wid == at and B.cue_of(t) in CTA_LABEL), None) \
        or next((t for wid, t, _ in toks if wid == at), "follow")
    if handle and verb == "follow":
        return "follow_pill", {"handle": handle, "at": at}, []
    return "follow_button", {"text": CTA_LABEL.get(verb, "Follow"), "at": at}, []


DOMAIN_TITLE = {"payment": "Payment", "settings": "Settings"}
CTA_LEAD_S = 1.6                 # a call-to-action button is on screen this long before it is pressed
SETTINGS_WORDS = r"wi-?fi|bluetooth|scanning|display|battery|location|notification|brightness|airplane|hotspot"


def app_named(toks_of: dict, glossary: tuple) -> str | None:
    """The app the speaker is demonstrating, from the whole reel: an app named beside download/install/store, else a
    glossary name the speaker says (brands live there). None when no app is named."""
    for toks in toks_of.values():
        for c in B.read_window(toks):
            if c["primitive"] == "code_or_search_pill" and c["data"].get("kind") == "app" and c["data"]["text"] != "?":
                return c["data"]["text"]
    said = {t for toks in toks_of.values() for _, t, _ in toks}
    generic = {"wifi", "wi-fi", "bluetooth", "credit card", "convenience fee", "always on display"}
    for g in glossary or ():
        g = str(g)
        if g.lower() not in generic and " " not in g and g.lower() in said and g[:1].isupper():
            return g
    return None


def resolve_code(text: str, glossary: tuple) -> str | None:
    """A code the ASR caught only in part ("HS" of "HSF100": letters survive, digits after them often do not) completed
    from the brief: a code-shaped glossary entry (letters and digits) that starts with what was heard. Exactly one match,
    or None (never a guess between two codes)."""
    heard = re.sub(r"[^A-Z0-9]", "", str(text).upper())
    if len(heard) < 2:
        return None
    hits = {str(g).upper() for g in glossary or () if B.CODE_RE.match(str(g).lower()) and str(g).upper().startswith(heard)}
    return hits.pop() if len(hits) == 1 else None


def _prioritise_codes(items: list[dict], glossary: tuple, confirm: list[str]) -> None:
    """A code the viewer must type is the most actionable thing in a tutorial: complete it from the brief, mark it
    priority (restraint and the focal rule never drop it) and say so."""
    for it in items:
        c = it.get("choice") or {}
        if c.get("name") != "code_or_search_pill" or (c.get("data") or {}).get("kind") != "code":
            continue
        full = resolve_code(c["data"].get("text", ""), glossary)
        if full and full != c["data"].get("text"):
            heard = c["data"]["text"]
            c["data"] = {**c["data"], "text": full}
            confirm[:] = [q for q in confirm if not (q.startswith(f"{it['node']}:") and "code" in q)]
            it["reason"] += f"; the code heard as {heard!r} is {full} (brief glossary)"
        it["priority"] = True
        it["score"] = max(it.get("score", 0.0), 3.5)


def _name_screens(items: list[dict], toks_of: dict, glossary: tuple) -> None:
    """A UI demo is titled with the app the speaker names and drawn for what the app does (payment, settings), never
    an untitled settings list: two-tutorials showed a bank flow as phone settings."""
    # The app is named per topic: after a turn ("second tip: open settings") the first tutorial's app is not on screen.
    sections, cur = [], []
    for it in items:
        if it.get("role") == "turn" and cur:
            sections.append(cur)
            cur = []
        cur.append(it)
    sections.append(cur)
    for sec in sections:
        app = app_named({it["node"]: toks_of.get(it["node"], []) for it in sec}, glossary)
        for it in sec:
            for data in [it.get("choice", {}).get("data") if it.get("choice", {}).get("name") == "ui_mockup" else None,
                         (it.get("_data") or {}).get("ui_mockup")]:
                if not isinstance(data, dict) or data.get("title"):
                    continue
                labels = " ".join(str(r) for r in data.get("rows") or []).lower()
                if data.get("domain") in (None, "app") and re.search(SETTINGS_WORDS, labels):
                    data["domain"] = "settings"
                data["title"] = (app if data.get("domain") != "settings" else None) or DOMAIN_TITLE.get(data.get("domain", ""), "") or app or ""


def _series_title(items: list[dict], toks_of: dict) -> list[dict]:
    """A persistent title for a "N things" promise in the hook ("3 settings"): stays above the head, returns at the recap."""
    hook = next((i for i in items if i["role"] == "hook"), None)
    if not hook:
        return []
    toks = toks_of.get(hook["node"], [])
    for k, (wid, tok, raw) in enumerate(toks[:-1]):
        n = int(tok) if tok.isdigit() else NUM_WORDS.get(tok) or TE_NUMS.get(raw.strip())
        noun = next((t for _, t, _ in toks[k + 1:k + 3] if t not in STOP and t.isalpha() and len(t) > 3), None)
        if n and 2 <= n <= 9 and noun:
            out = [{"id": "series-title", "template": B.PRIMITIVES["series_title"], "data": {"text": f"{n} {noun}", "at": wid},
                    "from_word": hook["from_word"], "to_word": hook["to_word"],
                    "reason": f"the hook promises {n} {noun}: the title stays above the head so the promise stays on screen"}]
            recap = next((i for i in items if i["intent"] == "recap" and i["choice"]["type"] != "face"), None)
            if recap:
                out.append({"id": "series-title-recap", "template": B.PRIMITIVES["series_title"], "data": {"text": f"{n} {noun}", "at": recap["from_word"]},
                            "from_word": recap["from_word"], "to_word": recap["to_word"],
                            "reason": "the title comes back with the recap"})
            return out
    return []


def _recap(items: list[dict], story: dict, by_word: dict, shown_of) -> dict | None:
    """Closing recap built from the video's own parts: the emphasised word of each step, ticked across the recap idea."""
    nodes = story.get("nodes") or []
    # Only the steps of the topic the recap closes: after a turn ("second tip") the first tutorial's steps are another
    # story, and ticking them over a Wi-Fi claim shows the wrong thing (two-tutorials draft 7 audit).
    last_turn = max((k for k, n in enumerate(nodes[:-2]) if n["role"] == "turn"), default=-1)
    from reels.plan.story import superseded

    slips = superseded(story)                                    # a corrected step names nothing in the recap
    steps = [n for n in nodes[last_turn + 1:-2] if n["role"] == "step" and n["id"] not in slips
             and (n.get("emphasis") or n.get("meaning"))]
    labels, seen = [], set()
    for n in steps:
        m = n.get("meaning") or {}
        meant = [s["label"] for s in m.get("ui_steps") or [] if s.get("do") != "open"] + list(m.get("key_items") or [])
        w = by_word.get(n["emphasis"][0]) if n.get("emphasis") else None
        lab = meant[0] if meant else (shown_of(w) if w else "")      # the meaning names the step; a stressed word is a guess
        if lab and lab.lower() not in seen and lab.lower() not in STOP and len(lab) > 2:
            seen.add(lab.lower())
            labels.append(lab)
    if len(labels) < 3 or len(nodes) < 4 or nodes[-1]["role"] != "cta":
        return None
    node = nodes[-2]
    it = next((i for i in items if i["node"] == node["id"]), None)
    if not it or it["choice"]["type"] != "face" or node["role"] in ("hook", "cta"):
        return None
    ids = [w for w in by_word if node["from_word"] <= w <= node["to_word"]]
    ids.sort()
    labels = labels[:4]
    from reels.render.icons import ICONS, name_of
    def icon(lab: str) -> str:
        try:
            return name_of(lab.lower()) if name_of(lab.lower()) in ICONS else "check"
        except Exception:
            return "check"
    pick = [ids[min(int((k + 1) * len(ids) / (len(labels) + 1)), len(ids) - 1)] for k in range(len(labels))]
    data = {"items": [{"label": lab, "icon": icon(lab), "at": at} for lab, at in zip(labels, pick)]}
    return {"node": node["id"], "data": data, "node_item": it}


def remap_picks(picks: dict, items: list[dict]) -> tuple[dict, list[str]]:
    """visual_overrides.json keyed by idea id, made safe against a re-drafted story (ids renumber when ideas merge or
    split; OpenFilm's dropped-overrides idea): an entry that names its `from_word` follows that word to whatever idea
    holds it now; an entry whose idea is gone is reported, never silently dropped. (picks by current id, warnings)"""
    out, warn = {}, []
    ids = {it["node"] for it in items}
    for key, spec in picks.items():
        if key == "avoid" or not isinstance(spec, dict):
            continue
        fw = spec.get("from_word")
        holder = next((it["node"] for it in items if fw and it["from_word"] <= fw <= it["to_word"]), None) if fw else None
        if holder and holder != key:
            warn.append(f"visual_overrides.json {key}: its word {fw} is now in {holder}; the override follows the word")
            out[holder] = spec
        elif key in ids:
            out[key] = spec
        else:
            warn.append(f"visual_overrides.json {key}: no idea has this id any more (the story was re-drafted?); "
                        "add `from_word` to the entry or re-key it; it is not applied")
    return out, warn


def _apply_picks(items: list[dict], picks: dict, assets: list | None = None) -> None:
    """The creator's manual choices (projects/<slug>/visual_overrides.json) beat every automatic one.

    Per idea: `use`: face | none | <primitive> | asset:<id> (swap in a library clip, e.g. a runner-up from
    `candidates`); `data` for a primitive; `reject`: [asset ids] the ranking must skip (applied while ranking);
    `from_word`: the idea's first word, so the entry survives a re-drafted story; `accept: true`: the creator has
    looked at an automatic pick flagged as an unsure fit and keeps it (the flag clears, the pick stays automatic)."""
    by_asset = {a.id: a for a in assets or []}
    for it in items:
        spec = picks.get(it["node"])
        if spec and spec.get("accept") and it.get("fit"):
            it["accepted"] = f"accepted by the creator (was {it.pop('fit')})"
        if not spec or "use" not in spec:
            continue
        use = spec.get("use")
        if isinstance(use, str) and use.startswith("asset:"):
            a = by_asset.get(use[6:])
            if a is None or a.problems:
                it.setdefault("override_problems", []).append(
                    f"{use}: {'not in the library' if a is None else '; '.join(a.problems)}: the automatic choice stays")
                continue
            it["choice"] = {"type": "asset", "asset": a.id, "kind": a.kind}
            it["layout_mode"] = "lower_stage"
            it["reason"] = f"manual override: {a.kind.replace('_', ' ')} '{a.id}'"
            it["chain"] = []
        elif use in ("face", "none"):
            it["choice"] = {"type": "face"}
            it["reason"] = "manual override: the face holds this idea"
        elif use in B.PRIMITIVES:
            it["choice"] = {"type": "primitive", "name": use, "template": B.PRIMITIVES[use],
                            "data": spec.get("data") or it.get("_data", {}).get(use) or {}}
            it["reason"] = f"manual override: {use.replace('_', ' ')}"
            it["chain"] = [use]
            it["_data"] = {**it.get("_data", {}), use: it["choice"]["data"]}
        else:
            continue
        it["manual"] = True
        it["score"] = 9.0
        it.pop("discovered", None)
        it.pop("fit", None)                      # the creator chose it: no machine doubt left to flag


def _discover(items: list[dict], needs: dict, toks_of: dict, nodes: dict, pros: dict, avoid: set[str],
              gaps: list[dict], assets: list, confirm: list[str], room: int) -> None:
    """Idea with the face only but a real need: ask the capability registry for something that serves it and can be filled
    from the transcript; otherwise record the gap (never invent a picture type the registry lacks)."""
    from reels.plan import autofill as AF
    from reels.plan import capabilities as C
    from reels.plan import sources as SRC

    for k, it in enumerate(items):
        if it["choice"]["type"] != "face" or it["role"] in ("hook", "cta") or it.get("manual") or it.get("held"):
            continue                                     # a corrected slip stays on the face: its need is not real
        before = [i["choice"]["type"] != "face" for i in items[max(0, k - 2):k]]
        after = [i["choice"]["type"] != "face" for i in items[k + 1:k + 3]]
        crowded = (len(before) == 2 and all(before)) or (before and before[-1] and after and after[0])
        toks = toks_of.get(it["node"], [])
        cues = [B.cue_of(t) for _, t, _ in toks]
        for need in needs.get(it["node"], []):
            if need["strength"] < 0.5:
                continue
            tried, hit = [], None
            for cap in C.serving(need["kind"]):
                if cap in avoid or room <= 0 or crowded:
                    break                                    # the reel already carries enough pictures here: record, do not add
                tried.append(cap)
                span_s = it["end"] - it["start"]
                if span_s < C.load()[cap]["min_s"]:
                    continue
                if cap == "kinetic_text":
                    data, conf = _stress_phrase(toks, pros), []
                else:
                    data, conf = data_for(cap, [], toks, cues)
                if data is None:
                    continue
                data, notes, open_q = AF.complete(cap, data, toks)
                if open_q and C.load()[cap]["fill"] != "assist":
                    continue
                hit = (cap, data, [] if not open_q else conf, notes)
                break
            if hit:
                cap, data, conf, notes = hit
                it.update(intent=need["kind"], chain=[cap], score=need["strength"], layout_mode="full_bleed",
                          choice={"type": "primitive", "name": cap, "template": B.PRIMITIVES[cap], "data": data},
                          discovered={"need": need["kind"], "evidence": need["evidence"]},
                          reason=f"discovered need {need['kind']} ({need['evidence']}): {cap.replace('_', ' ')} serves it")
                if notes:
                    it["auto_filled"] = notes
                it["_data"], it["_conf"] = {cap: data}, {cap: conf}
                confirm += [f"{it['node']}: {c}" for c in conf]
                room -= 1
                break
            if need["kind"] in ("attention_reset", "topic_shift", "demonstration", "illustration") or need["strength"] >= 0.6:
                hits = []
                if need["kind"] in ("demonstration", "attention_reset", "illustration"):
                    from reels.plan.assets import match
                    hits = [a for a, _ in match(assets, set(cues) | {t for _, t, _ in toks}, need_s=it["end"] - it["start"])][:3]
                device = {"topic_shift": "chapter_card"}.get(need["kind"])
                gaps.append({"node": it["node"], "need": need["kind"], "strength": need["strength"], "evidence": need["evidence"],
                             "tried": tried, "device": device,
                             "ladder": SRC.ladder({"need": need["kind"], "spec": {"zone": "chest", "size": [900, 360],
                                                                                   "data_from": "the idea's own words"}},
                                                  [t for _, t, _ in toks], hits)})
                break


def _requests(items: list[dict], nodes: dict, opts: dict, total: float, toks_of: dict) -> list[dict]:
    """Ideas the story says need real-world footage or a bespoke diagram that nothing local serves (Phase 16.7).
    The picture stays the face (tier 5) until the source is approved or fetched; each request says where it would come
    from. Web media and generated inserts together are capped per minute so the reel never becomes a slideshow."""
    from reels.plan import sources as SRC

    avoid = {str(a).lower() for a in opts.get("avoid") or []}
    cap = max(1, round(float(opts.get("max_external_per_60s", 3)) * total / 60.0))
    out: list[dict] = []
    for it in items:
        n = nodes.get(it["node"]) or {}
        want = n.get("visual_need")
        if want not in ("real_world_broll", "custom_diagram", "layout_shift") or it["choice"]["type"] != "face":
            continue
        if it["role"] in ("hook", "cta") and want != "layout_shift":
            continue
        gate = story_gate(n)
        if want != "layout_shift" and gate["no_asset"]:
            it["reason"] = f"{want.replace('_', ' ')} not requested: {gate['no_asset']}; the face holds this idea"
            continue
        if want == "layout_shift":
            out.append({"node": it["node"], "tier": 5, "kind": "layout_shift", "status": "Phase 17 compositor",
                        "why": n.get("visual_why", "the speaker's position or framing should change here")})
            continue
        words = [t for _, t, _ in toks_of.get(it["node"], [])]
        if want == "real_world_broll":
            # The search says what the idea MEANS (sources.concept): the reviewed meaning's phrase, Claude's broll_query,
            # then the claim's first named things; one transcript word alone is never the query.
            c = SRC.concept(n, words)
            q = c["queries"]
            if "stock" in avoid or "web_media" in avoid:
                continue
            req = {"node": it["node"], "tier": 3, "kind": "stock_media", "queries": q, "licences": list(SRC.OPEN_LICENCES),
                   "status": "allowed by brief (fetch, log the licence, run QA)" if opts.get("allow_web_media") else "needs your approval",
                   "why": n.get("visual_why", ""),
                   "concept": {"phrase": c["phrase"], "words": c["words"], "source": c["source"], "sure": c["sure"]}}
            if not q:
                req["status"] = "no English query: Claude must add `broll_query` to this story idea (stock sites do not search Telugu)"
            elif not c["sure"]:
                req["confirm"] = (f"the query comes from the idea's {c['source']}, not a reviewed meaning: Claude confirms or "
                                  "rewrites it as the meaning's `stock_query` (what the viewer should SEE, e.g. 'impulse shopping')")
        else:
            if "generated" in avoid:
                continue
            req = {"node": it["node"], "tier": 4, "kind": "generated_insert", "where": "projects/<slug>/generated_inserts/",
                   "status": "allowed by brief (insert-builder authors it, QA gates it)" if opts.get("allow_generated_inserts") else "needs your approval",
                   "why": n.get("visual_why", "")}
        external = sum(1 for r in out if r["tier"] in (3, 4) and not str(r["status"]).startswith("held"))
        if gate["no_external"]:
            req["status"] = f"held: {gate['no_external']} (review the story first)"
        elif external >= cap:
            req["status"] = f"dropped: external budget ({cap} per {total:.0f} s)"
        out.append(req)
        it["reason"] = (f"{want.replace('_', ' ')}: {req['kind'].replace('_', ' ')} requested ({req['status']}); "
                        "the face holds this idea meanwhile (tier 5)")
    return out


def _tier(it: dict) -> int:
    c = it["choice"]
    return 1 if c["type"] == "primitive" else 2 if c["type"] == "asset" else 5


# --- what the Story Graph allows each idea (Objective 2) -----------------------------------------------------------------
# The Visual Plan reads Objective 1's fields as given (role, links, importance, viewer effect, section, uncertain); it
# never re-reads the story. Each rule only holds a picture back or states a preference, so a graph without the new
# fields plans exactly as before.
SPEAKER_BEATS = ("payoff",)            # the line lands on the face: no window shrinks the speaker
SPEAKER_EFFECTS = ("surprise", "curiosity")   # a twist lands on the face; a tease shown as footage gives the answer away
UNSURE_FIELDS = ("role", "claim")      # the story itself is unsure what this idea is: nothing is fetched for it
PREFER = {"contradicts": "comparison", "proves": "quantity", "results_from": "quantity"}


def story_gate(n: dict, slips: dict | None = None) -> dict:
    """{face: reason | None, no_asset: reason | None, no_external: reason | None, prefer: intent | None,
    primitive_first: reason | None, signals: [what was read]} for one idea."""
    from reels.plan.story import importance_of, links_of

    links = links_of(n)
    types = {x["type"] for x in links}
    effect = n.get("viewer_effect")
    out = {"face": None, "no_asset": None, "no_external": None, "prefer": None, "primitive_first": None, "signals": []}
    sig = out["signals"]
    if n.get("role") in ("hook", "cta"):
        return out
    if slips and n["id"] in slips:
        out["face"] = f"corrected by {slips[n['id']]}: no picture shows the slip's value"
        sig.append(f"corrected by {slips[n['id']]}")
        return out
    restated = next((x["to"] for x in links if x["type"] == "restates"), None)
    if restated:
        out["face"] = f"said again (restates {restated}): no new picture for a repeat, the face carries it"
        sig.append(f"restates {restated}")
    elif importance_of(n) == "trimmable":
        out["face"] = "trimmable: no picture is spent on an idea the cut may drop"
        sig.append("trimmable")
    if n.get("role") in SPEAKER_BEATS or effect in SPEAKER_EFFECTS:
        why = n.get("role") if n.get("role") in SPEAKER_BEATS else f"{effect} beat"
        out["no_asset"] = f"a {why}: the speaker stays full frame (no footage window)"
        sig.append(why)
    unsure = [f for f in UNSURE_FIELDS if f in (n.get("uncertain") or [])]
    if unsure:
        out["no_external"] = f"the story is unsure of this idea's {' and '.join(unsure)}: nothing is fetched or generated for it"
        sig.append("uncertain " + "/".join(unsure))
    for t, intent in PREFER.items():
        if t in types:
            out["prefer"] = intent
            sig.append(f"{t} {next(x['to'] for x in links if x['type'] == t)}")
            break
    if effect == "clarity" or "explains" in types:
        out["primitive_first"] = "explaining: a structured graphic says it more clearly than footage"
        sig.append("clarity")
    elif effect == "urgency":
        out["primitive_first"] = "urgent: a bold graphic reads at once, footage takes a beat to read"
        sig.append("urgency")
    if types & DELIVERS:
        to = next(x["to"] for x in links if x["type"] in DELIVERS)
        sig.append(f"{'answers' if 'answers' in types else 'delivers'} {to}: keeps its picture before others")
    if effect and effect not in sig:
        sig.append(effect)
    if n.get("section"):
        sig.append(f"section {n['section']}")
    return out


def plan(words: list, segments: list, overrides: dict | None, glossary: tuple, story: dict,
         assets: list[Asset] | None = None, prosody: dict | None = None, emphasis: list[str] | None = None,
         plan_inserts: list[dict] | None = None, handle: str | None = None, picks: dict | None = None,
         opts: dict | None = None, engine=None, qa: list[dict] | None = None) -> dict:
    """`qa`: the last draft's QA constraints (plan/qa_feedback.py): a still window or an uncovered idea becomes a strong
    need on the idea under it, so discovery looks for a picture there within the usual limits.
    The visual plan: {total_s, target, items: [...], confirm: [...], coverage}.
    `segments` are the plan's resolved segments: their punch-ins, the caption `emphasis` words and the plan's kinetic
    inserts are fixed moments the planner works AROUND (a graphic never enters within FOCAL_WINDOW_S of one)."""
    from reels.plan.inserts import output_times

    overrides = overrides or {}
    assets = assets or []
    by_word = {w.id: w for w in words}
    kept = [by_word[wid] for s in segments for wid in s.word_ids if wid in by_word]
    times = output_times(segments, words)
    total = round(sum(s.duration for s in segments), 1)
    nodes = story.get("nodes") or []
    from reels.plan.story import superseded

    slips = superseded(story)
    picks_by_id, pick_warnings = remap_picks(picks or {}, [{"node": n["id"], "from_word": n["from_word"],
                                                          "to_word": n["to_word"]} for n in nodes])
    items, confirm = [], []
    from reels.plan.prosody import by_id as _pros_by_id

    pros = _pros_by_id(prosody)
    toks_of: dict[str, list] = {}

    used_assets: set[str] = set()
    for n in nodes:
        span = [w for w in kept if n["from_word"] <= w.id <= n["to_word"]] or [by_word[n["from_word"]]]
        toks = _tokens(span, overrides, glossary)
        cues = [B.cue_of(t) for _, t, _ in toks]
        start, end = times[span[0].id][0], times[span[-1].id][1]
        # Meaning first (analysis/semantics.json, Claude's reading of the idea), keywords as the fallback.
        from reels.plan import semantics as SEM

        raw_cands, meaning_notes = SEM.apply(B.read_window(toks), n.get("meaning"), toks)
        # One typed field is a demo too ("enter the amount"): the field fills in on screen.
        cands = [c for c in raw_cands if not (c["primitive"] == "ui_mockup" and len(c["data"]["taps"]) < MIN_TAPS
                                              and not any(t.get("do") == "type" for t in c["data"]["taps"]))
                 and not (c["primitive"] == "step_checklist" and len(set(c["cues"])) < 2)]   # one "then" is narration, not steps
        base = {"node": n["id"], "role": n["role"], "from_word": span[0].id, "to_word": span[-1].id,
                "start": round(start, 2), "end": round(end, 2), "text": n.get("claim", "")[:80],
                "said": " ".join(t for _, t, _ in toks)[:120], **({"section": n["section"]} if n.get("section") else {}),
                **({"importance": n["importance"]} if n.get("importance") else {}),
                **({"delivers": True} if {x["type"] for x in _links_of(n)} & DELIVERS else {})}
        toks_of[n["id"]] = toks
        if n["role"] == "cta" and (pill := _cta_pill(span, toks, handle)):
            prim, pdata, pconf = pill
            confirm += [f"{n['id']}: {c}" for c in pconf]
            chain = [prim] + (["follow_button"] if prim == "follow_pill" else [])
            # The button enters on the word that asks, not at the idea's start, so a punch-in on the cut does not
            # send the ask back to the face (two-tutorials n12): it is light and priority.
            # The button arrives up to CTA_LEAD_S before the ask so it can be read, then is pressed on the ask word
            # (draft 7: entering on the last word left 0.7 s, too short to read "Follow").
            ask_t = times[pdata["at"]][0] if pdata["at"] in times else end
            enter = next((w.id for w in span if w.id in times and ask_t - times[w.id][0] <= CTA_LEAD_S), pdata["at"])
            items.append({**base, "intent": "cta", "chain": chain, "score": 0.6, "layout_mode": "full_bleed",
                          "priority": True, "graphic_from_word": enter,
                          "graphic_start_s": round(times[enter][0] - start, 2) if enter in times else 0.0,
                          "choice": {"type": "primitive", "name": prim, "template": B.PRIMITIVES[prim], "data": pdata},
                          "reason": f"call to action: a {'follow pill' if prim == 'follow_pill' else pdata['text'] + ' button'}"
                                    " is pressed on the word that asks, the speaker keeps eye contact",
                          "_conf": {p: pconf for p in chain},
                          "_data": {prim: pdata, **({"follow_button": {"text": "Follow", "at": pdata["at"]}}
                                                    if prim == "follow_pill" else {})}})
            continue
        if n["id"] in slips:
            toks_of.pop(n["id"], None)                           # no word of a corrected slip is set large (wordplay)
        gate = story_gate(n, slips)
        if gate["signals"]:
            base["story"] = gate["signals"]
        if gate["face"] and "use" not in (picks_by_id.get(n["id"]) or {}):
            # A corrected slip, a repeat or a trimmable idea: the face carries it, and nothing is discovered for it later.
            items.append({**base, "intent": "none", "choice": {"type": "face"}, "chain": [], "layout_mode": "full_bleed",
                          "reason": gate["face"], "score": 0.0, "held": True,
                          **({"slip": slips[n["id"]]} if n["id"] in slips else {})})
            continue
        if n["role"] in ("hook", "cta", "aside"):
            items.append({**base, "intent": "none", "choice": {"type": "face"}, "chain": [], "layout_mode": "full_bleed",
                          "reason": {"hook": "hook: the face sells the promise", "cta": "call to action: eye contact",
                                     "aside": "an aside: the face carries a personal remark"}[n["role"]], "score": 0.0})
            continue
        intent = (PRIM_INTENT.get(cands[0]["primitive"]) if cands else None) or NEED_INTENT.get(n.get("need", ""), None)
        if intent in (None, "process") and set(cues) & NOTICE_WORDS and not (set(cues) & {"tap", "click", "open", "enter"}):
            intent = "notice"
        if intent is None and set(cues) & DEFINE_WORDS:
            intent = "definition"
        from reels.plan.story import core_role

        # The meaning says the face or real-world footage carries this idea: no keyword picture competes with it.
        quiet = (n.get("meaning") or {}).get("show") in ("face", "stock")
        if quiet:
            cands, intent = [], None
        extra = None if quiet else _extra_picture(core_role(n["role"]), span, toks, cues, pros, has_ui=any(c["primitive"] == "ui_mockup" for c in cands))
        pref = None
        if gate["prefer"] and not quiet and intent != gate["prefer"] and not (n.get("meaning") or {}).get("show") and \
                any(data_for(p, cands, toks, cues)[0] is not None for p in INTENT_CHAIN.get(gate["prefer"], [])):
            # The idea's link to an earlier one names the picture: a contradiction is a before/after, a proof a number.
            intent, extra, pref = gate["prefer"], None, gate["prefer"]
        kin = _key_phrase(toks, n) if intent is None and core_role(n["role"]) == "claim" and not extra and not quiet else None
        intent = extra[0] if extra else (intent or ("emphasis" if kin else "none"))
        chain, data_by, conf_by = [], {}, {}
        if extra and intent == "notice":
            extra = None
        if extra:
            chain, data_by, conf_by = [extra[1]], {extra[1]: extra[2]}, {extra[1]: extra[3]}
        elif kin:
            chain, data_by, conf_by = ["kinetic_text"], {"kinetic_text": kin}, {"kinetic_text": []}
            intent = "emphasis"
        for prim in ([] if (kin or extra or quiet) else INTENT_CHAIN.get(intent, [])):
            d, c = data_for(prim, cands, toks, cues)
            if d is not None:
                chain.append(prim)
                data_by[prim], conf_by[prim] = d, c
        avoid = set((picks or {}).get("avoid") or [])
        if avoid & set(chain):
            chain = [p for p in chain if p not in avoid]
            if not chain:
                intent = "none"
        auto_notes: dict[str, list[str]] = {}
        from reels.plan import autofill as AF

        for prim in list(data_by):
            d2, notes, open_q = AF.complete(prim, data_by[prim], toks)
            if notes:
                data_by[prim] = d2
                auto_notes[prim] = notes
                if not open_q:
                    conf_by[prim] = []
        asset_hit = None
        want = n.get("visual_need")
        # What to look for comes from the idea's meaning (sources.concept), never from one transcript word.
        concept = SRC.concept(n, [t for _, t, _ in toks])
        if concept["source"] in ("claim", "words", None):           # a draft concept also hears the spoken loanwords
            concept["words"] = list(dict.fromkeys(concept["words"] + SRC._content(" ".join([t for _, t, _ in toks] + cues))))
        eligible = intent in ("process", "none", "lookup") or want == "real_world_broll" or "exemplifies" in \
            {x.get("type") for x in n.get("links") or [] if isinstance(x, dict)}
        spec = picks_by_id.get(n["id"]) or {}
        ranked, passed = (AS.rank(assets, concept, end - start, used_assets, set(spec.get("reject") or []))
                          if eligible and assets else ([], []))
        held_back = gate["no_asset"] or (gate["primitive_first"] if chain else None)
        waiting = []
        if eligible and assets and not ranked and not held_back and not chain:
            busy = {p["id"] for p in passed if p["why"] == "already shown in this reel"}
            if busy:                               # second in line for a clip another idea holds: offered it if freed
                waiting = [c for c in AS.rank(assets, concept, end - start, frozenset(), set(spec.get("reject") or []))[0]
                           if c["id"] in busy]
        if ranked and not held_back:
            asset_hit = next(a for a in assets if a.id == ranked[0]["id"])
            used_assets.add(asset_hit.id)          # one library clip plays once per reel: repeats read as a loop
        score = cands[0]["score"] if cands and cands[0]["primitive"] in chain[:1] else (1.0 if chain else 0.0)
        item = {**base, "intent": intent, "chain": chain, "score": score, "layout_mode": "full_bleed"}
        if concept["phrase"]:
            item["concept"] = {k: concept[k] for k in ("phrase", "source", "sure")}
        if ranked or passed:
            item["candidates"] = [{"id": c["id"], "why": c["why"]} for c in ranked[:3]]
            item["passed_over"] = passed[:3]
        if ranked and held_back:
            item["held_back"] = f"{ranked[0]['id']} would fit, but {held_back}"
        if waiting:
            item["_waiting"] = [{**c, "sure": concept["sure"]} for c in waiting]
        if pref:
            item["story_pick"] = f"{pref}: the link to an earlier idea asks for it"
        if asset_hit:
            top = ranked[0]
            beat = f"; beat {ranked[1]['id']} ({ranked[1]['why']})" if len(ranked) > 1 else "; the only clip that shows the line"
            item.update(choice={"type": "asset", "asset": asset_hit.id, "kind": asset_hit.kind},
                        layout_mode="lower_stage",
                        reason=f"{asset_hit.kind.replace('_', ' ')} '{asset_hit.id}' shows the line: {top['why']}{beat}; "
                               f"it needs the lower_stage layout so the speaker stays visible (Phase 17 compositor)")
            unsure = [w for w in (["named by one word only"] if top["level"] == "partial" else [])
                      + ([f"the concept comes from the {concept['source']}, not a reviewed meaning"] if not concept["sure"] else [])]
            if unsure:
                item["fit"] = "uncertain: " + "; ".join(unsure)
            if set(cues) & DEICTIC and asset_hit.kind == "screen_recording":
                item["annotate"] = {"primitive": "annotation", "template": B.PRIMITIVES["annotation"],
                                    "data": {"shape": "ring", "label": "?", "at": span[0].id},
                                    "note": "point at the spot on the recording: fill label and place the ring"}
                confirm.append(f"{n['id']}: annotation on {asset_hit.id}: which spot, and its label")
        elif chain:
            from reels.qa.readcheck import count_words, need_seconds, primary_text

            words_on_screen = count_words(primary_text({"template": B.PRIMITIVES[chain[0]], "data": data_by[chain[0]]}))
            if words_on_screen:                          # text the viewer must read: how long it has to stay up
                item["min_hold_s"] = round(need_seconds(words_on_screen), 2)
            item.update(choice={"type": "primitive", "name": chain[0], "template": B.PRIMITIVES[chain[0]], "data": data_by[chain[0]]},
                        reason=f"{intent}: {chain[0].replace('_', ' ')} shows it" +
                               (f" (fallbacks: {', '.join(chain[1:])})" if len(chain) > 1 else ""))
            confirm += [f"{n['id']}: {c}" for c in conf_by[chain[0]]]
            if auto_notes.get(chain[0]):
                item["auto_filled"] = auto_notes[chain[0]]
        else:
            item.update(choice={"type": "face"}, reason="nothing in these words is showable: the face carries it")
        if meaning_notes:
            item["meaning"] = meaning_notes
        item["_conf"] = conf_by
        item["_data"] = data_by
        items.append(item)

    _name_screens(items, toks_of, glossary)
    _prioritise_codes(items, glossary, confirm)
    node_by = {n["id"]: n for n in nodes}
    from reels.plan import needs as N

    needs = N.detect(items, toks_of, story, pros)
    if qa:                                    # the last draft's QA findings come first: they were measured on screen
        from reels.plan import qa_feedback as QF

        for nid, extra in QF.visual_needs(qa, items).items():
            needs[nid] = extra + needs.get(nid, [])
    _apply_picks(items, picks_by_id, assets)
    gaps: list[dict] = []
    _lo, _hi = B.target_beats(total)
    _discover(items, needs, toks_of, node_by, pros, set((picks or {}).get("avoid") or []), gaps, assets, confirm,
              room=_hi - sum(1 for i in items if i["choice"]["type"] != "face"))
    rc = _recap(items, story, by_word, lambda w: _tokens([w], overrides, glossary)[0][1] if w else "")
    if rc:
        it = rc["node_item"]
        it.update(intent="recap", chain=["recap_pills"], score=1.4, layout_mode="full_bleed",
                  choice={"type": "primitive", "name": "recap_pills", "template": B.PRIMITIVES["recap_pills"], "data": rc["data"]},
                  reason="recap: the video's own parts as a closing list, each ticked on the idea")
        it["_conf"], it["_data"] = {"recap_pills": []}, {"recap_pills": rc["data"]}
        confirm.append(f"{rc['node']}: recap labels come from the emphasised word of each step: confirm or rename them")
    left = _by_engine(items, engine) if engine else []
    _restrain(items, total)
    _reoffer(items, assets or [])
    # A caption colour pop never evicts a picture: the emphasis words are this planner's own earlier pick, so counting
    # them made `plan build` drop a graphic on its second round (two-tutorials n03, the Play Store pill). The picture
    # wins; the caption under it stands down.
    fixed = [e for e in focal_events([], plan_inserts, times, segments, emphasis) if e["kind"] != "caption_pop"]
    for it in items:
        _clear_of(it, fixed, [(w.id, times[w.id][0]) for w in kept if it["from_word"] <= w.id <= it["to_word"]])
    _assign_zoom(items)
    for it in items:
        it.pop("_conf", None)
        it.pop("_data", None)
        if it["choice"]["type"] == "face":               # a graphic that went back to the face leaves no layout change behind
            it["layout_mode"] = "full_bleed"
            for k in ("graphic_start_s", "graphic_from_word"):
                it.pop(k, None)
    graphics = [i for i in items if i["choice"]["type"] != "face"]
    lo, hi = B.target_beats(total)
    persistent = _series_title(items, toks_of)
    requests = _requests(items, node_by, opts or {}, total, toks_of)
    for it in items:
        it["tier"] = _tier(it)
    if engine:
        persistent = [p for p in persistent if engine.allows("insert_template", p["template"])]
    from reels.plan.wordplay import meant_words

    from reels.ingest.diagnose import swallowed
    from reels.plan.wordplay import UNSURE_CONF as LOW_CONF

    stretched = {w.id for w in kept for a, _ in swallowed(kept) if w.start < a <= w.end}
    unsure = {w.id for w in kept if w.id not in overrides
              and ((w.conf is not None and w.conf < LOW_CONF) or w.id in stretched)}
    held = {nid for nid, spec in picks_by_id.items() if str(spec.get("use") or "") == "face"}
    wordplay = _wordplay(items, persistent, toks_of, segments, times, plan_inserts,
                         meant={n["id"]: meant_words(n.get("meaning")) for n in nodes}, unsure=unsure, held=held)
    if engine and not engine.allows("insert_template", "word-swap"):
        wordplay = []
    warnings = list(pick_warnings) + [p for i in items for p in i.get("override_problems") or []]
    used = {i["choice"].get("asset") for i in items}
    for aid in (opts or {}).get("must_include") or []:
        if aid not in used:
            warnings.append(f"must_include {aid}: no idea matched its tags, so it was not placed (add tags or name the idea in visual_overrides.json)")
    return {"qa": [c["message"] for c in qa or [] if c.get("lever") == "visuals"],
            "requests": requests, "warnings": warnings, "needs": needs, "gaps": gaps, "persistent": persistent, "wordplay": wordplay, "engine": left, "slug": story.get("slug"), "story_status": story.get("status", "draft"), "total_s": total, "target": [lo, hi],
            "items": items, "confirm": confirm, "count": len(graphics), "under_target": len(graphics) < lo,
            "coverage": coverage(items)}


def _wordplay(items: list[dict], persistent: list[dict], toks_of: dict, segments: list, times: dict,
              plan_inserts: list[dict] | None, meant: dict | None = None, unsure: set | None = None,
              held: set | None = None) -> list[dict]:
    """The words set large on every stretch no other picture holds (plan/wordplay.py)."""
    from reels.plan import wordplay as WP

    def span(a: str, b: str) -> tuple[float, float] | None:
        return (times[a][0], times[b][1]) if a in times and b in times else None

    busy = [span(i.get("graphic_from_word") or i["from_word"], i["to_word"]) for i in items if i["choice"]["type"] != "face"]
    busy += [span((p.get("data") or {}).get("at") or p["from_word"], p["to_word"]) for p in persistent]   # free until it enters
    busy += [span(i.get("from_word"), i.get("to_word")) for i in plan_inserts or [] if i.get("source") != "auto"]
    segment_of = {wid: s.id for s in segments for wid in s.word_ids}
    return WP.moments([(i["node"], toks_of.get(i["node"], [])) for i in items], times, segment_of,
                      [b for b in busy if b], meant=meant, unsure=unsure, held=held)


def _clamp_ats(data, first: str):
    """Word-timed moves that would fall before the graphic's (moved) first word start on that word instead."""
    if isinstance(data, dict):
        return {k: (first if k == "at" and isinstance(v, str) and v < first else _clamp_ats(v, first)) for k, v in data.items()}
    if isinstance(data, list):
        return [_clamp_ats(v, first) for v in data]
    return data


def _clear_of(it: dict, fixed: list[dict], word_starts: list[tuple[str, float]]) -> None:
    """Planner-side focal rule: move a graphic's entry to the first word that is at least FOCAL_WINDOW_S from every fixed
    attention grab (punch-in, caption pop, kinetic title); if no such word leaves a graphic worth showing, the idea
    goes back to the face, whose own punch-in or title carries the moment."""
    if it["choice"]["type"] == "face":
        return
    t0 = it["start"] + it.get("graphic_start_s", 0.0)
    if it.get("priority"):                      # a code the viewer must type keeps its word: the others make room
        return
    if it.get("graphic_start_s") and not it.get("graphic_from_word"):      # a face check-in: start on the next word
        first = next(((wid, t) for wid, t in word_starts if t >= t0), None)
        if first:
            it["graphic_from_word"], t0 = first
            it["graphic_start_s"] = round(t0 - it["start"], 2)
            if it["choice"]["type"] == "primitive":
                it["choice"]["data"] = _clamp_ats(it["choice"]["data"], first[0])
    hit = [e for e in fixed if abs(e["t"] - t0) < FOCAL_WINDOW_S]
    if not hit:
        return
    clear = lambda t: all(abs(e["t"] - t) >= FOCAL_WINDOW_S for e in fixed)
    new = next(((wid, t) for wid, t in word_starts if t > t0 and clear(t) and it["end"] - t >= MIN_GRAPHIC_S), None)
    what = ", ".join(sorted({e["kind"].replace("_", " ") for e in hit}))
    if new is None:
        it["choice"] = {"type": "face"}
        it["reason"] = f"a {what} at {hit[0]['t']:.1f} s already holds the eye and no later word leaves room for a graphic: the face keeps this idea"
        it.pop("graphic_start_s", None)
        it.pop("graphic_from_word", None)
        return
    wid, t = new
    it["graphic_start_s"] = round(t - it["start"], 2)
    it["graphic_from_word"] = wid
    if it["choice"]["type"] == "primitive":
        it["choice"]["data"] = _clamp_ats(it["choice"]["data"], wid)
    it["reason"] += f"; entry moved {t - t0:.1f} s to {t:.1f} s, clear of the {what} at {hit[0]['t']:.1f} s"


def yield_emphasis(doc: dict, emphasis: list[str], times: dict) -> tuple[list[str], list[str]]:
    """(kept, dropped): caption emphasis words that pop within FOCAL_WINDOW_S of a picture's entry give way to it, so the
    picture and the caption never ask for the eye in the same half second (the picture is the stronger statement)."""
    entries = [it["start"] + it.get("graphic_start_s", 0.0) for it in doc.get("items") or [] if it["choice"]["type"] != "face"]
    kept, dropped = [], []
    for wid in emphasis:
        t = (times.get(wid) or (None,))[0]
        (dropped if t is not None and any(abs(t - e) < FOCAL_WINDOW_S for e in entries) else kept).append(wid)
    return kept, dropped


def _name(it: dict) -> str | None:
    c = it["choice"]
    return c.get("name") if c["type"] == "primitive" else c.get("asset") if c["type"] == "asset" else None


def _by_engine(items: list[dict], engine) -> list[str]:
    """The Compatibility Engine's say on each idea's picture, before variety and restraint: a rejected picture gives way
    to the next one in the idea's chain, else to the face; a kinetic effect follows the reel's chosen one."""
    notes = []
    window = FOOTAGE_WINDOW
    for it in items:
        c = it["choice"]
        if c["type"] == "asset" and not it.get("manual") and hasattr(engine, "chose") and \
                any(t.get("id") == window for t in getattr(engine, "items", []) or []) and not engine.chose(window):
            # Footage plays in the window-below composition; a reel whose recipe took no such move has nowhere to put it.
            why = {x["id"]: x.get("why", "") for x in (engine.recipe or {}).get("left_out") or []}.get(window, "not chosen")
            notes.append(f"{it['node']}: {c['asset']} not used ({window}: {why})")
            it["choice"] = {"type": "face"}
            it["reason"] = f"the engine took no footage window for this reel ({why}): the face holds this idea"
            it["layout_mode"] = "full_bleed"
            continue
        if c["type"] == "asset" and hasattr(engine, "chose"):
            it["compat"] = (f"{window}: in this reel's recipe" if engine.chose(window)
                            else f"{window}: not judged for this reel")
        if c["type"] != "primitive":
            continue
        verdict = engine.judge("insert_template", c["template"])
        if verdict and verdict[0] not in (None, "unjudged"):
            it["compat"] = f"{verdict[0]}" + (f": {verdict[2]}" if len(verdict) > 2 and verdict[2] else "")
        if not engine.allows("insert_template", c["template"]):
            why = engine.judge("insert_template", c["template"])[2]
            alt = next((p for p in it["chain"] if p in it.get("_data", {}) and p != c["name"]
                        and engine.allows("insert_template", B.PRIMITIVES[p])), None)
            notes.append(f"{it['node']}: {c['name']} not used ({why})")
            if alt:
                c.update(name=alt, template=B.PRIMITIVES[alt], data=it["_data"][alt])
                it["reason"] += f"; the engine rejected the first picture, so {alt.replace('_', ' ')}"
            else:
                it["choice"] = {"type": "face"}
                it["reason"] = f"the engine rejected {c['name'].replace('_', ' ')}: the face holds this idea"
                continue
        c = it["choice"]
        if c["template"] == "kinetic-text" and (c.get("data") or {}).get("effect"):
            c["data"] = {**c["data"], "effect": engine.effect_for(c["data"]["effect"])}
    return notes


def beat_view(slug: str, doc: dict) -> str:
    """What the viewer sees, idea by idea (`reels beats`)."""
    lines = [f"# Beats: {slug}", "", "| time | idea | on screen | why |", "|---|---|---|---|"]
    for it in doc["items"]:
        c = it["choice"]
        what = "face" if c["type"] == "face" else c.get("name") or c.get("asset") or c["type"]
        lines.append(f"| {it['start']:.1f}-{it['end']:.1f} s | {it['role']} | {what} | {it.get('reason', '')} |")
    lines += ["", "## Rejected by the Compatibility Engine", ""]
    lines += [f"- {n}" for n in doc.get("engine") or []] or ["- nothing"]
    return "\n".join(lines)


def _restrain(items: list[dict], total: float) -> None:
    """Variety and restraint, applied in order: no primitive twice in a row, a ceiling on graphics, face check-ins.
    A new section (a multi-topic reel) starts fresh: the same picture type opening each topic is a motif, not a repeat."""
    prev, sec = None, None
    for it in items:
        if it.get("section") != sec:
            prev, sec = None, it.get("section")
        c = it["choice"]
        if c["type"] == "primitive" and c["name"] == prev and len(it["chain"]) > 1:
            alt = next(p for p in it["chain"] if p != prev)
            c.update(name=alt, template=B.PRIMITIVES[alt], data=it["_data"][alt])
            it["reason"] += f"; {prev.replace('_', ' ')} was just used, so {alt.replace('_', ' ')} instead"
        prev = _name(it)
    prev, sec = None, None
    for it in items:                                   # no alternative fits: the second one goes back to the face
        if it.get("section") != sec:
            prev, sec = None, it.get("section")
        name = _name(it)
        if name and name == prev:
            it["choice"] = {"type": "face"}
            it["reason"] = f"{name.replace('_', ' ')} would repeat back to back and nothing else fits: the face holds this idea"
            name = None
        prev = name
    lo, hi = B.target_beats(total)
    graphics = [i for i in items if i["choice"]["type"] != "face" and i["choice"].get("name") not in LIGHT]
    for it in [g for g in sorted(graphics, key=lambda x: (_keep(x), x["score"]))
               if not g.get("priority")][:max(0, len(graphics) - hi)]:
        it["choice"] = {"type": "face"}
        it["reason"] = "dropped: more graphics than the length carries (the weakest idea goes back to the face)"
    streak: list[dict] = []
    for it in items:
        if it["choice"]["type"] == "face":
            streak = []
            continue
        if it["choice"].get("name") in LIGHT:               # a small pill over a speaker who keeps eye contact is not a graphic run
            continue
        streak.append(it)
        if len(streak) <= B.MAX_RUN:
            continue
        if it["end"] - it["start"] - CHECK_IN_S >= MIN_GRAPHIC_S:
            it["graphic_start_s"] = CHECK_IN_S
            it["reason"] += f"; face check-in first ({CHECK_IN_S} s on the face, captions on)"
            streak = [it]
        else:                                           # too short for a check-in: the weakest of the three goes back to the face
            victim = min(streak, key=lambda x: (bool(x.get("priority")), _keep(x), x["score"], -x["start"]))
            victim["choice"] = {"type": "face"}
            victim["reason"] = "third graphic in a row and too short for a check-in: the face holds this idea (the weakest of the three)"
            streak = streak[streak.index(victim) + 1:]


def _reoffer(items: list[dict], assets: list) -> None:
    """A clip an earlier idea held but no longer shows (restraint or the engine sent that idea back to the face) goes to
    the next idea that ranked it and was refused only because it was taken. Never next to another graphic, so the
    restraint pass's runs and ceiling still hold (one picture left, one picture arrives)."""
    shown = {i["choice"]["asset"] for i in items if i["choice"]["type"] == "asset"}
    by_id = {a.id: a for a in assets}
    heavy = lambda i: i["choice"]["type"] != "face" and i["choice"].get("name") not in LIGHT
    for k, it in enumerate(items):
        wait = it.pop("_waiting", None)
        if not wait or it["choice"]["type"] != "face" or it.get("manual") or it.get("held"):
            continue
        if (k and heavy(items[k - 1])) or (k + 1 < len(items) and heavy(items[k + 1])):
            continue
        c = next((c for c in wait if c["id"] not in shown and c["id"] in by_id), None)
        if c is None:
            continue
        a = by_id[c["id"]]
        freed = next((i["node"] for i in items if any(x["id"] == a.id for x in i.get("candidates") or [])
                      and i is not it and i["choice"]["type"] == "face"), "an earlier idea")
        it.update(choice={"type": "asset", "asset": a.id, "kind": a.kind}, layout_mode="lower_stage",
                  reason=f"{a.kind.replace('_', ' ')} '{a.id}' shows the line: {c['why']}; it was {freed}'s pick, which "
                         f"went back to the face; it needs the lower_stage layout so the speaker stays visible")
        it["candidates"] = [{"id": c["id"], "why": c["why"]}]
        it["passed_over"] = [p for p in it.get("passed_over") or [] if p["id"] != a.id]
        unsure = (["named by one word only"] if c["level"] == "partial" else []) + \
                 ([] if c["sure"] else ["the concept is a draft, not a reviewed meaning"])
        if unsure:
            it["fit"] = "uncertain: " + "; ".join(unsure)
        shown.add(a.id)


def _assign_zoom(items: list[dict]) -> None:
    after_graphic = False
    for it in items:
        if it["choice"]["type"] == "face":
            it["zoom"] = ("slow push 1.00 -> 1.12 across the line" if it["role"] == "hook" else
                          "punch-in 1.18-1.22 on the first word" if after_graphic else "1.00")
            after_graphic = False if it["role"] != "hook" else after_graphic
        else:
            it["zoom"] = "1.00 (the graphic carries the moment)"
            after_graphic = True


def coverage(items: list[dict]) -> dict:
    """How much of the story has a picture, and how varied they are."""
    ideas = [i for i in items if i["role"] not in ("hook", "cta")]
    showable = [i for i in ideas if i["intent"] != "none"]
    shown = [i for i in showable if i["choice"]["type"] != "face"]
    names = [i["choice"].get("name") or i["choice"].get("asset") for i in items if i["choice"]["type"] != "face"]
    return {"family_names": sorted(set(names)), "ideas": len(ideas), "showable": len(showable), "with_picture": len(shown),
            "share_of_showable": round(len(shown) / len(showable), 2) if showable else 1.0,
            "families": len(set(names)), "graphics": len(names)}


# --- the pre-compose validator ---------------------------------------------------------------------------------------

def check(doc: dict, assets: list[Asset] | None = None, plan_inserts: list[dict] | None = None,
          times: dict | None = None, segments: list | None = None, emphasis: list[str] | None = None) -> dict:
    """Findings before anything renders: {risk: 0-10, level, errors: [], warnings: [], focal: [...]}.
    `plan_inserts` and `times` (word id -> (start, end) on the output clock) add the plan's own inserts to the focal check."""
    errors, warnings = [], []
    items = doc.get("items") or []
    by_asset = {a.id: a for a in (assets or [])}
    risk = 0.0
    prev = None
    shown_at: dict[str, str] = {}
    stage = AS.stage_box()
    for it in items:
        c = it["choice"]
        name = c.get("name") or c.get("asset") if c["type"] != "face" else None
        signals = " ".join(it.get("story") or [])
        if c["type"] != "face" and ("corrected by" in signals or "restates" in signals or "trimmable" in signals):
            (errors if "corrected by" in signals else warnings).append(
                f"{it['node']}: a picture on an idea the story holds back ({signals}): the face should carry it")
        if it.get("fit"):
            warnings.append(f"{it['node']}: {c.get('asset') or c.get('name')}: {it['fit']}; confirm it, or swap or reject "
                            "it in visual_overrides.json")
        dur = it["end"] - it["start"] - it.get("graphic_start_s", 0.0)
        if name and name == prev:
            risk += 2.0
            warnings.append(f"{it['node']}: {name} twice in a row")
        prev = name
        if c["type"] == "asset":
            if c["asset"] in shown_at:
                errors.append(f"{it['node']}: asset {c['asset']} already plays on {shown_at[c['asset']]}: a repeat reads as a loop")
            shown_at.setdefault(c["asset"], it["node"])
            if it["role"] == "payoff" or "surprise" in signals:
                warnings.append(f"{it['node']}: a footage window shrinks the speaker on a {it['role'] if it['role'] == 'payoff' else 'surprise'} beat")
            a = by_asset.get(c["asset"])
            if a is None:
                errors.append(f"{it['node']}: asset {c['asset']} is not in the library")
            else:
                for p in a.problems:
                    errors.append(f"{it['node']}: asset {a.id}: {p}")
                if not a.still and a.duration_s is not None and a.duration_s + 0.05 < dur:
                    errors.append(f"{it['node']}: asset {a.id} is {a.duration_s:.1f} s but the idea lasts {dur:.1f} s")
                kept_share, up = AS.fit(a.size, stage)
                if kept_share < 0.5 or up > 1.0:
                    warnings.append(f"{it['node']}: asset {a.id}: " + ("; ".join(
                        ([f"only {kept_share:.0%} survives the stage crop"] if kept_share < 0.5 else [])
                        + ([f"x{up} upscale on the stage: soft"] if up > 1.0 else []))))
            if it.get("layout_mode") not in ("lower_stage", "split_50_50", "cutout_foreground"):
                errors.append(f"{it['node']}: an asset must not sit full-bleed over the speaker (use lower_stage, split_50_50 or cutout_foreground)")
        if it.get("layout_mode") not in LAYOUTS:
            errors.append(f"{it['node']}: unknown layout_mode {it.get('layout_mode')!r}")
        if c["type"] == "primitive":
            moves = sum(1 for v in _ats(c.get("data")))
            if dur > STATIC_HOLD_S and moves < 2:
                risk += 1.0
                warnings.append(f"{it['node']}: {dur:.1f} s on one graphic with {moves} move(s): it will read as a slide")
        if it.get("min_hold_s") and dur + 0.05 < it["min_hold_s"]:
            risk += 1.0
            warnings.append(f"{it['node']}: its text needs {it['min_hold_s']} s to read but the idea leaves {dur:.1f} s")
        if "?" in repr(c.get("data", "")) and c["type"] == "primitive":
            warnings.append(f"{it['node']}: data still has '?' fields to fill before it can render")
    cov = doc.get("coverage") or coverage(items)
    uncovered = cov["showable"] - cov["with_picture"]
    if uncovered > 0:
        risk += min(3.0, 0.75 * uncovered)
        warnings.append(f"{uncovered} showable idea(s) have no picture")
    if cov["graphics"] >= 3 and cov["families"] < 2:
        risk += 2.0
        warnings.append("every picture is the same family: the reel will look like one slide repeated")
    if cov["graphics"] == 0 and cov["ideas"] >= 4:
        risk += 3.0
        warnings.append("no pictures at all: the reel is a talking head with captions")
    focal = focal_events(items, plan_inserts, times, segments, emphasis)
    for a, b in zip(focal, focal[1:]):
        if b["t"] - a["t"] < FOCAL_WINDOW_S and a["kind"] != b["kind"]:
            risk += 1.0
            warnings.append(f"focal pile-up at {a['t']:.1f} s: {a['kind']} and {b['kind']} within {FOCAL_WINDOW_S} s; stagger one of them")
    risk = round(min(risk, 10.0), 1)
    return {"risk": risk, "level": "high" if risk >= 6 else "medium" if risk >= 3 else "low",
            "errors": errors, "warnings": warnings, "focal": focal}


def _ats(data) -> list:
    out = []
    if isinstance(data, dict):
        for k, v in data.items():
            if k == "at" and v:
                out.append(v)
            else:
                out += _ats(v)
    elif isinstance(data, list):
        for v in data:
            out += _ats(v)
    return out


PUNCH_ZOOM = 1.15              # a segment zoom from here is a clean punch-in (below it, a push or no move)


def focal_events(items: list[dict], plan_inserts: list[dict] | None = None, times: dict | None = None,
                 segments: list | None = None, emphasis: list[str] | None = None) -> list[dict]:
    """Moments that each ask for the eye: a graphic entering, a punch-in, a kinetic title, a caption emphasis pop.
    With the plan's resolved `segments` the punch-ins are the real ones (zoom >= 1.15 at a cut) and `emphasis`
    (captions.emphasis word ids) gives the caption pops; without them the visual plan's own zoom notes stand in."""
    ev = []
    for it in items:
        t0 = it["start"] + it.get("graphic_start_s", 0.0)
        if it["choice"]["type"] != "face":
            ev.append({"t": t0, "kind": "graphic", "node": it["node"]})
        elif segments is None and str(it.get("zoom", "")).startswith("punch-in"):
            ev.append({"t": it["start"], "kind": "punch", "node": it["node"]})
    if segments is not None:
        t = 0.0
        for k, s in enumerate(segments):
            if k and (s.zoom or 1.0) >= PUNCH_ZOOM and getattr(s, "transition", "ease") != "flash":
                ev.append({"t": t, "kind": "punch", "node": s.id})
            t += s.duration
    for wid in emphasis or []:
        if times and wid in times:
            ev.append({"t": times[wid][0], "kind": "caption_pop", "node": wid})
    for ins in plan_inserts or []:
        if ins.get("template") == "kinetic-text" and times and ins.get("from_word") in times:
            ev.append({"t": times[ins["from_word"]][0], "kind": "kinetic", "node": ins.get("id", "")})
    return sorted(ev, key=lambda e: e["t"])


def markdown(slug: str, doc: dict, res: dict | None = None) -> str:
    cov = doc["coverage"]
    lines = [f"# Visual plan: {slug}", "",
             "Review each idea below: `visual_overrides.json` takes, per idea id, `use` (face | a primitive | asset:<id>), "
             "`reject` ([asset ids]) and `from_word` (so the entry follows its idea when the story is re-drafted).", "",
             f"Story: {doc['story_status']}. {doc['total_s']} s; target {doc['target'][0]}-{doc['target'][1]} graphics, proposed {doc['count']}. "
             f"{cov['with_picture']} of {cov['showable']} showable ideas have a picture; {cov['families']} picture famil{'y' if cov['families'] == 1 else 'ies'}.",
             "Review, fill the `?` fields, then add the chosen items to edit_plan.json `inserts`. Assets need the lower_stage layout (Phase 17).", ""]
    if doc.get("story_status") == "draft":
        lines += ["> The story is still a draft: review `analysis/story.json` first, the pictures follow its roles.", ""]
    if doc.get("qa"):
        lines += ["## Acting on the last draft's QA", ""] + [f"- {m}" for m in doc["qa"]] + [""]
    lines += ["Tiers: 1 drawn primitive or device, 2 library asset, 3 web stock (opt-in), 4 generated insert (opt-in), 5 the face or a layout shift.", "",
              "| idea | time | role | intent | picture | tier | layout |", "|---|---|---|---|---|---|---|"]
    for i in doc["items"]:
        c = i["choice"]
        pic = c.get("name") or c.get("asset") or "face"
        lines.append(f"| {i['node']} | {i['start']:.1f}-{i['end']:.1f} | {i['role']} | {i['intent']} | {pic} | {i.get('tier', '')} | {i['layout_mode']} |")
    lines.append("")
    for i in doc["items"]:
        c = i["choice"]
        lines.append(f"## {i['node']} {i['role']}: {c.get('name') or c.get('asset') or 'face'} ({i['start']:.1f}-{i['end']:.1f} s)")
        if i.get("said"):
            lines.append(f"- said: \"{i['said']}\" ({i['from_word']}..{i['to_word']})")
        lines.append(f"- why: {i['reason']}")
        if i.get("story"):
            lines.append(f"- story: {', '.join(i['story'])}")
        if i.get("concept"):
            k = i["concept"]
            lines.append(f"- looked for: \"{k['phrase']}\" (from the {k['source']}{'' if k['sure'] else ', a draft: confirm it'})")
        for k, cnd in enumerate(i.get("candidates") or []):
            lines.append(f"- {'picked' if k == 0 and c.get('asset') == cnd['id'] else 'runner-up'}: `{cnd['id']}`: {cnd['why']}"
                         + ("" if k == 0 and c.get("asset") == cnd["id"] else f" (swap: `\"{i['node']}\": {{\"use\": \"asset:{cnd['id']}\"}}`)"))
        for cnd in i.get("passed_over") or []:
            lines.append(f"- passed over: `{cnd['id']}`: {cnd['why']}")
        if i.get("held_back"):
            lines.append(f"- held back: {i['held_back']}")
        if i.get("story_pick"):
            lines.append(f"- picture type: {i['story_pick']}")
        if i.get("compat") and c.get("type") != "face":
            lines.append(f"- compatibility: {i['compat']}")
        if i.get("accepted"):
            lines.append(f"- fit: {i['accepted']}")
        if i.get("fit"):
            lines.append(f"- FIT {i['fit'].upper()[:9]}{i['fit'][9:]}: keep it (`\"{i['node']}\": {{\"accept\": true}}`), "
                         "swap or reject it")
        lines.append(f"- zoom: {i.get('zoom', '1.00')}")
        if i.get("min_hold_s"):
            lines.append(f"- keep it on screen at least {i['min_hold_s']} s (reading time for its text)")
        if i.get("graphic_from_word"):
            lines.append(f"- graphic enters on {i['graphic_from_word']} at {i['start'] + i['graphic_start_s']:.1f} s (use it as from_word)")
        if c["type"] == "primitive":
            lines.append(f"- template `{c['template']}`; data: `{c['data']}`")
        if i.get("annotate"):
            lines.append(f"- annotate: {i['annotate']['note']}")
        if i["chain"][1:]:
            lines.append(f"- fallbacks: {', '.join(i['chain'][1:])}")
        lines.append("")
    if doc["confirm"]:
        lines += ["## Needs confirmation", ""] + [f"- {c}" for c in doc["confirm"]] + [""]
    if doc.get("requests"):
        lines += ["## Pictures requested from outside the repo (nothing is downloaded or generated by the plan itself)", ""]
        for r in doc["requests"]:
            extra = f" queries: {', '.join(r['queries'])}." if r.get("queries") else ""
            lines.append(f"- {r['node']}: tier {r['tier']} {r['kind'].replace('_', ' ')}: {r['status']}.{extra} {r.get('why', '')}")
            if r.get("confirm"):
                lines.append(f"  - confirm: {r['confirm']}")
        lines.append("")
    for w in doc.get("warnings") or []:
        lines.append(f"- warning: {w}")
    disc = [i for i in doc["items"] if i.get("discovered") and i["choice"]["type"] != "face"]
    if disc:
        lines += ["## Discovered from the content (no template was named)", ""]
        lines += [f"- {i['node']}: need `{i['discovered']['need']}` ({i['discovered']['evidence']}) -> {i['choice']['name']}" for i in disc] + [""]
    auto = [i for i in doc["items"] if i.get("auto_filled") and i["choice"]["type"] != "face"]
    if auto:
        lines += ["## Filled from the transcript (veto any in `visual_overrides.json`)", ""]
        lines += [f"- {i['node']}: {note}" for i in auto for note in i["auto_filled"]] + [""]
    manual = [i for i in doc["items"] if i.get("manual")]
    if manual:
        lines += ["## Manual overrides applied", ""] + [f"- {i['node']}: {i['reason']}" for i in manual] + [""]
    if doc.get("gaps"):
        lines += ["## Capability gaps (a need no drawn picture could serve)", ""]
        for g in doc["gaps"]:
            opts = ", ".join(x for x in (("library: " + ", ".join(g["ladder"]["library"])) if g["ladder"]["library"] else "",
                                         "web (needs your approval): " + ", ".join(g["ladder"]["web"]["queries"]) if g["ladder"].get("web") else "",
                                         f"device {g['device']} (Phase 9)" if g.get("device") else "", "a new template") if x)
            lines.append(f"- {g['node']}: {g['need']} ({g['evidence']}); tried {', '.join(g['tried']) or 'none (reel already busy here)'}. Options: {opts}")
        lines.append("")
    if doc.get("persistent"):
        lines += ["## Persistent (stays on screen over its span; not counted as a graphic)", ""]
        for pe in doc["persistent"]:
            lines.append(f"- `{pe['id']}` template `{pe['template']}` {pe['from_word']}..{pe['to_word']}: data `{pe['data']}`. {pe['reason']}")
        lines.append("")
    if res:
        lines += [f"## Pre-compose check: slideshow risk {res['risk']}/10 ({res['level']})", ""]
        lines += [f"- ERROR {e}" for e in res["errors"]] + [f"- {w}" for w in res["warnings"]]
        if not (res["errors"] or res["warnings"]):
            lines.append("- clean")
        lines.append("")
    return "\n".join(lines)
