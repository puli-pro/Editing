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
         answer) | explains (statement -> example or explanation) | results_from (step -> result) | delivers
         (promise -> delivery) | restates (says an earlier idea again). A hook's open loop stays open_loop_id/payoff_id;
         an `answers`/`delivers` link back to the hook also pays it (qa hook payoff).
  importance: core (never trimmed: hook, the turn, essential proof, payoff, cta, a brief must_keep) | supporting |
         trimmable (a restatement or a removable aside). A core idea that loses its emphasis word, or keeps under
         70% of its meaningful words (fillers and function words do not count), is an error.
  viewer_effect: what the idea should do to the VIEWER: curiosity | surprise | clarity | reassurance | urgency.
         Not the speaker's delivery (that is energy_target, checked against prosody); pacing marks a surprise entry.
  section: a short topic name, only for multi-topic videos; a change of section is a topic shift for pacing.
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
LINK_TYPES = ("contradicts", "proves", "answers", "explains", "results_from", "delivers", "restates")
# Two links from one idea to the same earlier idea that cannot both be true.
CONFLICTING_LINKS = ({"restates", "contradicts"}, {"restates", "proves"}, {"restates", "answers"})
IMPORTANCE = ("core", "supporting", "trimmable")
VIEWER_EFFECTS = ("curiosity", "surprise", "clarity", "reassurance", "urgency")
UNCERTAIN_FIELDS = ("role", "claim", "links", "importance", "viewer_effect", "boundaries")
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
MAX_NODE_S = 9.0
HOOK_WINDOW_S = 4.0
MAX_EMPHASIS = 2
TURN_WORDS = {"but", "actually", "however", "instead", "except", "unless", "mistake", "wrong", "secret", "truth"}
PROOF_WORDS = {"percent", "%", "rupees", "free", "zero", "discount", "result", "results", "saved", "save"}


def links_of(node: dict) -> list[dict]:
    return [x for x in node.get("links") or [] if isinstance(x, dict) and x.get("type") in LINK_TYPES and x.get("to")]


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


def draft_relations(nodes: list[dict], turn_first: dict[str, bool]) -> None:
    """First-guess links, importance and viewer effect from cue words and word overlap. Every link the draft adds is
    marked uncertain: a cue word shows where a relation is likely, only reading the meaning can confirm it."""
    for i, n in enumerate(nodes):
        links, unsure = [], set(n.get("uncertain") or [])
        prev = nodes[i - 1] if i else None
        if prev and n["role"] == "turn" and turn_first.get(n["id"]):
            links.append({"type": "contradicts", "to": prev["id"], "why": "opens on a turn word right after it"})
        elif prev and n["role"] == "proof" and prev["role"] in ("claim", "turn", "setup", "hook"):
            links.append({"type": "proves", "to": prev["id"], "why": "a number or result right after the point"})
        elif prev and n["role"] == "proof" and prev["role"] == "step":
            links.append({"type": "results_from", "to": prev["id"], "why": "a result right after a step"})
        if n["role"] == "payoff" and nodes[0].get("payoff_id") == n["id"]:
            links.append({"type": "answers", "to": nodes[0]["id"], "why": "returns to the hook's own words"})
        mine = _content(n.get("claim", ""))
        if n["role"] not in ("hook", "cta", "payoff") and len(mine) >= 3:
            for m in nodes[1:i]:
                if m["role"] != "hook" and len(mine & _content(m.get("claim", ""))) >= RESTATE_SHARE * len(mine):
                    links.append({"type": "restates", "to": m["id"], "why": "most of its words were already said there"})
                    n["importance"] = "trimmable"
                    unsure.add("importance")
                    break
        if links:
            n["links"] = links
            unsure.add("links")
        n.setdefault("importance", importance_of(n))
        if (eff := viewer_effect_of(n)) is not None:
            n.setdefault("viewer_effect", eff)
        if unsure:
            n["uncertain"] = [f for f in UNCERTAIN_FIELDS if f in unsure]


def _cue_sets():
    from reels.plan import beats as b
    return b


def draft(words: list, segments: list, overrides: dict | None = None, glossary: tuple = (),
          prosody: dict | None = None) -> dict:
    """A first-guess graph from the kept words: sentence nodes, a role guess per node, stressed words as emphasis."""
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

    def shown(w) -> str:
        return (overrides.get(w.id) or to_english(w.text, glossary) or w.text).strip(".,!?\"'")

    groups, cur = [], []
    for k, w in enumerate(kept):
        cur.append(w)
        nxt = kept[k + 1] if k + 1 < len(kept) else None
        dur = times[cur[-1].id][1] - times[cur[0].id][0]
        gap = times[nxt.id][0] - times[w.id][1] if nxt else 0.0
        stop = w.id in seg_ends or gap >= 0.35
        if nxt is None or (stop and dur >= MIN_NODE_S) or dur >= MAX_NODE_S:
            groups.append(cur)
            cur = []
    if len(groups) > 1 and times[groups[-1][-1].id][1] - times[groups[-1][0].id][0] < 1.2:
        tail = groups.pop()
        groups[-1] += tail

    nodes, turn_first = [], {}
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
                      "claim": " ".join(shown(w) for w in g), "emphasis": [w.id for w in stressed], "need": need,
                      "visual_need": "structured_graphic" if need in ("demo", "metric", "list", "contrast") else "face_only",
                      "start": round(start, 2), "end": round(times[g[-1].id][1], 2),
                      **({"uncertain": ["role"]} if guessed else {})})
        turn_first[nodes[-1]["id"]] = bool(toks) and toks[0] in TURN_WORDS
    # The hook's open loop: a later node that returns to the hook's own key words answers it (payoff).
    if len(nodes) > 2 and nodes[0]["role"] == "hook":
        hook_words = {t for t in nodes[0]["claim"].lower().split() if len(t) > 3}
        for n in nodes[2:]:
            if n["role"] in ("claim", "proof") and len(hook_words & set(n["claim"].lower().split())) >= 2:
                n["role"] = "payoff"
                nodes[0]["payoff_id"] = n["id"]
                n.pop("uncertain", None)
                break
    draft_relations(nodes, turn_first)
    return {"status": "draft", "total_s": round(sum(s.duration for s in segments), 1), "nodes": nodes}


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
        if order[a] <= prev_end:
            errs.append(f"{nid}: overlaps the node before it (starts at {a})")
        prev_end = order[z]
        if segments is not None and a not in kept:
            errs.append(f"{nid}: from_word {a} is cut from the reel")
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
    for n in (story or {}).get("nodes") or []:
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
