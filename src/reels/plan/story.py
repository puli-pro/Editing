"""`reels story <slug>`: the Story Graph, what each stretch of the kept speech is FOR (analysis/story.json).

Phase 15. The beat planner used to cut 4-6 s windows by the clock; a window knows nothing about the idea the speaker
is making. The Story Graph names the ideas first, so pictures, zooms and sound can follow the story:

  node = {id, role, from_word, to_word, claim, emphasis: [word ids], need}
  role: hook (the promise that stops the scroll) | claim (a point) | step (one move in a how-to) |
        proof (a number, a result, an example) | turn (a reveal or contrast: "but", "actually") | cta (the ask) |
        setup (context before the point: who, where, the situation) | payoff (the answer to the hook's open loop) |
        aside (a personal remark the face carries; never a graphic)
        Story spines that are not tutorials (stories, reveals, interviews) need setup, payoff and aside; every
        planner reads a role through core_role(), so a new role is never an unknown one downstream.
  hook_formula (hook only): curiosity_gap | contrarian | result_first | callout | loss_aversion | mid_action
  open_loop_id / payoff_id: a node that raises a question and the LATER node that answers it (by node id)
  energy_target: fast_hook | build | valley | peak | tight_ending | loop_ending (the delivery this idea should get)
  need: what the viewer should SEE: face | demo | metric | list | contrast | none (free text allowed for Claude)

Narrative understanding (2026-12-19, all optional; a graph without them reads exactly as before through the
helpers `links_of`, `importance_of`, `viewer_effect_of`, so every planner works on old graphs):
  links: [{type, to, why?}]: how this idea relates to an EARLIER idea (`to` is an earlier node id, so links never
         dangle forward): contradicts (a belief, then the turn) | proves (claim -> evidence) | answers (question ->
         answer) | explains (statement -> why) | exemplifies (statement -> a case of it) | results_from (step ->
         result) | delivers (promise -> delivery) | restates (says an earlier idea again) | corrects (the speaker
         fixes a slip: the earlier idea's wrong value must not reach the screen) | refines (narrows it) | qualifies
         (limits it: "but only if"). corrects / refines / qualifies / restates continue a thought (pacing never reads
         them as a new idea). A hook's open loop stays open_loop_id/payoff_id; an `answers`/`delivers` link back to
         the hook also pays it (qa hook payoff). The draft reads them in context: plan/story_reading.py.
  importance: core (never trimmed: hook, the turn, essential proof, payoff, cta, a brief must_keep) | supporting |
         trimmable (a restatement or a removable aside). A core idea that loses its emphasis word, or keeps under
         70% of its meaningful words (fillers and function words do not count), is an error.
  viewer_effect: what the idea should do to the VIEWER: curiosity | surprise | clarity | reassurance | urgency.
         Not the speaker's delivery (that is energy_target, checked against prosody). Pacing, only where it is SET
         (an unset effect changes nothing, except surprise, the role turn's default): curiosity holds the framing,
         surprise flashes (once per dwell), clarity glides calmly, reassurance lands on the open frame, urgency cuts
         straight into the ask. None of them adds a punch-in. The draft sets it only where the idea's job shows it.
  section: a short topic name, only for multi-topic videos; a change between two named sections is a topic shift.
         The draft proposes sections (story_reading.draft_sections) and marks each boundary uncertain.
  uncertain: [field, ...] what the draft (or Claude) could not decide from the words: role | claim | links |
         importance | viewer_effect | boundaries. Recorded instead of invented; `story --check` lists them. On a
         reviewed graph a field left uncertain is deliberate (the words do not say), so QA counts it, never nags.

Division of labour (the project principle): code MEASURES (sentence edges from pauses and segment ends, stressed
words from prosody, cue words for a first-guess role); Claude JUDGES (reads the draft, fixes roles, writes the claim
in the speaker's meaning, picks the emphasis); the validator below checks the result against the transcript. A draft
is marked `"status": "draft"`; Claude sets `"reviewed"` after editing. Planning uses either, a draft is only less sure.

Language-agnostic: boundaries come from times, cues reuse the beat planner's Telugu-aware cue reading.
"""
from __future__ import annotations

import json
from pathlib import Path

ROLES = ("hook", "claim", "step", "proof", "turn", "cta", "setup", "payoff", "aside")
# How a planner that only knows the tutorial grammar should read the wider roles.
CORE_ROLE = {"setup": "claim", "payoff": "proof", "aside": "claim"}


def core_role(role: str | None) -> str:
    return CORE_ROLE.get(str(role or ""), str(role or ""))
