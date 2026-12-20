"""`reels phrases <slug>`: the Phrase Map, speech heard as an editor hears it (analysis/phrases.json).

Captions treat speech as a stream of words cut into cards. An editor hears PHRASES: a breath group of two to seven words
that lands as one thought, with one word it turns on. In the four references the creator chose (2026-12-20) the phrase,
not the caption card, is the unit of design: one hero word set three to five times larger than the rest, the other
words kept small around it as one lockup, its place and face chosen per phrase. This module finds the phrases and what
each word does in its phrase; plan/speech_design.py decides how each phrase looks and where it goes.

Per phrase:
  words      every kept word with its TIER: hero (the word the phrase turns on), support (a content word), whisper (a
             grammar word: kept, small) or drop (a filler: never set)
  hero       the hero's word id, or None when no word earns it (the phrase then stays in the caption band)
  job        what the phrase is for, from the Story Graph role of its idea (hook, claim, step, proof, turn, payoff...)
  form       what kind of phrase it is: statement, question, list, number, name, parallel, repetition, sound_word,
             drawn_out, aside, callback, payoff, quote (idiom and quote are Claude's call on review)
  tags       what it is ABOUT, from library/playbook/speech_grammar.yaml meaning_tags (writing, tender, warning)
  feeling    the Story Graph's viewer effect first, else how it was said (louder: conviction, quieter: calm)
  uncertain  a word the transcript is unsure of: the phrase is never set large

Code measures, Claude judges: the draft comes from the transcript, prosody, story and semantics; Claude reviews it
(heroes, forms, feeling) and sets `status: reviewed`. A reviewed map is never overwritten. Every time is a word ID.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from reels.paths import find_repo_root

VERSION = 1
GRAMMAR = "library/playbook/speech_grammar.yaml"
TIERS = ("hero", "support", "whisper", "drop")
FORMS = ("statement", "question", "list", "number", "name", "parallel", "repetition", "sound_word", "drawn_out", "aside",
         "callback", "payoff", "quote", "idiom")
FEELINGS = ("neutral", "conviction", "calm", "warning", "awe", "intrigue", "tenderness")
EDGE = ".,!?\"'“”‘’:;()-–—…"
SENTENCE_END = (".", "?", "!", "…", "।")


@lru_cache(maxsize=4)
def _grammar_at(path: str) -> dict:
    from reels.project import load_yaml

    return load_yaml(Path(path)) or {}


def grammar(repo: Path | None = None) -> dict:
    return _grammar_at(str((repo or find_repo_root()) / GRAMMAR))


def plain(text: str) -> str:
    return str(text).strip(EDGE).lower()


def _lex(g: dict, key: str) -> set[str]:
    v = (g.get("lexicon") or {}).get(key) or []
    if isinstance(v, dict):
        return {plain(x) for vals in v.values() for x in vals or []}
    return {plain(x) for x in v}


def is_number(text: str) -> bool:
    from reels.render.captions_ass import NUMBER_WORDS

    p = plain(text)
    return any(ch.isdigit() for ch in p) or p in NUMBER_WORDS


def tags_of(texts: list[str], g: dict) -> list[str]:
    """Meaning tags whose words open any word here (a stem match, so "writing" and Telugu endings both count)."""
    out = []
    words = [plain(t) for t in texts]
    for tag, stems in ((g.get("lexicon") or {}).get("meaning_tags") or {}).items():
        st = [plain(s) for s in stems or [] if plain(s)]
        if any(w == s or (len(s) >= 3 and w.startswith(s)) for w in words for s in st):
            out.append(tag)
    return out


def _stem(p: str) -> str:
    return re.sub(r"(ing|ed|es|s)$", "", p) if len(p) > 4 and p.isascii() else p


# --- breaking speech into phrases ------------------------------------------------------------------------------------

def _breaks(tw: list, pros: dict, node_of: dict, g: dict) -> list[list]:
    """Split the timeline words into breath groups: never across an idea's edge, a sentence end or a real pause."""
    ph = g.get("phrase") or {}
    gap_s, pause_s = float(ph.get("break_gap_s", 0.22)), float(ph.get("break_pause_s", 0.35))
    groups, cur = [], []
    for k, w in enumerate(tw):
        cur.append(w)
        nxt = tw[k + 1] if k + 1 < len(tw) else None
        if nxt is None:
            break
        end = (w.text.rstrip("\"'”’)").endswith(SENTENCE_END) or w.text.rstrip().endswith(",") and len(cur) >= 3 or node_of.get(w.id) != node_of.get(nxt.id)
               or nxt.start - w.end >= gap_s or ((pros.get(w.id) or {}).get("pause_after") or 0) >= pause_s)
        if end:
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    out = []
    function = _lex(g, "function")
    for grp in groups:
        for part in _split_anaphora(grp, function):
            out += _split_long(part, pros, int(ph.get("max_words", 7)), function)
    return out


