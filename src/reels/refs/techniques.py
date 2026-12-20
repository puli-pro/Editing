"""The technique library: reusable creative knowledge that is searchable, matchable, applicable and checkable.

library/techniques/*.yaml holds one entry per editing decision (README.md there documents the fields). This module:
- load + validate: every technique cites evidence, names only known profile signals, and its `apply` resolves to
  something the pipeline really has (a template, a moment type, a transition, a preset key). Accuracy is enforced,
  not hoped for.
- search: ranked text and tag search, optionally boosted by a video's profile
- select: the recipe for one video: only techniques its signals earn, best evidence first, one per slot, no
  conflicts, inside a density budget (restraint as a rule, not a hope)
- realised + check: which techniques a plan actually uses, whether the combination holds together (conflicts,
  density, card share, one ask, bookends, colour contrast), and the frame-review checklist for the ones used
- outcomes: what the creator kept or removed feeds back into the ranking (learnings/technique_stats.json)
- extract: evidence from a new reference (measured.json rules and its technique card) appended to evidence.json,
  and unmatched "what to borrow" lines queued in inbox.md to become new techniques
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from reels.paths import find_repo_root
from reels.project import load_yaml

CATEGORIES = ("hook", "structure", "pacing", "caption", "typography", "transition", "motion", "colour", "sound",
              "graphics", "composition")
STATUSES = ("proven", "built", "candidate")
EVIDENCE_KINDS = ("observed", "measured", "user", "review", "research")
from reels.render.transitions import IDS as TRANSITION_IDS  # noqa: E402

APPLY_KEYS = ("insert_template", "insert_effect", "insert_pip", "moment", "transition", "preset", "plan", "auto",
              "or_plan")
SECONDS_PER_UNIT = 6.0        # density budget: about one cost unit per 6 s of reel
OPS = {">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b, ">": lambda a, b: a > b, "<": lambda a, b: a < b,
       "==": lambda a, b: a == b}


def lib_dir(repo: Path | None = None) -> Path:
    return (repo or find_repo_root()) / "library" / "techniques"


def stats_path(repo: Path | None = None) -> Path:
    return (repo or find_repo_root()) / "learnings" / "technique_stats.json"


def load(repo: Path | None = None) -> list[dict]:
    """All techniques, with machine-written evidence merged in and usage stats attached."""
    d = lib_dir(repo)
    items: list[dict] = []
    for f in sorted(d.glob("*.yaml")):
        for t in load_yaml(f) or []:
            items.append({**t, "_file": f.name})
    extra = json.loads((d / "evidence.json").read_text(encoding="utf-8")) if (d / "evidence.json").exists() else {}
    sp = stats_path(repo)
    stats = json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else {}
    for t in items:
        seen = {(e.get("source"), e.get("at")) for e in t.get("evidence") or []}
        t["evidence"] = list(t.get("evidence") or []) + [e for e in extra.get(t.get("id"), [])
                                                          if (e.get("source"), e.get("at")) not in seen]
        t["_stats"] = stats.get(t.get("id"), {})
    return items


# --- validation --------------------------------------------------------------------------------------------------

def validate(items: list[dict], repo: Path | None = None) -> tuple[list[str], list[str]]:
    from reels.refs.profile import SIGNALS
    from reels.render.devices_html import KINETIC_EFFECTS

    repo = repo or find_repo_root()
    templates = {p.name for p in (repo / "hyperframes" / "templates").iterdir() if p.is_dir()}
    moments = set((load_yaml(repo / "library" / "moments.yaml") or {}).keys())
    presets = [load_yaml(p) or {} for p in (repo / "presets").glob("*.yaml")]
    errors, warnings = [], []
    ids = [t.get("id") for t in items]
    for t in items:
        tid = t.get("id") or "?"
        where = f"{t.get('_file', '?')}:{tid}"
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", str(tid)):
            errors.append(f"{where}: id must be kebab-case")
        if ids.count(tid) > 1:
            errors.append(f"{where}: duplicate id")
        if t.get("category") not in CATEGORIES:
            errors.append(f"{where}: category must be one of {', '.join(CATEGORIES)}")
        if t.get("status") not in STATUSES:
            errors.append(f"{where}: status must be proven, built or candidate")
        for k in ("name", "summary"):
            if not t.get(k):
                errors.append(f"{where}: missing {k}")
        sig = t.get("signals") or {}
        for s in [*(sig.get("any") or []), *(sig.get("all") or []), *(t.get("avoid") or [])]:
            if s not in SIGNALS:
                errors.append(f"{where}: unknown signal {s!r} (src/reels/refs/profile.py SIGNALS)")
        ev = t.get("evidence") or []
        if not ev:
            errors.append(f"{where}: no evidence (no evidence, no technique)")
        for e in ev:
            if not e.get("source") or e.get("kind") not in EVIDENCE_KINDS:
                errors.append(f"{where}: evidence needs a source and kind ({', '.join(EVIDENCE_KINDS)})")
            if not 0 <= float(e.get("confidence", -1)) <= 1:
                errors.append(f"{where}: evidence confidence must be 0-1")
        ap = t.get("apply") or {}
        if not ap:
            errors.append(f"{where}: missing apply")
        for k, v in ap.items():
            if k not in APPLY_KEYS:
                errors.append(f"{where}: apply key {k!r} unknown ({', '.join(APPLY_KEYS)})")
            elif k == "insert_template" and v not in templates:
                errors.append(f"{where}: template {v!r} does not exist in hyperframes/templates")
            elif k == "insert_effect" and v not in KINETIC_EFFECTS:
                errors.append(f"{where}: effect {v!r} is not in devices_html.KINETIC_EFFECTS")
            elif k == "moment" and v not in moments:
                errors.append(f"{where}: moment type {v!r} is not in library/moments.yaml")
            elif k == "transition" and any(x not in TRANSITION_IDS for x in (v if isinstance(v, list) else [v])):
                errors.append(f"{where}: transition must be one of {', '.join(TRANSITION_IDS)} (render/transitions.py)")
            elif k == "preset":
                for key in v:
                    if not any(_dotted(pr, key) is not None for pr in presets):
                        errors.append(f"{where}: preset key {key!r} is in no preset (presets/*.yaml)")
        if t.get("status") != "candidate" and set(ap) == {"auto"} and "not built" in str(ap.get("auto")):
            errors.append(f"{where}: apply says not built but status is {t.get('status')}")
        for k in ("pairs_with", "conflicts", "requires"):
            for other in t.get(k) or []:
                if other not in ids:
                    errors.append(f"{where}: {k} names unknown technique {other!r}")
        if t.get("measure"):
            m = t["measure"]
            if m.get("op") not in OPS or "field" not in m or "value" not in m:
                errors.append(f"{where}: measure needs field, op ({' '.join(OPS)}) and value")
        if not t.get("verify"):
            warnings.append(f"{where}: no verify lines (the frame review has nothing to check)")
        ch = t.get("character")
        if not isinstance(ch, dict):
            errors.append(f"{where}: missing character {{energy, attention, register}}")
        else:
            if ch.get("energy") not in (0, 1, 2, 3):
                errors.append(f"{where}: character.energy must be 0 (neutral), 1 calm, 2 medium or 3 high")
            if ch.get("attention") not in ATTENTION:
                errors.append(f"{where}: character.attention must be one of {', '.join(ATTENTION)}")
            for r in ch.get("register") or []:
                if r not in REGISTERS:
                    errors.append(f"{where}: register {r!r} must be one of {', '.join(REGISTERS)}")
        if t.get("status") != "candidate":
            only_candidates = t.get("requires") and all(
                next((x.get("status") for x in items if x.get("id") == r), None) == "candidate" for r in t["requires"])
            if only_candidates:
                errors.append(f"{where}: requires only candidates, so it can never be selected")
    return errors, warnings


# --- search ------------------------------------------------------------------------------------------------------

def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def evidence_weight(t: dict) -> float:
    """One vote per source (its strongest row), summed and capped: three solid sources beat one, a reference cited
    twice does not count twice, and ten sources do not beat five."""
    best: dict[str, float] = {}
    for e in t.get("evidence") or []:
        src = str(e.get("source"))
        best[src] = max(best.get(src, 0.0), float(e.get("confidence", 0)))
    return round(min(2.5, sum(best.values())), 3)


def search(items: list[dict], query: str = "", category: str | None = None, status: str | None = None,
           signals: dict | None = None, limit: int = 20) -> list[tuple[float, dict]]:
    q = _tokens(query)
    out = []
    for t in items:
        if category and t.get("category") != category:
            continue
        if status and t.get("status") != status:
            continue
        fields = {"id": 3.0, "name": 3.0, "summary": 1.5, "category": 2.0, "verify": 0.7}
        score = 0.0
        for f, w in fields.items():
            text = " ".join(t.get(f)) if isinstance(t.get(f), list) else str(t.get(f, ""))
            toks = _tokens(text)
            score += w * sum(1 for x in q if any(tok.startswith(x) for tok in toks))
        sig = t.get("signals") or {}
        tags = [*(sig.get("any") or []), *(sig.get("all") or [])]
        score += 2.0 * sum(1 for x in q if any(x in s for s in tags))
        if q and score == 0:
            continue
        if signals is not None:
            score += 1.5 * len(set(tags) & set(signals))
        score += 0.5 * evidence_weight(t)
        out.append((round(score, 2), t))
    out.sort(key=lambda p: (-p[0], p[1].get("id", "")))
    return out[:limit]


# --- selection ---------------------------------------------------------------------------------------------------

def relevant(t: dict, signals: dict) -> tuple[bool, list[str], str]:
    """(fits, signals that earn it, reason when it does not)."""
    sig = t.get("signals") or {}
    need_all = sig.get("all") or []
    need_any = sig.get("any") or []
    missing = [s for s in need_all if s not in signals]
    if missing:
        return False, [], f"needs {', '.join(missing)}"
    if t.get("latin_only"):
        latin_ok = ("latin_only" in signals) or (
            "lang_english" in signals and "lang_telugu" not in signals and "mixed_language" not in signals
        )
        if not latin_ok:
            return False, [], "needs latin_only script"
    blocked = [s for s in t.get("avoid") or [] if s in signals]
    if blocked:
        return False, [], f"avoided on {', '.join(blocked)}"
    hits = [s for s in [*need_all, *need_any] if s in signals]
    if need_any and not any(s in signals for s in need_any):
        return False, [], f"none of {', '.join(need_any)}"
    if not need_any and not need_all and not t.get("core"):
        return False, [], "no signal earns it (generic, not core)"
    return True, list(dict.fromkeys(hits)), ""


LEARN_CAP = 0.25            # learning moves a technique's score by at most +-25% of its evidence-and-signal score
LEARN_PRIOR = 3             # outcomes count fully only after a few reels: weight = n / (n + LEARN_PRIOR)
REGISTERS = ("informational", "editorial", "cinematic", "playful")
ATTENTION = ("invisible", "ambient", "secondary", "primary")


def _stats(t: dict) -> dict:
    """Usage stats in the evaluated shape: observed (what happened to the plan) and rated (explicit evaluations).
    Older flat stats ({used, kept, removed, added}) read as observed."""
    s = t.get("_stats") or {}
    if "observed" in s or "rated" in s:
        return {"observed": s.get("observed") or {}, "rated": s.get("rated") or {}}
    return {"observed": s, "rated": {}}


def learning_modifier(t: dict) -> float:
    """-1..1 before the cap. Only explicit evidence moves it: ratings (human or the frame-review checklist) and
    manual corrections (the creator removed or added the technique). A technique that merely survived to the final
    plan is NOT counted as a success: generated is not the same as good."""
    st = _stats(t)
    good, bad = st["rated"].get("good", 0), st["rated"].get("bad", 0)
    added, removed = st["observed"].get("added", 0), st["observed"].get("removed", 0)
    n = good + bad + added + removed
    if not n:
        return 0.0
    raw = (good - bad + 0.5 * (added - removed)) / n
    return round(raw * n / (n + LEARN_PRIOR), 3)


def outcome_score(t: dict, base: float = 1.0) -> float:
    """The learning term in score units, clamped to +-LEARN_CAP of the base score so a handful of early reels can
    nudge the ranking but never override what the current video's signals ask for (no style lock-in)."""
    return round(max(-LEARN_CAP, min(LEARN_CAP, learning_modifier(t) * LEARN_CAP * 4)) * max(base, 0.0), 3)


