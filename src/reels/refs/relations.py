"""The relation graph: typed, scored edges between techniques and between recipes (library/relations.json).

Combining creative elements is the hard part of editing. Every edge says what two elements do to each other:
`complements`, `conflicts`, `requires`, `alternative` (same role: pick one) or `co_occurs` (seen together, no
verdict yet), scored per dimension (pacing, typography, transition, sound, visual style, emotional direction), with
confidence, evidence and a `basis` that keeps predictions apart from proof:

  validated  rated in use (learnings/ratings via combinations.json)        strongest
  observed   seen composed together in references (combinations.json)
  curated    an editor's rule in the technique library (pairs_with, conflicts, requires, slots)
  predicted  computed from the two techniques' character (energy, attention, register, emotion)   weakest

Only evidenced and curated edges are stored; predicted scores are computed on demand for any pair, labelled as such.
Schema: library/schema/relation.schema.json; docs/creative-intelligence-schema.md.
"""

from __future__ import annotations

import json
from pathlib import Path

from reels.paths import find_repo_root

DIMENSIONS = ("pacing", "typography", "transition", "sound", "visual", "emotion")
BASIS_RANK = {"validated": 3, "observed": 2, "curated": 1, "predicted": 0}
TYPE_CATS = ("caption", "typography")


def graph_path(repo: Path | None = None) -> Path:
    return (repo or find_repo_root()) / "library" / "relations.json"


def _energy_dim(a: int, b: int) -> float | None:
    if not a or not b:
        return None
    return round(max(-1.0, 1.0 - 0.8 * abs(a - b)), 2)


def predict(a: dict, b: dict) -> dict:
    """Per-dimension compatibility of two techniques from their character alone: an estimate, basis 'predicted'."""
    from reels.refs.recipes import emotions
    from reels.refs.techniques import character

    ca, cb = character(a), character(b)
    dims: dict[str, float | None] = {d: None for d in DIMENSIONS}
    notes = []
    if "invisible" in (ca["attention"], cb["attention"]):
        # Craft the viewer never sees (a length rule, seamless audio) has no look or feel to clash with: the first
        # version predicted "-1.00" between a length rule and a camera push (Video_2 test).
        return {"from": a["id"], "to": b["id"], "level": "technique", "type": "co_occurs", "dimensions": dims,
                "score": 0.0, "confidence": 0.1, "basis": "predicted",
                "evidence": [{"source": "predicted", "note": "one side is invisible craft: nothing to compare"}]}
    dims["pacing"] = _energy_dim(ca["energy"], cb["energy"])
    if dims["pacing"] is not None and dims["pacing"] < 0:
        notes.append(f"energy {ca['energy']} vs {cb['energy']}")
    ra, rb = set(ca["register"]), set(cb["register"])
    visual = None
    if ra and rb:
        visual = 0.6 if ra & rb else -0.4
        if not ra & rb:
            notes.append(f"registers {sorted(ra)} vs {sorted(rb)}")
    if ca["attention"] == "primary" and cb["attention"] == "primary":
        visual = min(visual if visual is not None else 0.0, -0.3)
        notes.append("both take the eye (primary)")
    dims["visual"] = visual
    ea, eb = set(emotions({**ca, **(a.get("character") or {})})), set(emotions({**cb, **(b.get("character") or {})}))
    # Emotion only between techniques that carry a register (a tone of voice); energy alone already sits in pacing.
    if ea and eb and ra and rb:
        dims["emotion"] = round(2 * len(ea & eb) / len(ea | eb) - 1, 2)
    if a["category"] in TYPE_CATS and b["category"] in TYPE_CATS and \
            ca["attention"] != "invisible" and cb["attention"] != "invisible":
        same_slot = a.get("slot") and a.get("slot") == b.get("slot")
        dims["typography"] = -0.8 if same_slot else 0.2
    if a["category"] in ("transition", "motion") and b["category"] in ("transition", "motion"):
        dims["transition"] = _energy_dim(ca["energy"], cb["energy"])
    if a["category"] == "sound" and b["category"] == "sound":
        dims["sound"] = _energy_dim(ca["energy"], cb["energy"])
    vals = [v for v in dims.values() if v is not None]
    score = round(sum(vals) / len(vals), 3) if vals else 0.0
    return {"from": a["id"], "to": b["id"], "level": "technique", "type": "co_occurs" if score >= 0 else "conflicts",
            "dimensions": dims, "score": score, "confidence": 0.3 if vals else 0.1, "basis": "predicted",
            "evidence": [{"source": "predicted", "note": "; ".join(notes) or "characters agree"}]}