def _split_anaphora(grp: list, function: set[str]) -> list[list]:
    """"gang lo okadu gang tho okadu": the opening word comes round again, so the speaker is building a parallel. Each
    limb is its own phrase (the references set each limb on its own beat)."""
    if len(grp) < 4:
        return [grp]
    first = plain(grp[0].text)
    if not first or first in function:
        return [grp]
    for i in range(2, len(grp) - 1):
        if plain(grp[i].text) == first:
            return [grp[:i]] + _split_anaphora(grp[i:], function)
    return [grp]


def _split_long(grp: list, pros: dict, max_words: int, function: set[str]) -> list[list]:
    """A run longer than a glance splits where the speaker breathes most, never after a grammar word ("of the | car")."""
    if len(grp) <= max_words:
        return [grp]
    best, at = -1.0, len(grp) // 2
    for i in range(1, len(grp)):
        if min(i, len(grp) - i) < 2:
            continue
        gap = grp[i].start - grp[i - 1].end + float((pros.get(grp[i - 1].id) or {}).get("pause_after") or 0) * 0.5
        score = gap + (0.0 if plain(grp[i - 1].text) in function else 0.08) + (0.1 if grp[i - 1].text.endswith(",") else 0.0)
        score -= abs(i - len(grp) / 2) * 0.004                    # even halves read better than a 6 + 2 split
        if score > best:
            best, at = score, i
    return _split_long(grp[:at], pros, max_words, function) + _split_long(grp[at:], pros, max_words, function)


def _merge_short(groups: list[list], node_of: dict, g: dict, strong: set[str]) -> list[list]:
    """A phrase too quick to read joins a neighbour inside the same idea; a strong single word may stand alone."""
    ph = g.get("phrase") or {}
    min_s, max_words, min_words = float(ph.get("min_s", 0.5)), int(ph.get("max_words", 7)), int(ph.get("min_words", 2))
    out: list[list] = []
    for grp in groups:
        short = (grp[-1].end - grp[0].start) < min_s or len(grp) < min_words
        alone = len(grp) == 1 and grp[0].id in strong
        if short and not alone and out and node_of.get(out[-1][-1].id) == node_of.get(grp[0].id) \
                and len(out[-1]) + len(grp) <= max_words and not out[-1][-1].text.rstrip("\"'”’").endswith(SENTENCE_END):
            out[-1] = out[-1] + grp
        else:
            out.append(grp)
    # a short phrase still alone joins the NEXT phrase when that keeps it inside one idea
    final: list[list] = []
    k = 0
    while k < len(out):
        grp = out[k]
        short = (grp[-1].end - grp[0].start) < min_s and not (len(grp) == 1 and grp[0].id in strong)
        if short and k + 1 < len(out) and node_of.get(grp[-1].id) == node_of.get(out[k + 1][0].id) \
                and len(grp) + len(out[k + 1]) <= max_words:
            final.append(grp + out[k + 1])
            k += 2
            continue
        final.append(grp)
        k += 1
    return final