NEEDS = ("face", "demo", "metric", "list", "contrast", "none")
# What KIND of picture the idea wants, apart from any template name (Phase 16.7). Claude refines the draft's guess:
#   face_only: emotion, a personal hook, a punchline (graphics would hurt intimacy)   structured_graphic: steps, numbers, a comparison, a UI
#   real_world_broll: a tangible scene or object that is SAID (battery draining, a bank counter)   custom_diagram: a metaphor no template draws
#   layout_shift: the speaker moves (split screen, cutout, reframe): Phase 17
VISUAL_NEEDS = ("face_only", "structured_graphic", "real_world_broll", "custom_diagram", "layout_shift")
HOOK_FORMULAS = ("curiosity_gap", "contrarian", "result_first", "callout", "loss_aversion", "mid_action")
ENERGY = ("fast_hook", "build", "valley", "peak", "tight_ending", "loop_ending")
LINK_TYPES = ("contradicts", "proves", "answers", "explains", "results_from", "delivers", "restates",
              "corrects", "refines", "qualifies", "exemplifies")
# Two links from one idea to the same earlier idea that cannot both be true.
CONFLICTING_LINKS = ({"restates", "contradicts"}, {"restates", "proves"}, {"restates", "answers"},
                     {"corrects", "contradicts"}, {"corrects", "proves"}, {"corrects", "restates"},
                     {"qualifies", "contradicts"}, {"refines", "contradicts"})
# Links that continue the idea they point to (same thought, said again, narrowed, limited or fixed): pacing never
# reads them as a new idea.
CONTINUES = ("restates", "corrects", "refines", "qualifies")
IMPORTANCE = ("core", "supporting", "trimmable")
VIEWER_EFFECTS = ("curiosity", "surprise", "clarity", "reassurance", "urgency")
UNCERTAIN_FIELDS = ("role", "claim", "links", "importance", "viewer_effect", "boundaries", "section")
# What an idea does to the viewer when nobody said otherwise (the role's usual job).
DEFAULT_EFFECT = {"hook": "curiosity", "turn": "surprise", "proof": "reassurance", "payoff": "reassurance",
                  "cta": "urgency", "claim": "clarity", "step": "clarity", "setup": "clarity"}
CORE_ROLES = ("hook", "turn", "payoff", "cta")
KEEP_SHARE = 0.7                    # a core idea keeping less of its CONTENT words in the cut has lost its meaning
# Words whose loss never changes what an idea means: spoken fillers and short function words. Trimming them is
# ordinary tightening, so the core-idea check does not count them (validation 2026-12-19).
NON_CONTENT = frozenset({"um", "uh", "umm", "uhh", "hmm", "erm", "like", "basically", "literally", "actually", "just",
                         "really", "okay", "yeah", "know", "mean", "right", "you", "the", "and", "but", "so", "that",
                         "this", "is", "are", "was", "it's", "its", "for", "with", "then", "very", "kind", "sort",
                         "నే", "సో", "ఇక", "ఆ", "అన్", "అంటే", "అయితే"})
RESTATE_SHARE = 0.6                 # this share of an idea's content words already said earlier = a restatement
MIN_NODE_S = 2.0
MIN_TURN_S = 1.0          # a speaker turn (line change on a shot cut) ends an idea from this length
TAIL_S = 1.2              # shorter than this before a hard boundary: part of the idea before it
JUMP_S = 2.0              # a cut that drops this much of the recording ends the idea before it
TURN_SLACK_S = 0.05
MAX_NODE_S = 9.0
HOOK_WINDOW_S = 4.0
MAX_EMPHASIS = 2
TURN_WORDS = {"but", "actually", "however", "instead", "except", "unless", "mistake", "wrong", "secret", "truth"}
PROOF_WORDS = {"percent", "%", "rupees", "free", "zero", "discount", "result", "results", "saved", "save"}


def links_of(node: dict) -> list[dict]:
    return [x for x in node.get("links") or [] if isinstance(x, dict) and x.get("type") in LINK_TYPES and x.get("to")]


def superseded(story: dict | None) -> dict[str, str]:
    """{slip id: id of the idea that corrects it}. A slip's words may stay in the cut (the creator's call), but nothing
    may present them as fact: no emphasis, no word set large, no picture or value graphic built from them."""
    return {x["to"]: n["id"] for n in (story or {}).get("nodes") or [] for x in links_of(n) if x["type"] == "corrects"}


