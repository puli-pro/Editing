"""`reels semantics <slug>`: what each idea MEANS, as data the planners read before they read keywords.

Audit 2026-12-15: every planner chose pictures from keyword cues (`tap`, `card`, `bank`) found in the transcript. In a
Telugu-English reel that picks words, not meaning: the UI rows of two-tutorials read "App" and "Credit" where the
speaker meant "Pay on Credit", and a stock search had no English query unless someone typed one. The Story Graph
already holds Claude's reading of each idea (`claim`, in English); this layer turns that reading into fields a picture
can be built from:

    analysis/semantics.json
    {"status": "draft" | "reviewed", "source": "claim" | "model", "nodes": {
        "n04": {"show": "ui" | "flow" | "code" | "stock" | "text" | "face" | null,
                "ui_steps": [{"do": "tap" | "type" | "button" | "open", "label": "Pay on Credit"}, ...],
                "entities": ["Housing", "credit card", "landlord"],
                "key_items": ["HSF100"],
                "stock_query": "paying rent online",
                "why": "one line: what the viewer should understand here"}}}

Code measures, Claude judges: `draft` reads the reviewed story claims (Claude's words) and the brief's glossary; Claude
reviews the file like the story and sets `status: reviewed`. An optional model pass (`--model [claude|gemini]`, needs
the `anthropic` package and ANTHROPIC_API_KEY, or the `google-genai` package and GEMINI_API_KEY / GOOGLE_API_KEY, in
.env) writes the same file from the transcript for unattended runs. Every field is
optional: a planner that finds nothing here falls back to its keyword reading, so an old project plans as before.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

SHOW = ("ui", "flow", "code", "stock", "text", "face")
DO = ("tap", "type", "button", "open")
VERB_DO = {"tap": "tap", "click": "tap", "select": "tap", "choose": "tap", "pick": "tap", "press": "tap",
           "enter": "type", "type": "type", "fill": "type", "input": "type", "add": "type",
           "open": "open", "launch": "open", "go": "open",
           "turn off": "tap", "turn on": "tap", "switch off": "tap", "switch on": "tap", "disable": "tap",
           "enable": "tap", "toggle": "tap",
           "pay": "button", "submit": "button", "proceed": "button", "confirm": "button", "send": "button"}
ARTICLES = re.compile(r"^(?:the|a|an|your|my|our|this|that|in|on|to|into|at)\s+", re.I)
CODE = re.compile(r"\b[A-Z]{2,}[0-9]{2,}[A-Z0-9]*\b")
GENERIC = {"app", "the app", "it", "this", "that", "screen", "page", "option", "button", "details", "them", "here", "there"}
STOCKY = ("real_world_broll",)


def _label(phrase: str) -> str:
    p = phrase.strip(" .:;!?\"'")
    for _ in range(3):
        p = ARTICLES.sub("", p)
    p = re.split(r"\s+(?:and|then|so|to|which|that|from|with|for)\s+", p, maxsplit=1)[0]
    words = p.split()[:4]
    keep_case = lambda w: w if (w.isupper() or any(c.isdigit() for c in w)) else w[:1].upper() + w[1:]
    small = {"on", "of", "in", "to", "for", "and", "or", "the", "a"}
    return " ".join(keep_case(w) if k == 0 or w.lower() not in small else w.lower() for k, w in enumerate(words))


def steps_from(claim: str) -> list[dict]:
    """UI steps in the order the claim says them: "open the app, tap Pay on Credit, choose tuition fee"."""
    text = re.sub(r"^\s*step\s*\d+\s*[:.-]\s*", "", str(claim), flags=re.I)
    out: list[dict] = []
    for clause in re.split(r"[,;]|\bthen\b|\band then\b|\band\b(?=\s+(?:" + "|".join(VERB_DO) + r")\b)", text, flags=re.I):
        m = re.match(r"\s*(" + "|".join(sorted(VERB_DO, key=len, reverse=True)) + r")\b\s*(.*)", clause or "", re.I)
        if not m:
            continue
        verb, rest = m.group(1).lower(), m.group(2).split(":")[0]
        do = VERB_DO[verb]
        parts = [x for x in re.split(r"\s+and\s+", rest) if x.strip()]
        if do == "tap" and len(parts) > 1 and all(len(x.split()) <= 4 for x in parts):
            out += [{"do": do, "label": _label(x)} for x in parts if _label(x).lower() not in GENERIC]
            continue
        lab = _label(rest)
        if do == "button":
            lab = lab if lab and lab.lower() not in GENERIC and len(lab.split()) <= 2 else verb.capitalize()
            if verb == "pay" and lab.lower() not in ("pay",) and rest.strip():
                lab = "Pay"
        if not lab or lab.lower() in GENERIC:
            if do == "open":
                continue
            if do != "button":
                continue
        out.append({"do": do, "label": lab})
    return out[:6]


def _entities(claim: str, glossary: tuple) -> list[str]:
    from reels.plan.beats import ENTITIES

    low = claim.lower()
    out: list[str] = []
    for g in glossary or ():
        g = str(g)
        if g and g[:1].isupper() and not CODE.fullmatch(g) and re.search(r"\b" + re.escape(g.lower()) + r"\b", low):
            out.append(g)
    for m in re.finditer(r"\b(credit card|debit card|[a-z]+)\b", low):
        t = m.group(1)
        if t in ENTITIES or t in ("credit card", "debit card"):
            if t not in [o.lower() for o in out] and not (t in ("credit", "card") and "credit card" in out):
                out.append(t)
    return out[:4]


def draft(story: dict, glossary: tuple = ()) -> dict:
    """A first reading from the story's claims (Claude's words) and the glossary; Claude reviews it."""
    nodes: dict[str, dict] = {}
    codes = {str(g).upper() for g in glossary or () if CODE.fullmatch(str(g).upper())}
    for n in story.get("nodes") or []:
        claim = str(n.get("claim", ""))
        steps = steps_from(claim)
        said = [c for c in CODE.findall(claim) if c.upper() in codes or not codes]
        # "enter the code" with one code in the brief: that code is the item to feature.
        if not said and len(codes) == 1 and re.search(r"\b(code|coupon|promo)\b", claim, re.I):
            said = list(codes)
        keys = list(dict.fromkeys(said + [c for c in codes if c.lower() in claim.lower()]))
        steps = [s for s in steps if not (keys and s["do"] == "type" and s["label"].lower() in ("code", "coupon", "promo code"))]
        ents = _entities(claim, glossary)
        show = None
        if n.get("role") in ("hook", "cta", "aside"):
            show = "face"
        elif keys:
            show = "code"
        elif len([s for s in steps if s["do"] != "open"]) >= 2 or (n.get("need") == "demo" and steps):
            show = "ui"
        elif n.get("visual_need") in STOCKY:
            show = "stock"
        m = {"show": show, "ui_steps": steps, "entities": ents, "key_items": keys,
             "stock_query": str(n.get("broll_query") or ""), "why": claim[:120]}
        nodes[n["id"]] = {k: v for k, v in m.items() if v not in (None, "", [])}
    return {"status": "draft", "source": "claim", "nodes": nodes}


def validate(doc: dict) -> list[str]:
    errs: list[str] = []
    if doc.get("status") not in ("draft", "reviewed"):
        errs.append("status must be draft or reviewed")
    for nid, m in (doc.get("nodes") or {}).items():
        if m.get("show") is not None and m["show"] not in SHOW:
            errs.append(f"{nid}: show must be one of {', '.join(SHOW)}")
        for s in m.get("ui_steps") or []:
            if s.get("do") not in DO or not str(s.get("label", "")).strip():
                errs.append(f"{nid}: each ui step needs do ({', '.join(DO)}) and a label")
        q = m.get("stock_query")
        if q and not re.fullmatch(r"[A-Za-z0-9 ,'-]{3,80}", str(q)):
            errs.append(f"{nid}: stock_query must be a short English phrase (stock sites do not search Telugu)")
    return errs


def path(project) -> Path:
    return project.analysis / "semantics.json"


def load(project) -> dict | None:
    p = path(project)
    if not p.exists():
        return None
    doc = json.loads(p.read_text(encoding="utf-8"))
    return None if validate(doc) else doc


def merge(story: dict, doc: dict | None) -> dict:
    """The story with each idea's meaning attached (`n["meaning"]`); a stock query fills an empty `broll_query`, and a
    `show: stock` marks the idea as needing real-world footage when the story left it open."""
    if not doc:
        return story
    out = []
    for n in story.get("nodes") or []:
        m = (doc.get("nodes") or {}).get(n["id"])
        if m:
            n = {**n, "meaning": {**m, "_status": doc.get("status", "draft")}}
            if m.get("stock_query") and not n.get("broll_query"):
                n["broll_query"] = m["stock_query"]
            if m.get("show") == "stock" and n.get("visual_need") in (None, "face_only"):
                n["visual_need"] = "real_world_broll"
                n.setdefault("visual_why", m.get("why") or "the meaning layer asks for real-world footage")
        out.append(n)
    return {**story, "nodes": out}


def apply(cands: list[dict], meaning: dict | None, toks: list) -> tuple[list[dict], list[str]]:
    """Candidate pictures corrected by meaning: UI rows take the labels the speaker meant, a key item becomes the code
    pill, flow boxes take the named things. Returns (cands, notes). Keyword candidates stay when meaning is silent."""
    from reels.plan import beats as B

    if not meaning:
        return cands, []
    notes: list[str] = []
    ids = [i for i, _, _ in toks]
    by = {c["primitive"]: c for c in cands}
    steps = [s for s in meaning.get("ui_steps") or [] if s.get("do") != "open"]
    if steps:
        ui = by.get("ui_mockup")
        taps = list((ui or {}).get("data", {}).get("taps") or [])
        if ui is None and (meaning.get("show") == "ui") and len(steps) >= 2 and len(ids) >= 3:
            ui = {"primitive": "ui_mockup", "score": 1.6 + 0.4 * len(steps), "cues": [], "confirm": [],
                  "data": {"taps": [], "domain": "app"}}
            cands.append(ui)
        if ui is not None:
            # The meaning's order wins; the spoken tap words give the timing. More steps than tap words: the rest are
            # spread over the words after the last tap, so each lands on speech, never past the idea.
            ats = [t["at"] for t in taps][:len(steps)]
            extra = len(steps) - len(ats)
            if extra > 0:
                pool = [w for w in ids if not ats or w > ats[-1]] or ids
                if ats:
                    pool = pool or ids
                # evenly over the words left in the idea, so each step lands on speech with time to read it
                ats += [pool[min(len(pool) - 1, max(0, round((j + 1) * len(pool) / (extra + 1)) - 1))] for j in range(extra)]
            # A step lands where its label is said ("ట్యూషన్" -> Tuition Fee), in order; else on the timing above.
            said, last = [], ""
            for k, st_ in enumerate(steps):
                keys_ = {w.lower() for w in re.findall(r"[A-Za-z]{3,}", st_["label"])} - {"the", "and", "for"}
                hit = next((wid for wid, t, _ in toks if wid > last and B.cue_of(t) in keys_), None)
                said.append(hit)
                last = hit or last
            ats = sorted(ats)[:len(steps)]
            ats = [h if h and (k == 0 or not said[k - 1] or h > said[k - 1]) else a for k, (h, a) in enumerate(zip(said, ats))]
            new = []
            for s, at in zip(steps, ats):
                t = {"row": s["label"], "at": at}
                if s["do"] in ("type", "button"):
                    t["do"] = s["do"]
                new.append(t)
            ui["data"] = {**ui["data"], "taps": new,
                          "rows": list(dict.fromkeys(t["row"] for t in new if t.get("do") != "button")) or ["?"]}
            ui["score"] = max(ui["score"], 1.6 + 0.4 * len(new))
            ui["confirm"] = []
            notes.append("ui rows from the meaning: " + " > ".join(s["label"] for s in steps))
    keys = meaning.get("key_items") or []
    if keys:
        pill = by.get("code_or_search_pill")
        hit = next((w for w, t, raw in toks if keys[0].lower().startswith(re.sub(r"[^a-z0-9]", "", t.lower())[:3] or "~")), None)
        if pill is None and len(ids):
            pill = {"primitive": "code_or_search_pill", "score": 2.8, "cues": [keys[0].lower()], "confirm": [],
                    "data": {"kind": "code", "text": keys[0], "at": hit or ids[0]}}
            cands.append(pill)
        elif pill.get("data", {}).get("kind") == "code":
            pill["data"] = {**pill["data"], "text": keys[0]}
            pill["confirm"] = []
        notes.append(f"code from the meaning: {keys[0]}")
    ents = [e for e in meaning.get("entities") or [] if B.ENTITIES.get(e.lower()) != "rupee"]
    flow = by.get("flow_diagram")
    if flow and len(ents) == len(flow["data"].get("nodes") or []) >= 2:
        flow["data"] = {**flow["data"], "nodes": [{**nd, "label": ents[k][:1].upper() + ents[k][1:]}
                                                  for k, nd in enumerate(flow["data"]["nodes"])]}
        notes.append("flow boxes from the meaning: " + " > ".join(ents[:len(flow['data']['nodes'])]))
    want = {"ui": "ui_mockup", "code": "code_or_search_pill", "flow": "flow_diagram"}.get(meaning.get("show") or "")
    if want and want in {c["primitive"] for c in cands}:
        top = max(c["score"] for c in cands)
        for c in cands:
            if c["primitive"] == want:
                c["score"] = max(c["score"], top + 0.1)
    return sorted(cands, key=lambda c: -c["score"]), notes


def markdown(slug: str, doc: dict) -> str:
    lines = [f"# Meaning: {slug}", "", f"Status: **{doc.get('status')}** (source: {doc.get('source')}). "
             "Review each idea: what to show, the exact UI labels in order, the codes, an English stock query; "
             "then set `\"status\": \"reviewed\"`.", "",
             "| idea | show | ui steps | entities | key items | stock query |", "|---|---|---|---|---|---|"]
    for nid, m in (doc.get("nodes") or {}).items():
        steps = " > ".join(f"{s['do']} {s['label']}" for s in m.get("ui_steps") or [])
        lines.append(f"| {nid} | {m.get('show') or '-'} | {steps or '-'} | {', '.join(m.get('entities') or []) or '-'} | "
                     f"{', '.join(m.get('key_items') or []) or '-'} | {m.get('stock_query') or '-'} |")
    return "\n".join(lines) + "\n"


# ---- optional model pass -------------------------------------------------------------------------------------------

MODEL = "claude-opus-5-5"            # kept for callers that read it: the Claude default
MODELS = {"claude": MODEL, "gemini": "gemini-3.8-flash"}
PROVIDERS = tuple(MODELS)
KEYS = {"claude": ("ANTHROPIC_API_KEY",), "gemini": ("GEMINI_API_KEY", "GOOGLE_API_KEY")}
SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["nodes"],
    "properties": {"nodes": {"type": "array", "items": {
        "type": "object", "additionalProperties": False,
        "required": ["id", "show", "ui_steps", "entities", "key_items", "stock_query", "why"],
        "properties": {
            "id": {"type": "string"},
            "show": {"type": "string", "enum": list(SHOW)},
            "ui_steps": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                                    "required": ["do", "label"],
                                                    "properties": {"do": {"type": "string", "enum": list(DO)},
                                                                   "label": {"type": "string"}}}},
            "entities": {"type": "array", "items": {"type": "string"}},
            "key_items": {"type": "array", "items": {"type": "string"}},
            "stock_query": {"type": "string"},
            "why": {"type": "string"}}}}}}
PROMPT = """You plan the pictures of a short vertical tutorial video. For each idea below you get its role, the
editor's English summary (claim) and the spoken words (Telugu, English or mixed). Say what the viewer should SEE:
- show: ui (an app screen demo), flow (money or data moving between things), code (a code to type), stock (real-world
  footage), text (one key phrase), face (the speaker carries it).