# --- the map ---------------------------------------------------------------------------------------------------------

def draft(words: list, segments: list, overrides: dict | None, glossary: tuple, story: dict | None,
          prosody: dict | None = None, semantics: dict | None = None, emphasis: list | None = None,
          mode: str = "english", repo: Path | None = None) -> dict:
    """The Phrase Map for the kept words. `emphasis` = the plan's caption picks (captions.emphasis)."""
    from reels.plan.prosody import by_id
    from reels.plan.story import in_slip, superseded
    from reels.render.captions_ass import caption_text, timeline_words

    g = grammar(repo)
    overrides = overrides or {}
    tw = [w for w in timeline_words(segments, words, overrides) if w.text.strip()]
    if not tw:
        return {"version": VERSION, "status": "draft", "mode": mode, "phrases": []}
    by_word = {w.id: w for w in words}
    pros = by_id(prosody)
    nodes = (story or {}).get("nodes") or []
    node_of: dict[str, str] = {}
    for w in tw:
        node_of[w.id] = next((n["id"] for n in nodes if n.get("from_word", "") <= w.id <= n.get("to_word", "")), "")
    node_by = {n["id"]: n for n in nodes}
    payoff_ids = {n.get("payoff_id") for n in nodes if n.get("payoff_id")}
    slipped = in_slip(story)
    slips = set(superseded(story))
    function, filler = _lex(g, "function"), _lex(g, "filler")
    sounds, questions = _lex(g, "sound_words"), _lex(g, "question")
    gloss = {plain(x) for x in glossary}
    gloss |= {plain(part) for x in glossary if len(str(x).split()) > 1 for part in str(x).split() if len(plain(part)) >= 3}
    node_emph = {e for n in nodes for e in n.get("emphasis") or []}
    picked = set(emphasis or [])
    meant = _meant(semantics)
    hero_cfg = g.get("hero") or {}
    weights = hero_cfg.get("scores") or {}
    min_conf = float(hero_cfg.get("min_conf", 0.55))

    def shown(w) -> str:                       # what the burned captions show, without a trailing comma or full stop
        t = caption_text(w.text, mode, glossary)
        return t.rstrip(",.;:…") or t

    def signals(w) -> list[str]:
        p = plain(shown(w))
        raw_p = plain(w.raw or w.text)
        pr = pros.get(w.id) or {}
        sig = []
        if w.id in node_emph:
            sig.append("story")
        if is_number(shown(w)) or is_number(w.raw or ""):
            sig.append("number")
        if p in gloss or raw_p in gloss:
            sig.append("glossary")
        if w.id in picked:
            sig.append("pick")
        if p in meant or raw_p in meant:
            sig.append("meaning")
        if pr.get("stress"):
            sig.append("stress")
        if pr.get("pitch_peak"):
            sig.append("pitch_peak")
        if pr.get("lengthened") or re.search(r"([a-z])\1\1", p):
            sig.append("lengthened")
        if pr.get("after_pause"):
            sig.append("after_pause")
        if len(p) >= 5 and p not in function:
            sig.append("content_long")
        return sig

    strong = {w.id for w in tw if {"story", "number", "glossary", "lengthened"} & set(signals(w))
              or plain(shown(w)) in sounds}
    groups = _merge_short(_breaks(tw, pros, node_of, g), node_of, g, strong)

    phrases, heroes_seen = [], {}
    for k, grp in enumerate(groups):
        texts = [shown(w) for w in grp]
        node = node_by.get(node_of.get(grp[0].id, ""), {})
        role = node.get("role") or ""
        rows, best = [], None
        uncertain = False
        for w, text in zip(grp, texts):
            p = plain(text)
            conf = getattr(by_word.get(w.id), "conf", None)
            low = conf is not None and conf < min_conf
            uncertain = uncertain or low
            if p in filler:
                tier = "drop"
            elif p in function or (len(p) <= 2 and not is_number(text)):
                tier = "whisper"
            else:
                tier = "support"
            sig = signals(w) if tier == "support" or is_number(text) else []
            if plain(text) in heroes_seen and heroes_seen[plain(text)] < k - 2:
                sig.append("callback")
            score = sum(float(weights.get(s, 0)) for s in sig) + min(max(float((pros.get(w.id) or {}).get("rel_db") or 0), 0), 6) / 12
            rows.append({"id": w.id, "text": text, "tier": tier, "why": "+".join(sig)})
            if tier != "drop" and not low and sig and (best is None or score > best[0]):
                best = (score, len(rows) - 1)
        hero, hero_words = None, []
        # A phrase holding a word the transcript is unsure of stays in the band: set as a design, a wrong small word
        # is as visible as a wrong hero.
        if best and best[0] >= 1.0 and not slipped(grp[0].id) and not uncertain:
            hero = rows[best[1]]["id"]
            rows[best[1]]["tier"] = "hero"
            heroes_seen.setdefault(plain(rows[best[1]]["text"]), k)
            hero_words = _name_span(rows, best[1], glossary)
        forms = _forms(rows, texts, grp, role, node, payoff_ids, pros, sounds, questions, gloss, g)
        pr_rows = [pros.get(w.id) or {} for w in grp]
        feeling = _feeling(node, pr_rows, tags_of(texts, g), forms, g)
        phrases.append({
            "id": f"p{k + 1:03d}", "from_word": grp[0].id, "to_word": grp[-1].id, "text": " ".join(texts),
            "node": node.get("id"), "job": role or None, "hero": hero, "hero_words": hero_words, "words": rows,
            "form": forms, "tags": tags_of(texts, g), "feeling": feeling,
            "slip": bool(slipped(grp[0].id) or node.get("id") in slips), "uncertain": uncertain,
            "start": round(grp[0].start, 2), "end": round(grp[-1].end, 2),
            "pause_after": round(groups[k + 1][0].start - grp[-1].end, 2) if k + 1 < len(groups) else None,
        })
    _cross_phrase_forms(phrases)
    return {"version": VERSION, "status": "draft", "mode": mode, "phrases": phrases}