def in_slip(story: dict | None):
    """A test word id -> True when the word sits inside a corrected slip (the same from_word..to_word reading every
    plan step uses)."""
    by = {n["id"]: n for n in (story or {}).get("nodes") or []}
    spans = [(by[s]["from_word"], by[s]["to_word"]) for s in superseded(story) if s in by]
    return lambda wid: any(a <= wid <= z for a, z in spans)


def importance_of(node: dict) -> str:
    """The editing priority: the reviewed value, else what the role and the brief imply."""
    if node.get("importance") in IMPORTANCE:
        return node["importance"]
    if node.get("must_keep") or node.get("role") in CORE_ROLES:
        return "core"
    if any(x["type"] == "restates" for x in links_of(node)):
        return "trimmable"
    return "supporting"


def viewer_effect_of(node: dict) -> str | None:
    return node["viewer_effect"] if node.get("viewer_effect") in VIEWER_EFFECTS else DEFAULT_EFFECT.get(node.get("role"))


def _content(text: str) -> set[str]:
    return {t for t in _toks(text) if len(t) > 3}


def draft_relations(nodes: list[dict], total_s: float = 0.0) -> None:
    """First-guess links, role fixes, importance, viewer effect and sections, read in context by
    `plan/story_reading.py`. Every link and section the draft adds is marked uncertain: context makes a relation
    likely, only reading the meaning confirms it."""
    from reels.plan import story_reading as R

    for i, n in enumerate(nodes):
        links, unsure = list(n.get("links") or []), set(n.get("uncertain") or [])
        prev = nodes[i - 1] if i else None
        toks = R.words(n.get("claim", ""))
        link, role = (None, None) if n["role"] in ("hook", "cta") else R.read_relation(n, prev, nodes[:i], toks)
        if link and not any(x["to"] == link["to"] and x["type"] == link["type"] for x in links):
            links.append(link)
            if role and role != n["role"]:
                n["role"] = role
                n["need"] = "metric" if role == "proof" else "face"
                n["visual_need"] = "structured_graphic" if role == "proof" else "face_only"
            unsure.discard("role") if role or link["type"] != "contradicts" else None
            if link["type"] == "corrects":                      # the slip: its value must not reach the screen
                slip = next(m for m in nodes if m["id"] == link["to"])
                if slip["role"] in ("hook", "cta") or slip.get("must_keep"):
                    slip["uncertain"] = sorted(set(slip.get("uncertain") or []) | {"claim"}, key=UNCERTAIN_FIELDS.index)
                else:
                    slip["importance"] = "trimmable"
                    slip["uncertain"] = sorted(set(slip.get("uncertain") or []) | {"importance"}, key=UNCERTAIN_FIELDS.index)
        mine = R.stems(n.get("claim", ""))
        if not links and n["role"] not in ("hook", "cta", "payoff") and len(mine) >= 3:
            for m in nodes[1:i]:
                if m["role"] != "hook" and len(mine & R.stems(m.get("claim", ""))) >= RESTATE_SHARE * len(mine):
                    links.append({"type": "restates", "to": m["id"], "why": "most of its word stems were already said there"})
                    break
        if any(x["type"] == "restates" for x in links) and n["role"] not in CORE_ROLES:
            n["importance"] = "trimmable"
            unsure.add("importance")
        if links:
            n["links"] = links
            unsure.add("links")
        n.setdefault("importance", importance_of(n))
        if unsure:
            n["uncertain"] = [f for f in UNCERTAIN_FIELDS if f in unsure]
    for n in nodes:
        if (eff := _evident_effect(n)) is not None:
            n.setdefault("viewer_effect", eff)
    names = R.draft_sections(nodes, total_s)
    if names:
        for k, (n, name) in enumerate(zip(nodes, names)):
            n["section"] = name
            if k and names[k - 1] != name:
                n["uncertain"] = [f for f in UNCERTAIN_FIELDS if f in set(n.get("uncertain") or []) | {"section"}]


def _evident_effect(n: dict) -> str | None:
    """A viewer effect only where the idea's job makes it evident; the rest stay unset (no effect on every idea)."""
    types = {x["type"] for x in links_of(n)}
    if n.get("role") == "hook":
        return "curiosity"
    if n.get("role") == "cta":
        return "urgency"
    if n.get("role") == "payoff" or types & {"proves", "results_from", "answers", "delivers"}:
        return "reassurance"
    if "contradicts" in types:
        return "surprise"
    if types & {"corrects", "refines", "qualifies", "explains", "exemplifies"}:
        return "clarity"
    return None


def _cue_sets():
    from reels.plan import beats as b
    return b