- ui_steps: the on-screen steps in order, with the exact labels the speaker names (e.g. "Pay on Credit"); do is tap,
  type (a field filled in), button (the final press) or open. Never invent labels the speaker did not say.
- entities: named things (apps, banks, people) in English. key_items: exact codes or numbers to feature.
- stock_query: 2-5 English words for stock footage when show is stock, else "".
- why: one line on what the viewer should understand. Keep hook and call-to-action ideas on the face."""


def pick_provider(asked: str | None = None, env=None) -> str:
    """Which model writes the meaning: the one asked for (`--model gemini`), else REELS_MEANING_PROVIDER in .env,
    else the first provider whose API key is set (Claude before Gemini)."""
    env = os.environ if env is None else env
    asked = (asked or "").strip().lower()
    if asked in ("", "auto"):
        asked = (env.get("REELS_MEANING_PROVIDER") or "").strip().lower()
    if asked in ("", "auto"):
        asked = next((p for p in PROVIDERS if any(env.get(k) for k in KEYS[p])), "")
        if not asked:
            raise RuntimeError("the model pass needs ANTHROPIC_API_KEY (Claude) or GEMINI_API_KEY (Gemini) in .env "
                               "(or use the claim draft)")
    if asked not in PROVIDERS:
        raise RuntimeError(f"unknown model provider {asked!r}: use one of {', '.join(PROVIDERS)}")
    return asked


def _ask_claude(user: str, model: str, client=None) -> str:
    if client is None:
        try:
            import anthropic
        except ImportError as exc:
            raise RuntimeError("the Claude model pass needs the anthropic package: `uv sync --all-extras` "
                               "(or use the claim draft)") from exc
        client = anthropic.Anthropic()
    msg = client.messages.create(
        model=model, max_tokens=16000, thinking={"type": "adaptive"}, output_config={
            "effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}},
        system=PROMPT, messages=[{"role": "user", "content": user}])
    if msg.stop_reason == "refusal":
        raise RuntimeError("the model declined; use the claim draft")
    return next((b.text for b in msg.content if b.type == "text"), "{}")


def _ask_gemini(user: str, model: str, client=None) -> str:
    if client is None:
        try:
            from google import genai
        except ImportError as exc:
            raise RuntimeError("the Gemini model pass needs the google-genai package: `uv sync --all-extras` "
                               "(or use the claim draft)") from exc
        key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if not key:
            raise RuntimeError("the Gemini model pass needs GEMINI_API_KEY (or GOOGLE_API_KEY) in .env")
        client = genai.Client(api_key=key)
    resp = client.models.generate_content(
        model=model, contents=user,
        config={"system_instruction": PROMPT, "response_mime_type": "application/json",
                "response_json_schema": SCHEMA})
    text = getattr(resp, "text", None)
    if not text:
        cand = (getattr(resp, "candidates", None) or [None])[0]
        why = getattr(cand, "finish_reason", None) or getattr(getattr(resp, "prompt_feedback", None), "block_reason", None)
        raise RuntimeError(f"Gemini returned no text (reason: {why}); use the claim draft")
    return text


def model_draft(story: dict, spoken: dict[str, str], glossary: tuple, client=None, provider: str | None = None,
                model: str | None = None) -> dict:
    """The same file from a model, for unattended runs. Claude (anthropic package + ANTHROPIC_API_KEY) or Gemini
    (google-genai package + GEMINI_API_KEY / GOOGLE_API_KEY); `pick_provider` chooses when `provider` is None.
    REELS_MEANING_MODEL in .env overrides the model id."""
    if provider is None and client is not None:
        provider = "gemini" if hasattr(client, "models") and not hasattr(client, "messages") else "claude"
    provider = pick_provider(provider)
    model = model or os.environ.get("REELS_MEANING_MODEL") or MODELS[provider]
    ideas = [{"id": n["id"], "role": n.get("role"), "claim": n.get("claim", ""), "spoken": spoken.get(n["id"], "")}
             for n in story.get("nodes") or []]
    user = json.dumps({"glossary": list(glossary or ()), "ideas": ideas}, ensure_ascii=False)
    ask = _ask_gemini if provider == "gemini" else _ask_claude
    text = ask(user, model, client)
    data = json.loads(text)
    nodes = {}
    for m in data.get("nodes") or []:
        nid = m.pop("id", None)
        if nid:
            nodes[nid] = {k: v for k, v in m.items() if v not in (None, "", [])}
    doc = {"status": "draft", "source": "model", "model": f"{provider}:{model}", "nodes": nodes}
    errs = validate(doc)
    if errs:
        raise RuntimeError("the model's reading did not validate: " + "; ".join(errs[:3]))
    return doc