def _name_span(rows: list[dict], i: int, glossary: tuple) -> list[str]:
    """The hero plus the words that make one name with it ("Gang Leader"): a name is set whole, never half large."""
    ps = [plain(r["text"]) for r in rows]
    for name in sorted(glossary, key=lambda n: -len(str(n).split())):
        parts = [plain(x) for x in str(name).split()]
        if len(parts) < 2:
            continue
        for a in range(max(0, i - len(parts) + 1), min(i, len(rows) - len(parts)) + 1):
            if ps[a:a + len(parts)] == parts:
                return [r["id"] for r in rows[a:a + len(parts)]]
    return [rows[i]["id"]]


def _meant(semantics: dict | None) -> set[str]:
    """Words the meaning layer named (entities, key items, labels): they are what the idea is about."""
    out: set[str] = set()
    for m in ((semantics or {}).get("nodes") or {}).values():
        for key in ("entities", "key_items", "labels", "things"):
            for v in m.get(key) or []:
                for part in str(v.get("text") if isinstance(v, dict) else v).split():
                    if len(plain(part)) >= 3:
                        out.add(plain(part))
    return out


def _forms(rows, texts, grp, role, node, payoff_ids, pros, sounds, questions, gloss, g) -> list[str]:
    forms = []
    ps = [plain(t) for t in texts]
    if any(t.rstrip("\"'”’").endswith("?") for t in texts) or (ps and ps[0] in questions):
        forms.append("question")
    if any(is_number(t) for t in texts):
        forms.append("number")
    if any(p in gloss for p in ps):
        forms.append("name")
    if role == "step" or (ps and ps[0] in {"first", "second", "third", "next", "finally", "one", "two", "three"}):
        forms.append("list")
    if any(p in sounds for p in ps):
        forms.append("sound_word")
    if any((pros.get(w.id) or {}).get("lengthened") or re.search(r"([a-z])\1\1", p) for w, p in zip(grp, ps)):
        forms.append("drawn_out")
    if role == "aside":
        forms.append("aside")
    if role == "payoff" or node.get("id") in payoff_ids:
        forms.append("payoff")
    if any(t[:1] in "\"“‘" or t[-1:] in "\"”’" for t in texts if t):
        forms.append("quote")
    stems = [_stem(p) for p, r in zip(ps, rows) if r["tier"] in ("support", "hero")]
    if len(stems) != len(set(stems)):
        forms.append("repetition")
    if any("callback" in r["why"] for r in rows):
        forms.append("callback")
    return forms or ["statement"]