def draft(words: list, segments: list, overrides: dict | None = None, glossary: tuple = (),
          prosody: dict | None = None, shots: dict | None = None) -> dict:
    """A first-guess graph from the kept words: sentence nodes, a role guess per node, stressed words as emphasis.

    Boundaries (measured, never typed): a pause or a segment end once the idea is long enough; always at a reorder seam
    and at a skip (the cut drops JUMP_S or more of the recording: the thought before it ended there); and, with
    `shots` (analysis/shots.json), at a turn: the transcript's line changes where the footage cuts to a new shot,
    which in dialogue is usually a new speaker. A tiny leftover before a hard boundary joins the idea it ends."""
    from reels.plan.inserts import output_times
    from reels.plan.prosody import by_id
    from reels.render.loanwords import to_english

    b = _cue_sets()
    overrides = overrides or {}
    by_word = {w.id: w for w in words}
    kept = [by_word[wid] for s in segments for wid in s.word_ids if wid in by_word]
    if not kept:
        return {"status": "draft", "total_s": 0.0, "nodes": []}
    times = output_times(segments, words)
    pros = by_id(prosody)
    seg_ends = {s.word_ids[-1] for s in segments if s.word_ids}
    # A reorder seam (the next kept word comes from another take, or from earlier in this one) always ends an idea,
    # so no idea spans two places in the recording.
    tpos = {w.id: i for i, w in enumerate(words)}
    seams = {a.word_ids[-1] for a, b2 in zip(segments, segments[1:]) if a.word_ids and b2.word_ids
             and (a.source != b2.source or tpos.get(b2.word_ids[0], 0) < tpos.get(a.word_ids[-1], 0))}
    # A skip: the next segment starts JUMP_S or more later in the same recording. Whatever was said in between is
    # gone, so the idea before the cut ends there (a small cut inside a thought, an "um", stays inside the idea).
    skips = {a.word_ids[-1] for a, b2 in zip(segments, segments[1:]) if a.word_ids and b2.word_ids
             and a.word_ids[-1] in by_word and b2.word_ids[0] in by_word and a.source == b2.source
             and by_word[b2.word_ids[0]].start - by_word[a.word_ids[-1]].end >= JUMP_S}
    hard = seams | skips
    from reels.ingest import shots as shots_mod

    shots = shots or {}

    def turn(w, nxt) -> bool:
        """The transcript's line changes across a cut in the footage: a new shot, usually a new speaker."""
        if nxt is None or w.segment == nxt.segment or w.source != nxt.source:
            return False
        cuts = shots_mod.cuts_for(shots, w.source)
        return bool(cuts) and shots_mod.shot_index(cuts, w.end - TURN_SLACK_S) != shots_mod.shot_index(cuts, nxt.start + TURN_SLACK_S)

    def shown(w) -> str:
        return (overrides.get(w.id) or to_english(w.text, glossary) or w.text).strip(".,!?\"'")

    groups, cur = [], []
    for k, w in enumerate(kept):
        cur.append(w)
        nxt = kept[k + 1] if k + 1 < len(kept) else None
        dur = times[cur[-1].id][1] - times[cur[0].id][0]
        gap = times[nxt.id][0] - times[w.id][1] if nxt else 0.0
        stop = w.id in seg_ends or gap >= 0.35
        if nxt is None or w.id in hard or (stop and dur >= MIN_NODE_S) or dur >= MAX_NODE_S \
                or (turn(w, nxt) and dur >= MIN_TURN_S):
            groups.append(cur)
            cur = []
    # A leftover too short to be an idea ("No offense." before a skip, the last words of the reel) joins the idea it
    # ends, unless a hard boundary separates them.
    merged: list[list] = []
    for g in groups:
        short = times[g[-1].id][1] - times[g[0].id][0] < TAIL_S
        if merged and short and (g[-1].id in hard or g is groups[-1]) and merged[-1][-1].id not in hard:
            merged[-1] = merged[-1] + g
        else:
            merged.append(g)
    groups = merged
    groups = [part for g in groups for part in _repair_parts(g, shown)]

    nodes = []
    for k, g in enumerate(groups):
        toks = [b.cue_of(p) for w in g for p in (shown(w).lower().split() or [shown(w).lower()])]
        cues = set(toks)
        start = times[g[0].id][0]
        last = k == len(groups) - 1
        if start < HOOK_WINDOW_S and k == 0:
            role, need = "hook", "face"
        elif last and cues & b.CTA_WORDS:
            role, need = "cta", "face"
        elif cues & TURN_WORDS:
            role, need = "turn", "contrast"
        elif any(t.replace("%", "").isdigit() for t in toks) or cues & PROOF_WORDS:
            role, need = "proof", "metric"
        elif cues & (b.STEP_WORDS | b.UI_VERBS):
            role, need = "step", "demo"
        else:
            role, need = "claim", "face"
        guessed = role == "claim"                       # no cue word matched: the role is a default, not a reading
        stressed = sorted((w for w in g if pros.get(w.id, {}).get("stress")),
                          key=lambda w: -pros[w.id]["rel_db"])[:MAX_EMPHASIS]
        nodes.append({"id": f"n{k + 1:02d}", "role": role, "from_word": g[0].id, "to_word": g[-1].id,
                      "claim": " ".join(t for w in g if (t := shown(w)) and overrides.get(w.id) != ""), "emphasis": [w.id for w in stressed], "need": need,
                      "visual_need": "structured_graphic" if need in ("demo", "metric", "list", "contrast") else "face_only",
                      "start": round(start, 2), "end": round(times[g[-1].id][1], 2),
                      **({"uncertain": ["role"]} if guessed else {})})
    # The hook's open loop: the later idea that returns to the hook's meaning pays it (story_reading.find_payoff).
    total = round(sum(s.duration for s in segments), 1)
    from reels.plan.story_reading import find_payoff

    pay, kind = find_payoff(nodes, total)
    if pay is not None:
        pay["role"], pay["need"], pay["visual_need"] = "payoff", "face", "face_only"
        nodes[0]["payoff_id"] = pay["id"]
        pay["links"] = [{"type": kind, "to": nodes[0]["id"], "why": "returns to the hook's meaning near the end"}]
        pay["uncertain"] = ["links"]
    draft_relations(nodes, total)
    return {"status": "draft", "total_s": round(sum(s.duration for s in segments), 1), "nodes": nodes}