def character(t: dict) -> dict:
    c = t.get("character") or {}
    return {"energy": int(c.get("energy", 0)), "attention": c.get("attention", "ambient"),
            "register": list(c.get("register") or [])}


def combinations(repo: Path | None = None) -> dict:
    p = lib_dir(repo) / "combinations.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def pair_key(a: str, b: str) -> str:
    return "|".join(sorted((a, b)))


def combination_score(tid: str, chosen_ids: list[str], combos: dict) -> tuple[float, list[str]]:
    """How well a technique goes with what is already chosen, from what references and evaluations showed:
    seen together in references (+), rated coherent together (+), rated clashing together (-)."""
    score, notes = 0.0, []
    for other in chosen_ids:
        c = combos.get(pair_key(tid, other))
        if not c:
            continue
        seen = len({o.get("source") for o in c.get("observed") or []})
        good, bad = c.get("rated_good", 0), c.get("rated_bad", 0)
        s = 0.15 * min(seen, 3) + 0.3 * good - 0.5 * bad
        if s:
            score += s
            notes.append(f"{other} ({'+' if s > 0 else ''}{s:.2f}: seen in {seen} ref(s), rated {good}/{bad})")
    return round(max(-1.0, min(1.0, score)), 3), notes


def relation_score(t: dict, chosen_ids: list[str], edge_index: dict, by_id: dict) -> tuple[float, list[str], str | None]:
    """How a technique goes with what is already chosen, from the relation graph: stored edges (validated >
    observed > curated) weigh fully, the predicted estimate (character only) at half weight. Returns
    (score, notes with their basis, blocking reason or None)."""
    from reels.refs.relations import BASIS_RANK, predict

    score, notes = 0.0, []
    for other in chosen_ids:
        stored = sorted(edge_index.get(tuple(sorted((t["id"], other))), []),
                        key=lambda e: (-BASIS_RANK[e["basis"]], -e["confidence"]))
        for e in stored:
            if e["type"] == "conflicts" and e["basis"] == "validated" and e["score"] <= -0.5:
                return 0.0, notes, f"rated as clashing with {other} ({e['evidence'][-1]})"
        top = next((e for e in stored if e["type"] != "alternative"), None)
        if top:
            contrib = 0.5 * top["score"] * top["confidence"]
            notes.append(f"{other}: {top['type']} {top['score']:+.2f} ({top['basis']}, conf {top['confidence']:.2f})")
        elif other in by_id:
            pred = predict(t, by_id[other])
            contrib = 0.25 * pred["score"] * pred["confidence"]
            if abs(pred["score"]) >= 0.3:
                notes.append(f"{other}: {pred['score']:+.2f} (predicted: {pred['evidence'][0]['note']})")
        else:
            contrib = 0.0
        score += contrib
    return round(max(-1.0, min(1.0, score)), 3), notes, None