def _cross_phrase_forms(phrases: list[dict]) -> None:
    """Parallel phrases ("one in the gang, one with the gang") open the same way; a word said again is a repetition."""
    for a, b in zip(phrases, phrases[1:]):
        wa = [plain(r["text"]) for r in a["words"] if r["tier"] != "drop"]
        wb = [plain(r["text"]) for r in b["words"] if r["tier"] != "drop"]
        if wa and wb and wa[0] == wb[0] and abs(len(wa) - len(wb)) <= 2 and a["node"] == b["node"]:
            for p in (a, b):
                if "parallel" not in p["form"]:
                    p["form"] = [f for f in p["form"] if f != "statement"] + ["parallel"]


def _feeling(node: dict, pr_rows: list[dict], tags: list[str], forms: list[str], g: dict) -> str:
    fc = g.get("feeling") or {}
    eff = (fc.get("from_effect") or {}).get(node.get("viewer_effect") or "")
    if "warning" in tags:
        return "warning"
    if "tender" in tags:
        return "tenderness"
    if eff in FEELINGS:
        return eff
    if "question" in forms:
        return "intrigue"
    rel = [float(r.get("rel_db") or 0) for r in pr_rows if r]
    mean = sum(rel) / len(rel) if rel else 0.0
    if mean >= float(fc.get("loud_db", 2.0)):
        return "conviction"
    if mean <= float(fc.get("quiet_db", -2.5)):
        return "calm"
    return "neutral"


# --- checking, storing, reading --------------------------------------------------------------------------------------

def validate(doc: dict, words: list | None = None) -> list[str]:
    errs = []
    if not isinstance(doc, dict) or not isinstance(doc.get("phrases"), list):
        return ["phrases.json needs a `phrases` list"]
    if doc.get("status") not in ("draft", "reviewed"):
        errs.append("status must be draft or reviewed")
    ids = {w.id for w in words} if words else None
    last = ""
    for p in doc["phrases"]:
        pid = p.get("id", "?")
        a, b = p.get("from_word"), p.get("to_word")
        if not (isinstance(a, str) and isinstance(b, str) and a <= b):
            errs.append(f"{pid}: from_word and to_word must be word IDs in order")
            continue
        if a <= last:
            errs.append(f"{pid}: phrases overlap or run out of order")
        last = b
        if ids is not None and (a not in ids or b not in ids):
            errs.append(f"{pid}: {a}..{b} are not transcript words")
        rows = p.get("words") or []
        tiers = [r.get("tier") for r in rows]
        if any(t not in TIERS for t in tiers):
            errs.append(f"{pid}: word tiers must be {', '.join(TIERS)}")
        if tiers.count("hero") > 1:
            errs.append(f"{pid}: one hero per phrase (two heroes say nothing is the point)")
        if p.get("hero") and p["hero"] not in [r.get("id") for r in rows if r.get("tier") == "hero"]:
            errs.append(f"{pid}: hero {p['hero']} must be a word of the phrase with tier hero")
        if (p.get("hero") is None) != ("hero" not in tiers):
            errs.append(f"{pid}: `hero` and the hero tier disagree")
        bad = [f for f in p.get("form") or [] if f not in FORMS]
        if bad:
            errs.append(f"{pid}: unknown form {', '.join(bad)}")
        if p.get("feeling") not in FEELINGS:
            errs.append(f"{pid}: feeling must be one of {', '.join(FEELINGS)}")
        hw = p.get("hero_words") or []
        if p.get("hero") and hw and (p["hero"] not in hw or not set(hw) <= {r.get("id") for r in rows}):
            errs.append(f"{pid}: hero_words must be words of the phrase and include the hero")
        if p.get("hero") and (p.get("slip") or p.get("uncertain")):
            errs.append(f"{pid}: a corrected slip or an unsure word is never set large; clear the hero")
    return errs