def _repair_parts(group: list, shown) -> list[list]:
    """A slip and its fix said in one breath ("20 grams, sorry, 30") become two ideas, so the fix can correct the slip
    and the slip can be cut; any other group is returned whole."""
    from reels.plan.story_reading import repair_split

    toks = [shown(w).lower() for w in group]
    if not repair_split(toks):
        return [group]
    for k, t in enumerate(toks):
        if t in ("sorry", "oops") or (t == "mean" and k and toks[k - 1] == "i"):
            k = k - 1 if t == "mean" else k
            # the repair cue may follow "actually" / "no": the fix starts there
            while k > 0 and toks[k - 1] in ("actually", "no", "wait"):
                k -= 1
            return [group[:k], group[k:]] if 0 < k < len(group) else [group]
    return [group]


def _toks(text: str) -> set[str]:
    import re

    return {t for t in (re.sub(r"[^\w]+", "", x.lower()) for x in str(text).split()) if len(t) > 2}


def _settle(node: dict, fields: tuple[str, ...]) -> None:
    """Drop fields from `uncertain` once something surer (the brief, the reviewer) has decided them."""
    left = [f for f in node.get("uncertain") or [] if f not in fields]
    if left:
        node["uncertain"] = left
    else:
        node.pop("uncertain", None)


def apply_brief(graph: dict, brief: dict) -> dict:
    """What the brief says about the story, written into the draft: the idea that carries the call to action becomes
    the `cta` (when the cue words missed it), and ideas that hold a must_keep line are marked so no planner drops them.
    The brief's tone and audience travel with the graph for Claude's review."""
    nodes = graph.get("nodes") or []
    cta = _toks(brief.get("call_to_action") or "")
    if cta and nodes and not any(n.get("role") == "cta" for n in nodes):
        best = max(nodes[1:] or nodes, key=lambda n: (len(cta & _toks(n.get("claim", ""))), n.get("start", 0)))
        if len(cta & _toks(best.get("claim", ""))) >= min(2, len(cta)):
            best["role"], best["need"] = "cta", "face"
            best["importance"], best["viewer_effect"] = "core", "urgency"
            # The brief decided the role and the importance: the draft's doubts about them are settled.
            _settle(best, ("role", "importance", "viewer_effect"))
            best["why"] = "the brief's call to action is said here"
    for line in brief.get("must_keep") or []:
        want = _toks(line)
        for n in nodes:
            if want and len(want & _toks(n.get("claim", ""))) >= max(1, int(0.6 * len(want))):
                n["must_keep"] = True
                n["importance"] = "core"
                _settle(n, ("importance",))
    ctx = {k: brief.get(k) for k in ("tone", "audience", "goal", "call_to_action") if brief.get(k)}
    if ctx:
        graph["brief"] = ctx
    return graph