FORMAT_PREFER_BONUS = 0.8   # a technique the video's format reaches for (library/playbook/formats.yaml)


def select(items: list[dict], profile: dict, include_candidates: bool = False, repo: Path | None = None,
           fmt: dict | None | str = "auto") -> dict:
    """The Creative Compatibility Engine: the recipe for one video.

    1 retrieve   techniques whose signals the video has (relevance gates: all / any / avoid)
    2 filter     against the footage's character: energy two steps away from the video's is rejected, a register
                 the video does not speak is ranked down; candidates (not buildable) only when asked
    3 complement pairs and combinations seen or rated together raise a technique; clashes lower it
    4 evaluate   one primary attention-taker per hook and per structural role, a cap on primaries for the length,
                 motion energies within one step of each other, one colour theme
    5 declutter  slots, conflicts, requirements and a density budget (about one unit per 6 s)
    6 necessary  core craft always; everything else only when a signal earns it
    7 record     every choice and every rejection with its reason (written by the CLI to learnings/decisions/)

    `fmt` is the content format (playbook.steer): "auto" takes the playbook's best match for the signals, None turns
    it off. A format's `avoid` list leaves a technique out unless the footage demands it (`signals.all`); its `prefer`
    list raises a technique, and a preferred technique wins a slot over the core default (an energetic list gets caps
    captions, a premium story keeps the small ones). This is how the format changes the look without a fixed house
    style.
    """
    if fmt == "auto":
        from reels.refs import playbook as _pb

        try:
            fmt = _pb.format_for(profile, repo=repo)
        except (OSError, ValueError):
            fmt = None
    prefer = set((fmt or {}).get("prefer") or [])
    avoid = set((fmt or {}).get("avoid") or [])
    signals = profile.get("signals") or {}
    duration = float(profile.get("duration_s") or 45)
    direction = profile.get("direction") or {}
    if not direction:
        from reels.refs.profile import direction as derive

        direction = derive(signals)
    target_energy = int(direction.get("energy", 2))
    video_registers = set(direction.get("registers") or [])
    budget = max(1.0, round(duration / SECONDS_PER_UNIT, 1))
    max_primary = max(1, int(duration // 12))
    from reels.refs import relations as rel

    # Built fresh on every selection (cheap), so new ratings and references count at once; relations.json is the
    # same graph written out for browsing (`reels relations build`).
    edge_index = rel.index_for(rel.build(items, None, repo))
    by_id = {t["id"]: t for t in items}
    fits = {t["id"]: relevant(t, signals) for t in items}
    left: list[dict] = []
    scored = []
    for t in items:
        ok, hits, why = fits[t["id"]]
        if not ok:
            left.append({"id": t["id"], "stage": "retrieve", "why": why})
            continue
        if t.get("status") == "candidate" and not include_candidates:
            left.append({"id": t["id"], "stage": "filter", "why": "candidate: not buildable yet (use --include-candidates)"})
            continue
        ch = character(t)
        demanded = bool((t.get("signals") or {}).get("all"))
        if t["id"] in avoid and not demanded and not t.get("core"):
            left.append({"id": t["id"], "stage": "format", "why": f"the {fmt['name']} format stays away from it"})
            continue
        if ch["energy"] and abs(ch["energy"] - target_energy) >= 2 and not demanded and not t.get("core"):
            left.append({"id": t["id"], "stage": "filter",
                         "why": f"energy {ch['energy']} against the video's {target_energy}: "
                                + ("too loud for this footage" if ch["energy"] > target_energy else "too quiet for this footage")})
            continue
        register_fit = (not ch["register"]) or bool(set(ch["register"]) & video_registers)
        pair_bonus = 0.5 * sum(1 for p in t.get("pairs_with") or [] if fits.get(p, (False,))[0])
        # What THIS video demands outranks how often a technique was seen elsewhere: a signal the technique requires
        # (`all`) weighs more than one it merely accepts, and evidence is capped (a generic board with three
        # references lost to the UI demo the tutorial actually needed only after this weighting).
        specific = 0.8 * len((t.get("signals") or {}).get("all") or [])
        base = evidence_weight(t) + 0.6 * len(hits) + specific + pair_bonus + (0.5 if t.get("status") == "proven" else 0.0)
        base -= 0.0 if register_fit else 0.8
        energy_fit = -0.3 * abs(ch["energy"] - target_energy) if ch["energy"] else 0.0
        preferred = t["id"] in prefer
        score = base + energy_fit + outcome_score(t, base) + (FORMAT_PREFER_BONUS if preferred else 0.0)
        scored.append({"score": round(score, 3), "t": t, "hits": hits, "register_fit": register_fit,
                       "preferred": preferred})
    # Tiers before scores: core craft, then techniques this video DEMANDS (their `all` signals are present), then
    # generic ones. Evidence breadth and learning only order techniques inside a tier, so a technique seen in many
    # references never takes the place of the one this footage specifically calls for. Dependents come last.
    core_slots = {p["t"].get("slot") for p in scored if p["t"].get("core") and p["t"].get("slot")}

    def tier(p: dict) -> int:
        t = p["t"]
        if p["preferred"] and t.get("slot") in core_slots:
            return 0                     # the format's pick for a slot the core default would otherwise fill
        if t.get("core"):
            return 1
        if (t.get("signals") or {}).get("all") or p["preferred"]:
            return 2
        return 3

    scored.sort(key=lambda p: (tier(p), -p["score"], p["t"]["id"]))
    scored.sort(key=lambda p: bool(p["t"].get("requires")))
    chosen, slots, spent, primaries = [], {}, 0.0, 0
    motion_energies: list[int] = []
    for p in scored:
        t, hits = p["t"], p["hits"]
        ch = character(t)
        req = t.get("requires") or []
        if req and not any(c["id"] in req for c in chosen):
            left.append({"id": t["id"], "stage": "declutter", "why": f"needs one of {', '.join(req)} in the recipe"})
            continue
        combo, combo_notes, blocked = relation_score(t, [c["id"] for c in chosen], edge_index, by_id)
        if blocked:
            left.append({"id": t["id"], "stage": "complement", "why": blocked})
            continue
        slot = t.get("slot")
        if slot and slot in slots:
            left.append({"id": t["id"], "stage": "declutter", "why": f"slot {slot} taken by {slots[slot]}"})
            continue
        clash = next((c["id"] for c in chosen if t["id"] in (c.get("conflicts") or [])
                      or c["id"] in (t.get("conflicts") or [])), None)
        if clash:
            left.append({"id": t["id"], "stage": "declutter", "why": f"conflicts with {clash}"})
            continue
        if ch["attention"] == "primary" and not t.get("core"):
            if primaries >= max_primary:
                left.append({"id": t["id"], "stage": "evaluate",
                             "why": f"a {max_primary}-primary limit for {duration:g} s: it would compete for attention"})
                continue
        # Camera moves must agree with each other (a lean-in and a snap pull the same reel two ways); always-on craft
        # (push, punch-ins) and transitions are judged by the energy filter instead.
        if t["category"] == "motion" and ch["energy"] and not t.get("core"):
            if motion_energies and (max(motion_energies + [ch["energy"]]) - min(motion_energies + [ch["energy"]])) > 1:
                left.append({"id": t["id"], "stage": "evaluate",
                             "why": f"motion energy {ch['energy']} breaks the consistency of {sorted(set(motion_energies))}"})
                continue
        cost = 0.0 if t.get("core") else float(t.get("cost", 1))
        if spent + cost > budget:
            left.append({"id": t["id"], "stage": "declutter", "why": f"over the density budget ({budget:g} units for {duration:g} s)"})
            continue
        spent += cost
        if slot:
            slots[slot] = t["id"]
        if ch["attention"] == "primary" and not t.get("core"):
            primaries += 1
        if t["category"] == "motion" and ch["energy"] and not t.get("core"):
            motion_energies.append(ch["energy"])
        chosen.append({"id": t["id"], "category": t["category"], "name": t["name"], "score": round(p["score"] + combo, 3),
                       "core": bool(t.get("core")), "cost": cost, "status": t["status"], "character": ch,
                       "because": {s: signals[s] for s in hits}, "goes_with": combo_notes,
                       "register_fit": p["register_fit"], "learning": learning_modifier(t),
                       "format_pick": p["preferred"],
                       "apply": t.get("apply") or {}, "verify": t.get("verify") or [],
                       "conflicts": t.get("conflicts") or [],
                       "sources": sorted({e["source"] for e in t.get("evidence") or []})})
    order = {c: k for k, c in enumerate(CATEGORIES)}
    chosen.sort(key=lambda c: (order.get(c["category"], 99), not c["core"], -c["score"]))
    checks = {
        "energy": f"target {target_energy}; chosen {sorted({c['character']['energy'] for c in chosen if c['character']['energy']})}",
        "registers": sorted(video_registers),
        "primary_attention": f"{primaries} of at most {max_primary}",
        "motion_energy": sorted(set(motion_energies)),
        "colour": [c["id"] for c in chosen if c["category"] == "colour"],
        "density": f"{round(spent, 2)} of {budget} units",
    }
    if fmt:
        checks["format"] = f"{fmt['id']} ({fmt.get('why') or 'given'}); nearest preset {fmt.get('preset')}"
    return {"slug": profile.get("slug"), "duration_s": duration, "budget": budget, "spent": round(spent, 2),
            "format": fmt,
            "direction": {"energy": target_energy, "registers": sorted(video_registers)}, "checks": checks,
            "signals": signals, "chosen": chosen, "left_out": sorted(left, key=lambda x: x["id"])}


# --- what a plan actually uses -----------------------------------------------------------------------------------

def _dotted(d: dict, key: str):
    cur = d
    for part in key.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def _insert_template(ins: dict) -> str:
    if ins.get("template"):
        return str(ins["template"])
    stem = Path(str(ins.get("file", ""))).stem
    return stem


def realised(t: dict, plan: dict, preset: dict) -> bool | None:
    """True when the plan (and its preset) carry the technique; None when it is automatic (nothing to plan)."""
    ap = t.get("apply") or {}
    if set(ap) == {"auto"}:
        return None
    inserts = plan.get("inserts") or []
    checks = []
    for k, v in ap.items():
        if k in ("auto", "or_plan"):
            continue
        if k == "insert_template":
            eff = ap.get("insert_effect")
            checks.append(any(
                (_insert_template(i) == v or _insert_template(i).startswith(v))
                and (not eff or (i.get("data") or {}).get("effect") == eff)
                for i in inserts
            ))
        elif k == "insert_effect":
            if "insert_template" not in ap:
                checks.append(any((i.get("data") or {}).get("effect") == v for i in inserts))
        elif k == "insert_pip":
            checks.append(any(i.get("pip") for i in inserts))
        elif k == "moment":
            checks.append(any(m.get("type") == v for m in plan.get("moments") or []))
        elif k == "transition":
            names = v if isinstance(v, list) else [v]
            checks.append(any(s.get("transition") in names for s in plan.get("segments") or []) or "ease" in names)
        elif k == "preset":
            for key, want in v.items():
                have = _dotted(preset, key)
                checks.append(have is not None and (want == "any" or have == want))
        elif k == "plan":
            for key in v:
                head, _, rest = key.partition(".")
                val = plan.get(head)
                if isinstance(val, list) and rest:
                    checks.append(any(isinstance(x, dict) and _dotted(x, rest) not in (None, False) for x in val))
                else:
                    checks.append(_dotted(plan, key) not in (None, False, [], {}))
    # `or_plan`: the same effect set in the plan instead of the preset (a segment `push` instead of the preset's
    # punch_in.push_in). The editorial preset has no default push, so the core slow push looked "never used".
    alt = ap.get("or_plan") or []
    for key in alt:
        head, _, rest = key.partition(".")
        val = plan.get(head)
        if isinstance(val, list) and rest and any(isinstance(x, dict) and _dotted(x, rest) not in (None, False) for x in val):
            return True
    return all(checks) if checks else None


def check(items: list[dict], plan: dict, preset: dict, profile: dict, recipe: dict | None,
          look: dict | None = None, total: float | None = None) -> dict:
    """Does the combination in this plan hold together for this video? Returns lines and the review checklist."""
    signals = profile.get("signals") or {}
    by_id = {t["id"]: t for t in items}
    used = [t for t in items if realised(t, plan, preset)]
    used_ids = {t["id"] for t in used}
    lines: list[tuple[str, str]] = []
    if recipe:
        for c in recipe.get("chosen") or []:
            r = realised(by_id[c["id"]], plan, preset) if c["id"] in by_id else None
            if r is False and not by_id[c["id"]].get("on_demand"):     # on demand: allowed, used only where needed
                lines.append(("WARN", f"recipe picked {c['id']} but the plan does not use it ({c['name']})"))
    for t in used:
        ok, _, why = relevant(t, signals)
        if not ok and not t.get("core"):
            lines.append(("WARN", f"plan uses {t['id']} although this video {why}"))
        for other in t.get("conflicts") or []:
            if other in used_ids and t["id"] < other:
                lines.append(("FAIL", f"{t['id']} and {other} conflict; keep one"))
    slots: dict[str, list[str]] = {}
    for t in used:
        if t.get("slot"):
            slots.setdefault(t["slot"], []).append(t["id"])
    for slot, ids in slots.items():
        if len(ids) > 1 and slot not in ("caption.emphasis", "colour.theme", "caption.highlight", "caption.style"):
            lines.append(("WARN", f"slot {slot} used twice ({', '.join(ids)}): one per reel reads cleaner"))
    inserts = plan.get("inserts") or []
    dur = float(total or profile.get("duration_s") or 45)
    overlays = [i for i in inserts if i.get("mode", "overlay") == "overlay"]
    density = len(overlays) / max(dur / 10, 1)
    if density > 1.5:
        lines.append(("WARN", f"{len(overlays)} overlays in {dur:.0f} s ({density:.1f} per 10 s): busier than 1.5 per 10 s"))
    asks = [i for i in inserts if _insert_template(i) in ("follow-cta", "follow-profile")]
    if len(asks) > 1 and dur < 60:
        lines.append(("WARN", f"{len(asks)} follow asks in a {dur:.0f} s reel: one ask, after the payoff"))
    headers = [i for i in inserts if _insert_template(i) == "title-header"]
    if len(headers) == 1:
        lines.append(("NOTE", "title-header used once: bring it back in the last seconds as a bookend"))
    flashes = sum(1 for s in plan.get("segments") or [] if s.get("transition") == "flash")
    chapters = sum(1 for i in inserts if _insert_template(i) in ("chapter-card", "section-card"))
    if flashes > max(chapters, 1) + 1:
        lines.append(("WARN", f"{flashes} flash transitions for {chapters} chapters: flash only into a new chapter"))
    if look:
        if (look.get("accent_contrast") or 0) < 4.5:
            lines.append(("WARN", f"accent contrast {look.get('accent_contrast')}:1 behind captions (< 4.5)"))
    unbuilt = [t["id"] for t in used if t.get("status") == "candidate"]
    for u in unbuilt:
        lines.append(("WARN", f"{u} is a candidate (not built); the render will not do it"))
    checklist = []
    for t in sorted(used, key=lambda x: (CATEGORIES.index(x["category"]), x["id"])):
        for v in t.get("verify") or []:
            checklist.append(f"[{t['id']}] {v}")
    for t in items:
        if t.get("core") and realised(t, plan, preset) is None and relevant(t, signals)[0]:
            for v in t.get("verify") or []:
                checklist.append(f"[{t['id']}] {v}")
    fails = sum(1 for lvl, _ in lines if lvl == "FAIL")
    warns = sum(1 for lvl, _ in lines if lvl == "WARN")
    return {"used": sorted(used_ids), "lines": lines, "checklist": checklist,
            "verdict": "FAIL" if fails else ("REVIEW" if warns else "PASS")}


# --- outcomes ----------------------------------------------------------------------------------------------------

def _load_stats(repo: Path | None) -> dict:
    p = stats_path(repo)
    raw = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    out = {}
    for tid, s in raw.items():
        if "observed" in s or "rated" in s:
            out[tid] = {"observed": dict(s.get("observed") or {}), "rated": dict(s.get("rated") or {}),
                        "reels": list(s.get("reels") or [])}
        else:                                              # older flat shape
            out[tid] = {"observed": dict(s), "rated": {}, "reels": []}
    return out


def _save_stats(stats: dict, repo: Path | None) -> None:
    p = stats_path(repo)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(stats, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def record_outcomes(items: list[dict], first: tuple[dict, dict], last: tuple[dict, dict],
                    repo: Path | None = None, slug: str = "") -> dict:
    """What happened between the first plan and the final one: kept, removed by the creator, added by the creator.
    Recorded as OBSERVED facts. Removals and additions are manual corrections (human feedback) and move the
    ranking; "kept" alone does not, because a generated choice that survived is not proof it was good."""
    a = {t["id"] for t in items if realised(t, *first)}
    b = {t["id"] for t in items if realised(t, *last)}
    change = {"kept": sorted(a & b), "removed": sorted(a - b), "added": sorted(b - a)}
    stats = _load_stats(repo)
    for tid in a | b:
        s = stats.setdefault(tid, {"observed": {}, "rated": {}, "reels": []})
        s["observed"]["used"] = s["observed"].get("used", 0) + 1
        if slug and slug not in s["reels"]:
            s["reels"].append(slug)
    for k in ("kept", "removed", "added"):
        for tid in change[k]:
            stats[tid]["observed"][k] = stats[tid]["observed"].get(k, 0) + 1
    _save_stats(stats, repo)
    return change


def rate(slug: str, good: list[str], bad: list[str], recipe: str | None, note: str, used: list[str],
         known: set[str], source: str = "human", repo: Path | None = None) -> dict:
    """An explicit evaluation: the creator's verdict, or the frame review's checklist result (source "review").
    Ratings are what promote a technique or a combination into trusted knowledge.
    `recipe` good|bad rates the combination: every pair of techniques the plan used together."""
    import datetime

    unknown = [t for t in good + bad if t not in known]
    if unknown:
        raise ValueError(f"unknown technique(s): {', '.join(unknown)}")
    stats = _load_stats(repo)
    for tid in good:
        s = stats.setdefault(tid, {"observed": {}, "rated": {}, "reels": []})
        s["rated"]["good"] = s["rated"].get("good", 0) + 1
    for tid in bad:
        s = stats.setdefault(tid, {"observed": {}, "rated": {}, "reels": []})
        s["rated"]["bad"] = s["rated"].get("bad", 0) + 1
    for tid in good + bad:
        if slug not in stats[tid]["reels"]:
            stats[tid]["reels"].append(slug)
    _save_stats(stats, repo)
    pairs = 0
    if recipe in ("good", "bad"):
        cp = lib_dir(repo) / "combinations.json"
        combos = json.loads(cp.read_text(encoding="utf-8")) if cp.exists() else {}
        ids = sorted(set(used))
        for i, x in enumerate(ids):
            for y in ids[i + 1:]:
                c = combos.setdefault(pair_key(x, y), {"observed": [], "rated_good": 0, "rated_bad": 0})
                c["rated_good" if recipe == "good" else "rated_bad"] += 1
                pairs += 1
        cp.write_text(json.dumps(combos, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    log = (repo or find_repo_root()) / "learnings" / "ratings.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    entry = {"at": datetime.datetime.now().isoformat(timespec="seconds"), "slug": slug, "source": source,
             "good": good, "bad": bad, "recipe": recipe, "note": note, "pairs_rated": pairs}
    with log.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


PROMOTE_MIN_GOOD = 2        # at least two good ratings ...
PROMOTE_MIN_REELS = 2       # ... across at least two different reels, and no bad rating


def promotions(items: list[dict]) -> list[dict]:
    """Which techniques the evidence says should change status. Advice only: the creator decides, then the YAML
    status is edited. built -> proven needs explicit good ratings on 2+ reels and none bad; proven or built -> review
    when ratings or manual removals keep going against it."""
    out = []
    for t in items:
        st = _stats(t)
        good, bad = st["rated"].get("good", 0), st["rated"].get("bad", 0)
        removed = st["observed"].get("removed", 0)
        reels = len((t.get("_stats") or {}).get("reels") or [])
        if t["status"] == "built" and good >= PROMOTE_MIN_GOOD and bad == 0 and reels >= PROMOTE_MIN_REELS:
            out.append({"id": t["id"], "advice": "promote to proven", "why": f"{good} good ratings on {reels} reels, none bad"})
        elif t["status"] in ("built", "proven") and (bad >= 2 or removed >= 2) and bad + removed > good:
            out.append({"id": t["id"], "advice": "review: rework, narrow its signals or demote",
                        "why": f"{bad} bad ratings, {removed} manual removals, {good} good"})
    return out


def write_decisions(recipe: dict, repo: Path | None = None) -> Path:
    """The decision log for one selection: what was chosen and why, what was rejected and at which stage."""
    import datetime

    d = (repo or find_repo_root()) / "learnings" / "decisions"
    d.mkdir(parents=True, exist_ok=True)
    out = d / f"{recipe.get('slug') or 'unknown'}.json"
    log = json.loads(out.read_text(encoding="utf-8")) if out.exists() else []
    log.append({"at": datetime.datetime.now().isoformat(timespec="seconds"), "direction": recipe.get("direction"),
                "signals": sorted((recipe.get("signals") or {}).keys()), "checks": recipe.get("checks"),
                "chosen": [{"id": c["id"], "score": c["score"], "because": sorted(c["because"]),
                            "goes_with": c.get("goes_with") or []} for c in recipe.get("chosen") or []],
                "rejected": [x for x in recipe.get("left_out") or [] if x.get("stage") != "retrieve"]})
    out.write_text(json.dumps(log[-20:], indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


# --- extraction from references ----------------------------------------------------------------------------------

def _measured_value(measured: dict, field: str):
    if field == "palette_dark_share":
        from reels.look import _lum, hexrgb

        return round(sum(p.get("share", 0) for p in measured.get("palette") or [] if _lum(hexrgb(p["hex"])) < 0.03), 3)
    return _dotted(measured, field)


def read_card(path: Path) -> dict:
    """The judged block of a technique card (YAML front matter) and its 'What to borrow' lines."""
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not m:
        return {"judged": {}, "borrow": [], "techniques": []}
    import yaml

    front = yaml.safe_load(m.group(1)) or {}
    body = m.group(2)
    borrow = []
    sec = re.search(r"What to borrow.*?\n(.*?)(\n\S[^\n]*:\n|\Z)", body, re.S)
    if sec:
        borrow = [l[2:].strip() for l in sec.group(1).splitlines() if l.startswith("- ")]
    return {"judged": front.get("judged") or {}, "borrow": borrow, "techniques": front.get("techniques") or []}


def extract(ref_id: str, items: list[dict], repo: Path | None = None) -> dict:
    """Evidence for existing techniques from one reference, plus inbox lines for what matched nothing."""
    repo = repo or find_repo_root()
    measured_p = repo / "refs" / ref_id / "measured.json"
    if not measured_p.exists():
        raise FileNotFoundError(f"run `reels refs analyze {ref_id}` first ({measured_p} missing)")
    measured = json.loads(measured_p.read_text(encoding="utf-8"))
    card_p = repo / "library" / "refs" / f"{ref_id}.md"
    card = read_card(card_p) if card_p.exists() else {"judged": {}, "borrow": [], "techniques": []}
    source = f"ref:{ref_id}"
    found: dict[str, list[dict]] = {}
    known = {t["id"] for t in items}
    # Explicit links first: the analyst names technique ids on the card (front matter `techniques:` or an inline
    # "(technique: id)" in a borrow line). The most accurate evidence: a person saw it and said which technique.
    from reels.refs.profile import SIGNALS

    links = [l for l in card.get("techniques") or [] if isinstance(l, dict) and l.get("id") in known]
    warnings = [f"card links unknown technique {l.get('id')!r}" for l in card.get("techniques") or []
                if isinstance(l, dict) and l.get("id") and l.get("id") not in known]
    for link in links:
        cond = [c for c in link.get("applies_when") or [] if c in SIGNALS]
        warnings += [f"{link['id']}: applies_when {c!r} is not a profile signal" for c in link.get("applies_when") or []
                     if c not in SIGNALS]
        row = {"source": source, "kind": "observed", "confidence": round(float(link.get("confidence", 0.5)), 2),
               "at": str(link.get("at") or ", ".join(link.get("evidence") or []) or "card"),
               "note": str(link.get("reason") or link.get("note") or "")[:200]}
        if cond:
            row["applies_when"] = cond
        if link.get("evidence"):
            row["frames"] = list(link["evidence"])
        found.setdefault(link["id"], []).append(row)
    for line in card["borrow"]:
        for tid in re.findall(r"\(technique:\s*([a-z0-9-]+)\)", line):
            if tid in known:
                found.setdefault(tid, []).append({"source": source, "kind": "observed", "confidence": 0.5,
                                                  "at": "card.borrow", "note": line[:160]})
    for t in items:
        m = t.get("measure")
        if m:
            v = _measured_value(measured, m["field"])
            if isinstance(v, (int, float)) and OPS[m["op"]](v, m["value"]):
                found.setdefault(t["id"], []).append({"source": source, "kind": "measured", "confidence": 0.7,
                                                      "at": m["field"], "note": f"{m['field']} = {v}"})
        cm = t.get("card_match")
        if cm and card["judged"].get(cm["field"]):
            j = card["judged"][cm["field"]]
            val = json.dumps(j.get("value"), ensure_ascii=False).lower() if isinstance(j, dict) else str(j).lower()
            conf = float(j.get("confidence", 0.4)) if isinstance(j, dict) else 0.4
            hit = next((k for k in cm.get("any") or [] if k.lower() in val), None)
            if hit and conf >= 0.4:
                found.setdefault(t["id"], []).append({"source": source, "kind": "observed", "confidence": round(conf, 2),
                                                      "at": f"card.{cm['field']}", "note": f"card mentions '{hit}'"})
    ev_p = lib_dir(repo) / "evidence.json"
    ev = json.loads(ev_p.read_text(encoding="utf-8")) if ev_p.exists() else {}
    added = 0
    for tid, rows in found.items():
        have = {(e["source"], e.get("at")) for e in ev.get(tid, [])}
        for r in rows:
            if (r["source"], r["at"]) not in have:
                ev.setdefault(tid, []).append(r)
                added += 1
    ev_p.write_text(json.dumps(ev, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    pairs = record_relations(ref_id, links, known, repo)
    # Borrow lines that name no technique's words become inbox items for a new technique.
    vocab = {tok for t in items for tok in _tokens(f"{t['name']} {t['summary']}") if len(tok) > 4}
    inbox = [b for b in card["borrow"] if "(technique:" not in b and len(set(_tokens(b)) & vocab) < 3]
    if inbox:
        ib = lib_dir(repo) / "inbox.md"
        prev = ib.read_text(encoding="utf-8") if ib.exists() else (
            "# Technique inbox\n\nLines from reference cards that match no technique yet. Turn each into a "
            "technique (with evidence, signals, apply, verify) or delete it.\n")
        new = [f"- [{ref_id}] {b}" for b in inbox if f"[{ref_id}] {b}" not in prev]
        if new:
            ib.write_text(prev.rstrip("\n") + "\n" + "\n".join(new) + "\n", encoding="utf-8")
    return {"ref": ref_id, "evidence_added": added, "matched": sorted(found), "inbox": inbox,
            "relations": pairs, "warnings": warnings}


def _times(link: dict) -> list[float]:
    """Seconds named in a card link (`at` ranges like "10-12s" and frame labels like "16.47s CUT")."""
    text = " ".join([str(link.get("at") or ""), *[str(e) for e in link.get("evidence") or []]])
    out = []
    for a, b in re.findall(r"(\d+(?:\.\d+)?)\s*(?:-\s*(\d+(?:\.\d+)?))?\s*s", text):
        out.append(float(a))
        if b:
            out.append(float(b))
    return out


def record_relations(ref_id: str, links: list[dict], known: set[str], repo: Path | None = None) -> int:
    """Store how techniques were used TOGETHER in a reference, not as disconnected tags: an explicit `with` on the
    card (the analyst saw them composed together) or the same moments on screen (timestamps within 1.5 s).
    Each relation keeps its source, time and reason, so the combination engine can cite it."""
    cp = lib_dir(repo) / "combinations.json"
    combos = json.loads(cp.read_text(encoding="utf-8")) if cp.exists() else {}
    source = f"ref:{ref_id}"
    added = 0

    def add(a: str, b: str, relation: str, at: str, reason: str) -> None:
        nonlocal added
        if a == b or a not in known or b not in known:
            return
        c = combos.setdefault(pair_key(a, b), {"observed": [], "rated_good": 0, "rated_bad": 0})
        if any(o.get("source") == source and o.get("relation") == relation for o in c["observed"]):
            return
        c["observed"].append({"source": source, "relation": relation, "at": at, "reason": reason[:200]})
        added += 1

    for link in links:
        for other in link.get("with") or []:
            add(link["id"], other, "used together", str(link.get("at") or ""), str(link.get("reason") or ""))
    timed = [(l, _times(l)) for l in links]
    for i, (a, ta) in enumerate(timed):
        for b, tb in timed[i + 1:]:
            near = [x for x in ta for y in tb if abs(x - y) <= 1.5]
            if near:
                add(a["id"], b["id"], "same moment", f"{min(near):g}s", "on screen at the same moment")
            else:
                # Weaker but real: an editor chose both for one reel, so they coexist. Without this the predictor
                # called serif accents and fast-tips pacing a clash although the creator's own edit used both.
                add(a["id"], b["id"], "same reel", "", "chosen together for one reel")
    cp.write_text(json.dumps(combos, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    return added


def index_markdown(items: list[dict]) -> str:
    lines = ["# Technique index", "", "Generated by `reels techniques index`. Edit the YAML files, not this page.", "",
             f"{len(items)} techniques: " + ", ".join(f"{sum(1 for t in items if t['status'] == s)} {s}" for s in STATUSES),
             ""]
    for cat in CATEGORIES:
        rows = [t for t in items if t["category"] == cat]
        if not rows:
            continue
        lines += [f"## {cat}", "", "| id | technique | status | evidence | relevant when |", "|---|---|---|---|---|"]
        for t in sorted(rows, key=lambda x: x["id"]):
            sig = t.get("signals") or {}
            when = " + ".join(sig.get("all") or []) or ""
            if sig.get("any"):
                when = (when + " and " if when else "") + "any of " + ", ".join(sig["any"])
            when = when or ("every video (core)" if t.get("core") else "-")
            lines.append(f"| `{t['id']}` | {t['name']} | {t['status']} | {len(t.get('evidence') or [])} "
                         f"({evidence_weight(t)}) | {when} |")
        lines.append("")
    return "\n".join(lines) + "\n"
