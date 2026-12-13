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
MIN_NODE_S = 2.0
MAX_NODE_S = 9.0
HOOK_WINDOW_S = 4.0
MAX_EMPHASIS = 2
TURN_WORDS = {"but", "actually", "however", "instead", "except", "unless", "mistake", "wrong", "secret", "truth"}
PROOF_WORDS = {"percent", "%", "rupees", "free", "zero", "discount", "result", "results", "saved", "save"}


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
        stressed = sorted((w for w in g if pros.get(w.id, {}).get("stress")),
                          key=lambda w: -pros[w.id]["rel_db"])[:MAX_EMPHASIS]
        nodes.append({"id": f"n{k + 1:02d}", "role": role, "from_word": g[0].id, "to_word": g[-1].id,
                      "claim": " ".join(shown(w) for w in g), "emphasis": [w.id for w in stressed], "need": need,
                      "visual_need": "structured_graphic" if need in ("demo", "metric", "list", "contrast") else "face_only",
                      "start": round(start, 2), "end": round(times[g[-1].id][1], 2)})
    # The hook's open loop: a later node that returns to the hook's own key words answers it (payoff).
    if len(nodes) > 2 and nodes[0]["role"] == "hook":
        hook_words = {t for t in nodes[0]["claim"].lower().split() if len(t) > 3}
        for n in nodes[2:]:
            if n["role"] in ("claim", "proof") and len(hook_words & set(n["claim"].lower().split())) >= 2:
                n["role"] = "payoff"
                nodes[0]["payoff_id"] = n["id"]
                break
    return {"status": "draft", "total_s": round(sum(s.duration for s in segments), 1), "nodes": nodes}


def _toks(text: str) -> set[str]:
    import re

    return {t for t in (re.sub(r"[^\w]+", "", x.lower()) for x in str(text).split()) if len(t) > 2}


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
            best["why"] = "the brief's call to action is said here"
    for line in brief.get("must_keep") or []:
        want = _toks(line)
        for n in nodes:
            if want and len(want & _toks(n.get("claim", ""))) >= max(1, int(0.6 * len(want))):
                n["must_keep"] = True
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
    roles = [n.get("role") for n in nodes]
    if roles.count("hook") > 1:
        errs.append("more than one hook")
    if "hook" in roles and roles[0] != "hook":
        errs.append("the hook must be the first node")
    if "cta" in roles and roles[-1] != "cta":
        errs.append("the cta must be the last node")
    return errs


def markdown(slug: str, story: dict) -> str:
    lines = [f"# Story graph: {slug}", "",
             f"Status: **{story.get('status', 'draft')}**. {story.get('total_s', 0)} s of kept speech, "
             f"{len(story['nodes'])} ideas. Edit analysis/story.json (roles, claims, emphasis, need), set "
             f"`\"status\": \"reviewed\"`, then `reels story {slug} --check`.", "",
             "| node | time | role | needs | visual | emphasis | claim |", "|---|---|---|---|---|---|---|"]
    for n in story["nodes"]:
        lines.append(f"| {n['id']} | {n.get('start', 0):.1f}-{n.get('end', 0):.1f} | {n['role']} | {n.get('need', '')} | {n.get('visual_need', '-')} | "
                     f"{', '.join(n.get('emphasis') or []) or '-'} | {n.get('claim', '')[:70]} |")
    return "\n".join(lines) + "\n"


def load(project) -> dict | None:
    p = project.analysis / "story.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def write(project, story: dict) -> Path:
    out = project.analysis / "story.json"
    out.write_text(json.dumps(story, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (project.analysis / "story.md").write_text(markdown(project.slug, story), encoding="utf-8")
    return out


def node_at(story: dict | None, word_id: str, order: dict[str, int]) -> dict | None:
    """The story node that holds a word (None when no story or the word is outside every node)."""
    for n in (story or {}).get("nodes", []):
        if n["from_word"] in order and n["to_word"] in order and order[n["from_word"]] <= order.get(word_id, -1) <= order[n["to_word"]]:
            return n
    return None