def validate(story: dict, words: list, segments: list | None = None) -> list[str]:
    """Problems with a story graph against the transcript (empty list = valid)."""
    errs: list[str] = []
    order = {w.id: i for i, w in enumerate(words)}
    nodes = story.get("nodes") or []
    if not nodes:
        return ["story has no nodes"]
    kept = {wid for s in (segments or []) for wid in s.word_ids}
    # Ideas follow the REEL's order: with segments, an idea's place is where its kept words play (takes can be
    # reordered); without them, the transcript order is all there is.
    out_pos = {wid: i for i, wid in enumerate(wid for s in (segments or []) for wid in s.word_ids)}
    seen, prev_end = set(), -1
    for n in nodes:
        nid = n.get("id", "?")
        if nid in seen:
            errs.append(f"{nid}: duplicate node id")
        seen.add(nid)
        if n.get("role") not in ROLES:
            errs.append(f"{nid}: role {n.get('role')!r} is not one of {', '.join(ROLES)}")
        a, z = n.get("from_word"), n.get("to_word")
        if a not in order or z not in order:
            errs.append(f"{nid}: from_word/to_word must be transcript word ids ({a}, {z})")
            continue
        if order[a] > order[z]:
            errs.append(f"{nid}: from_word {a} comes after to_word {z}")
        if segments is None:
            if order[a] <= prev_end:
                errs.append(f"{nid}: overlaps the node before it (starts at {a})")
            prev_end = order[z]
        else:
            # A trimmed first or last word is ordinary tightening: the idea is the kept words inside its range.
            played = sorted(out_pos[w.id] for w in words[order[a]:order[z] + 1] if w.id in out_pos)
            if not played:
                errs.append(f"{nid}: every word of this idea is cut from the reel; drop the node or merge it")
            else:
                if played[0] <= prev_end:
                    errs.append(f"{nid}: overlaps the idea before it in the reel (starts at {a})")
                prev_end = played[-1]
        for e in n.get("emphasis") or []:
            if e not in order or not order[a] <= order[e] <= order[z]:
                errs.append(f"{nid}: emphasis {e} is not inside the node")
        if len(n.get("emphasis") or []) > 3:
            errs.append(f"{nid}: more than 3 emphasis words (emphasis only works when rare)")
        need = n.get("need")
        if need is not None and not isinstance(need, str):
            errs.append(f"{nid}: need must be text")
        if n.get("visual_need") is not None and n["visual_need"] not in VISUAL_NEEDS:
            errs.append(f"{nid}: visual_need {n['visual_need']!r} must be one of {', '.join(VISUAL_NEEDS)}")
        if n.get("broll_query") is not None and not isinstance(n["broll_query"], str):
            errs.append(f"{nid}: broll_query must be an English search phrase (stock sites do not search Telugu)")
        if n.get("visual_need") in ("real_world_broll", "custom_diagram") and not n.get("visual_why"):
            errs.append(f"{nid}: visual_need {n['visual_need']} needs a one-line `visual_why` (what is shown and why a template cannot)")
    ids = [n.get("id") for n in nodes]
    for i, n in enumerate(nodes):
        nid = n.get("id", "?")
        if n.get("hook_formula") is not None and (n.get("role") != "hook" or n["hook_formula"] not in HOOK_FORMULAS):
            errs.append(f"{nid}: hook_formula {n['hook_formula']!r} must be one of {', '.join(HOOK_FORMULAS)} and only on the hook")
        if n.get("energy_target") is not None and n["energy_target"] not in ENERGY:
            errs.append(f"{nid}: energy_target {n['energy_target']!r} must be one of {', '.join(ENERGY)}")
        for key in ("open_loop_id", "payoff_id"):
            ref = n.get(key)
            if ref is not None and (ref not in ids or ref == n.get("id")):
                errs.append(f"{nid}: {key} {ref!r} is not another node of this story")
        pay = n.get("payoff_id")
        if pay in ids and ids.index(pay) <= i:
            errs.append(f"{nid}: payoff_id {pay} comes before the loop it closes")
    if segments is not None:
        covered = {wid for n in nodes if n.get("from_word") in order and n.get("to_word") in order
                   for wid in [w.id for w in words[order[n["from_word"]]:order[n["to_word"]] + 1]]}
        missing = [wid for s in segments for wid in s.word_ids if wid not in covered]
        if missing:
            errs.append(f"{len(missing)} kept words belong to no node (first: {missing[0]}): every idea needs a node")
    errs += _validate_narrative(nodes, words, order, segments)
    roles = [n.get("role") for n in nodes]
    if roles.count("hook") > 1:
        errs.append("more than one hook")
    if "hook" in roles and roles[0] != "hook":
        errs.append("the hook must be the first node")
    if "cta" in roles and roles[-1] != "cta":
        errs.append("the cta must be the last node")
    return errs