def build(items: list[dict], recipes: list[dict] | None = None, repo: Path | None = None) -> list[dict]:
    """Every curated, observed and validated edge, with predicted dimensions filled in for context."""
    from reels.refs.techniques import combinations, pair_key

    by_id = {t["id"]: t for t in items}
    edges: dict[tuple, dict] = {}

    def put(a: str, b: str, typ: str, score: float, conf: float, basis: str, evidence: list, level: str = "technique"):
        if a == b:
            return
        # One edge per basis: a curated rule, an observed pattern and a validated rating of the same pair stay
        # separate, so where each score came from is never blurred.
        key = (level, *sorted((a, b)), typ, basis)
        dims = predict(by_id[a], by_id[b])["dimensions"] if level == "technique" and a in by_id and b in by_id \
            else {d: None for d in DIMENSIONS}
        e = edges.get(key)
        if e is None or conf > e["confidence"]:
            edges[key] = {"from": a, "to": b, "level": level, "type": typ, "dimensions": dims,
                          "score": round(max(-1.0, min(1.0, score)), 3), "confidence": round(min(conf, 0.99), 3),
                          "basis": basis, "evidence": (e["evidence"] if e else []) + evidence}
        else:
            e["evidence"] += evidence

    # curated: the technique library's own rules
    slots: dict[str, list[str]] = {}
    for t in items:
        for p in t.get("pairs_with") or []:
            if p in by_id:
                put(t["id"], p, "complements", 0.6, 0.6, "curated", [{"source": "library", "note": "pairs_with"}])
        for c in t.get("conflicts") or []:
            if c in by_id:
                put(t["id"], c, "conflicts", -1.0, 0.8, "curated", [{"source": "library", "note": "conflicts"}])
        for r in t.get("requires") or []:
            if r in by_id:
                put(t["id"], r, "requires", 0.8, 0.8, "curated",
                    [{"source": "library", "note": f"{t['id']} needs {r} (or another of its requires)"}])
        if t.get("slot"):
            slots.setdefault(t["slot"], []).append(t["id"])
    for slot, ids in slots.items():
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                put(a, b, "alternative", 0.0, 0.7, "curated", [{"source": "library", "note": f"same slot {slot}: choose one"}])
    # observed and validated: what references showed and what ratings proved
    for key, c in combinations(repo).items():
        a, b = key.split("|")
        if a not in by_id or b not in by_id:
            continue
        strong = [o for o in c.get("observed") or [] if o.get("relation") in ("used together", "same moment")]
        weak = [o for o in c.get("observed") or [] if o.get("relation") == "same reel"]
        refs = sorted({o.get("source") for o in strong})
        if refs:
            put(a, b, "complements" if any(o.get("relation") == "used together" for o in strong) else "co_occurs",
                min(0.6, 0.2 + 0.15 * len(refs)), 0.5 + 0.1 * len(refs), "observed", strong)
        elif weak:
            n = len({o.get("source") for o in weak})
            put(a, b, "co_occurs", min(0.4, 0.1 + 0.1 * n), min(0.6, 0.35 + 0.05 * n), "observed", weak)
        good, bad = c.get("rated_good", 0), c.get("rated_bad", 0)
        if good + bad:
            n = good + bad
            put(a, b, "complements" if good >= bad else "conflicts", (good - bad) / n, n / (n + 3), "validated",
                [{"source": "ratings", "rated_good": good, "rated_bad": bad}])
    # recipe level: composed together inside one reference
    for r in recipes or []:
        for w in r.get("with") or []:
            put(r["id"], w, "complements", 0.5, 0.6, "observed",
                [{"source": f"ref:{r['source_reference_id']}", "relation": "used together", "reason": r.get("reason", "")}],
                level="recipe")
    out = []
    for k, e in enumerate(sorted(edges.values(), key=lambda e: (e["level"], e["from"], e["to"], e["type"])), 1):
        out.append({"id": f"rel-{k:04d}", **e})
    return out


def write(edges: list[dict], repo: Path | None = None) -> Path:
    p = graph_path(repo)
    p.write_text(json.dumps(edges, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return p


def load(repo: Path | None = None) -> list[dict]:
    p = graph_path(repo)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def validate(edges: list[dict], items: list[dict], recipes: list[dict]) -> list[str]:
    tech = {t["id"] for t in items}
    rec = {r["id"] for r in recipes}
    errors = []
    for e in edges:
        where = e.get("id", "?")
        pool = tech if e.get("level") == "technique" else rec
        for end in ("from", "to"):
            if e.get(end) not in pool:
                errors.append(f"{where}: {end} {e.get(end)!r} is not a known {e.get('level')}")
        if e.get("type") not in ("complements", "conflicts", "requires", "alternative", "co_occurs"):
            errors.append(f"{where}: bad type {e.get('type')!r}")
        if e.get("basis") not in BASIS_RANK:
            errors.append(f"{where}: bad basis {e.get('basis')!r}")
        if not -1 <= float(e.get("score", 9)) <= 1 or not 0 <= float(e.get("confidence", 9)) <= 1:
            errors.append(f"{where}: score must be -1..1 and confidence 0..1")
        if not e.get("evidence"):
            errors.append(f"{where}: no evidence")
    return errors


def between(a: str, b: str, edges: list[dict], items: list[dict]) -> dict:
    """Everything known about one pair: stored edges (strongest basis first) and the predicted estimate.
    `compatibility` is the confidence-weighted score; `basis` names the strongest kind of evidence behind it."""
    by_id = {t["id"]: t for t in items}
    stored = [e for e in edges if {e["from"], e["to"]} == {a, b}]
    stored.sort(key=lambda e: (-BASIS_RANK[e["basis"]], -e["confidence"]))
    pred = predict(by_id[a], by_id[b]) if a in by_id and b in by_id else None
    pool = stored + ([pred] if pred else [])
    hard = next((e for e in stored if e["type"] in ("conflicts", "alternative") and e["basis"] in ("curated", "validated")
                 and (e["type"] == "alternative" or e["score"] <= -0.5)), None)
    weight = sum(e["confidence"] for e in pool if e["type"] != "alternative") or 1.0
    comp = sum(e["score"] * e["confidence"] for e in pool if e["type"] != "alternative") / weight
    return {"a": a, "b": b, "compatibility": round(comp, 3), "basis": pool[0]["basis"] if pool else "predicted",
            "blocked_by": hard, "edges": stored, "predicted": pred}


def index_for(edges: list[dict]) -> dict[tuple, list[dict]]:
    """(a, b) -> edges, for fast lookups during selection."""
    out: dict[tuple, list[dict]] = {}
    for e in edges:
        out.setdefault(tuple(sorted((e["from"], e["to"]))), []).append(e)
    return out