def path(project) -> Path:
    return project.analysis / "phrases.json"


def load(project) -> dict | None:
    p = path(project)
    if not p.exists():
        return None
    doc = json.loads(p.read_text(encoding="utf-8"))
    return None if validate(doc) else doc


def write(project, doc: dict) -> Path:
    out = path(project)
    project.write_json(out, doc)
    (project.analysis / "phrases.md").write_text(markdown(project.slug, doc), encoding="utf-8")
    return out


def markdown(slug: str, doc: dict) -> str:
    lines = [f"# Phrase Map: {slug} ({doc.get('status', 'draft')})", "",
             "Each phrase is one design: the HERO word set large, the rest small around it. `-` = stays in the caption "
             "band. Review heroes, forms and feeling in phrases.json, then set status reviewed.", "",
             "| phrase | words | hero | job | form | feeling |", "|---|---|---|---|---|---|"]
    for p in doc.get("phrases") or []:
        shown = " ".join(f"**{r['text']}**" if r["tier"] == "hero" else f"~{r['text']}~" if r["tier"] == "drop"
                         else r["text"] for r in p["words"])
        hero = next((r["text"] for r in p["words"] if r["tier"] == "hero"), "-")
        flags = (" (slip)" if p.get("slip") else "") + (" (unsure)" if p.get("uncertain") else "")
        lines.append(f"| {p['id']} {p['start']:.1f}s | {shown} | {hero}{flags} | {p.get('job') or ''} | "
                     f"{', '.join(p.get('form') or [])} | {p.get('feeling')} |")
    return "\n".join(lines) + "\n"


def summary(doc: dict) -> str:
    ps = doc.get("phrases") or []
    heroes = sum(1 for p in ps if p.get("hero"))
    forms: dict[str, int] = {}
    for p in ps:
        for f in p.get("form") or []:
            forms[f] = forms.get(f, 0) + 1
    top = ", ".join(f"{n} {f}" for f, n in sorted(forms.items(), key=lambda kv: -kv[1])[:5])
    return f"{len(ps)} phrases, {heroes} with a hero; {top}"


def build(project, plan: dict, result, words: list) -> dict:
    """The draft from everything already on disk (prosody, story, semantics, caption picks)."""
    from reels.plan import prosody as P
    from reels.plan import semantics as S
    from reels.plan import story as ST
    from reels.plan.schema import caption_mode, overrides_for
    from reels.render.run import _glossary

    brief = project.brief()
    mode = caption_mode(plan, brief.get("speech_language"), brief.get("caption_mode"))
    return draft(words, result.segments, overrides_for(plan, mode), _glossary(project), ST.load(project),
                 P.load(project), S.load(project), (plan.get("captions") or {}).get("emphasis"), mode)


def run(project, redraft: bool = False) -> tuple[dict, bool]:
    """(map, written). A reviewed map is kept; a draft is refreshed so it follows the current cut."""
    from reels.plan.load import load_and_validate, load_words

    current = load(project)
    if current and current.get("status") == "reviewed" and not redraft:
        return current, False
    plan, result, _, _ = load_and_validate(project)
    doc = build(project, plan, result, load_words(project))
    if current == doc:
        return current, False
    write(project, doc)
    return doc, True