def _validate_narrative(nodes: list[dict], words: list, order: dict[str, int], segments: list | None) -> list[str]:
    """The optional narrative fields: links point to an earlier node and agree with each other, importance protects
    what the story cannot lose, and a core idea keeps its words in the cut."""
    errs: list[str] = []
    index = {n.get("id"): k for k, n in enumerate(nodes)}
    paid = {n.get("payoff_id") for n in nodes if n.get("payoff_id")}
    targets: dict[str, list[str]] = {}
    for k, n in enumerate(nodes):
        nid = n.get("id", "?")
        raw = n.get("links")
        if raw is not None and not isinstance(raw, list):
            errs.append(f"{nid}: links must be a list of {{type, to}}")
            raw = []
        by_target: dict[str, set[str]] = {}
        for x in raw or []:
            if not isinstance(x, dict) or x.get("type") not in LINK_TYPES:
                errs.append(f"{nid}: link {x!r} needs a type, one of {', '.join(LINK_TYPES)}")
                continue
            to = x.get("to")
            if to not in index or to == nid:
                errs.append(f"{nid}: {x['type']} link to {to!r} is not another node of this story (dangling)")
                continue
            if index[to] > k:
                errs.append(f"{nid}: {x['type']} link to {to} points forward; a link names the EARLIER idea it answers")
                continue
            by_target.setdefault(to, set()).add(x["type"])
            targets.setdefault(to, []).append(x["type"])
        for to, types in by_target.items():
            for pair in CONFLICTING_LINKS:
                if pair <= types:
                    errs.append(f"{nid}: links to {to} say both {' and '.join(sorted(pair))}; one idea cannot be both")
        imp = n.get("importance")
        if imp is not None and imp not in IMPORTANCE:
            errs.append(f"{nid}: importance {imp!r} must be one of {', '.join(IMPORTANCE)}")
        if n.get("viewer_effect") is not None and n["viewer_effect"] not in VIEWER_EFFECTS:
            errs.append(f"{nid}: viewer_effect {n['viewer_effect']!r} must be one of {', '.join(VIEWER_EFFECTS)}")
        if n.get("section") is not None and not (isinstance(n["section"], str) and n["section"].strip()):
            errs.append(f"{nid}: section must be a short topic name")
        bad = [f for f in n.get("uncertain") or [] if f not in UNCERTAIN_FIELDS]
        if bad or (n.get("uncertain") is not None and not isinstance(n["uncertain"], list)):
            errs.append(f"{nid}: uncertain lists field names, from {', '.join(UNCERTAIN_FIELDS)}")
        if imp == "trimmable":
            why = ("it is the hook" if n.get("role") == "hook" else "it is the call to action" if n.get("role") == "cta"
                   else "the brief marks it must_keep" if n.get("must_keep") else "it pays the hook's loop" if nid in paid
                   else None)
            if why:
                errs.append(f"{nid}: marked trimmable but {why}; it cannot be cut")
    for n in nodes:
        nid = n.get("id")
        if importance_of(n) == "trimmable" and any(t in ("proves", "answers", "delivers", "results_from")
                                                    for t in targets.get(nid, [])):
            errs.append(f"{nid}: marked trimmable but a later idea depends on it ({', '.join(sorted(set(targets[nid])))})")
    if segments is not None:
        kept = {wid for s in segments for wid in s.word_ids}
        for n in nodes:
            a, z = n.get("from_word"), n.get("to_word")
            if a not in order or z not in order or importance_of(n) != "core":
                continue
            span = words[order[a]:order[z] + 1]
            lost = [e for e in n.get("emphasis") or [] if e in order and e not in kept]
            if lost:
                errs.append(f"{n.get('id')}: a core idea ({n.get('role')}) lost its emphasis word {lost[0]} in the cut; "
                            "the word that carries it must stay")
            content = [w for w in span if _is_content(w.text)]
            judged = content if len(content) >= 3 else span        # a very short idea: every word counts
            share = sum(1 for w in judged if w.id in kept) / len(judged)
            if share < KEEP_SHARE:
                errs.append(f"{n.get('id')}: a core idea ({n.get('role')}) keeps only {share:.0%} of its meaningful words "
                            "in the cut (fillers do not count); put them back, or mark it supporting if the reel can lose it")
    return errs


def _is_content(text: str) -> bool:
    t = str(text).lower().strip(".,!?\"'()")
    return len(t) >= 3 and t not in NON_CONTENT


def review_notes(story: dict | None, uncertain: bool = True) -> list[str]:
    """What still wants a judgment (not errors): fields marked uncertain, ideas marked trimmable that are still in the
    reel, and a restatement kept as core. `uncertain=False` leaves out the uncertain fields (after review they are a
    deliberate record: the words do not say)."""
    out = []
    nodes = (story or {}).get("nodes") or []
    fixed_by = {x["to"]: m["id"] for m in nodes for x in links_of(m) if x["type"] == "corrects"}
    for n in nodes:
        if n["id"] in fixed_by:
            out.append(f"{n['id']}: corrected by {fixed_by[n['id']]}: cut the slip, or keep its wrong value off screen "
                       "(captions and graphics)")
        if uncertain and n.get("uncertain"):
            out.append(f"{n['id']}: unsure about {', '.join(n['uncertain'])}")
        if importance_of(n) == "trimmable":
            seconds = max(0.0, float(n.get("end", 0)) - float(n.get("start", 0)))
            said = next((x["to"] for x in links_of(n) if x["type"] == "restates"), None)
            out.append(f"{n['id']}: trimmable ({'restates ' + said if said else 'removable'}"
                       f"{f', {seconds:.1f} s' if seconds else ''}): cut its words from the plan and drop its node, "
                       "or mark it supporting")
        elif importance_of(n) == "core" and any(x["type"] == "restates" for x in links_of(n)):
            out.append(f"{n['id']}: core but restates {next(x['to'] for x in links_of(n) if x['type'] == 'restates')}: "
                       "keep it only if it says it better (then drop the earlier one)")
    return out


def markdown(slug: str, story: dict) -> str:
    lines = [f"# Story graph: {slug}", "",
             f"Status: **{story.get('status', 'draft')}**. {story.get('total_s', 0)} s of kept speech, "
             f"{len(story['nodes'])} ideas. Edit analysis/story.json (roles, claims, emphasis, need, links, importance; "
             f"`?` = the draft is unsure, clear `uncertain` once judged), set "
             f"`\"status\": \"reviewed\"`, then `reels story {slug} --check`.", "",
             "| node | time | role | importance | effect | links | needs | visual | emphasis | claim |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for n in story["nodes"]:
        q = lambda field: "?" if field in (n.get("uncertain") or []) else ""      # noqa: E731 (unsure: judge it)
        links = ", ".join(f"{x['type']} {x['to']}" for x in links_of(n)) or "-"
        lines.append(f"| {n['id']} | {n.get('start', 0):.1f}-{n.get('end', 0):.1f} | {n['role']}{q('role')} | "
                     f"{importance_of(n)}{q('importance')} | {viewer_effect_of(n) or '-'}{q('viewer_effect')} | "
                     f"{links}{q('links')} | {n.get('need', '')} | {n.get('visual_need', '-')} | "
                     f"{', '.join(n.get('emphasis') or []) or '-'} | {n.get('claim', '')[:70]} |")
    notes = review_notes(story)
    if notes:
        lines += ["", "Still to judge:", *[f"- {x}" for x in notes]]
    return "\n".join(lines) + "\n"


def load(project) -> dict | None:
    p = project.analysis / "story.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def write(project, story: dict) -> Path:
    """story.json and story.md; a fresh draft is also kept as story.draft.json, so `reels learn` can record what the
    review changed (roles, links, importance, merges and splits) without touching the reviewed graph."""
    out = project.analysis / "story.json"
    if story.get("status", "draft") == "draft":
        (project.analysis / "story.draft.json").write_text(json.dumps(story, indent=2, ensure_ascii=False) + "\n",
                                                           encoding="utf-8")
    out.write_text(json.dumps(story, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (project.analysis / "story.md").write_text(markdown(project.slug, story), encoding="utf-8")
    return out


def node_at(story: dict | None, word_id: str, order: dict[str, int]) -> dict | None:
    """The story node that holds a word (None when no story or the word is outside every node)."""
    for n in (story or {}).get("nodes", []):
        if n["from_word"] in order and n["to_word"] in order and order[n["from_word"]] <= order.get(word_id, -1) <= order[n["to_word"]]:
            return n
    return None
