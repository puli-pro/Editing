"""Creative atoms: concrete, reusable recipes extracted from references (library/recipes/<ref-id>.json).

A Technique says WHAT kind of decision it is ("hold the number promise as a header"). A Recipe is ONE observed
instance of it in ONE reference, with the parameters an editor would copy and adapt (timing, sizes, colour roles,
cut rates, loudness), its timestamps and frames, its characteristics, when it applies, why it was done, what it was
composed with, and where it came from (`source_reference_id`). The reference itself is never altered: its measured
file and card stay the source of truth; `library/references.json` indexes them with their recipe ids.

Recipes from different references are independent: retrieve them by technique, category, signal, register or
text; combine across references; the relation graph (relations.py) says whether two go together.
Schema: library/schema/recipe.schema.json; docs/creative-intelligence-schema.md.
"""

from __future__ import annotations

import datetime
import json
import re
from pathlib import Path

from reels.paths import find_repo_root

STATUSES = ("observed", "adapted", "validated")
EMOTION_BY_REGISTER = {"informational": ["clear"], "editorial": ["confident"], "cinematic": ["calm", "luxurious"],
                       "playful": ["fun"]}
EMOTION_BY_ENERGY = {1: ["calm"], 2: [], 3: ["energetic", "urgent"]}


def recipes_dir(repo: Path | None = None) -> Path:
    return (repo or find_repo_root()) / "library" / "recipes"


def emotions(character: dict) -> list[str]:
    """Emotional direction: explicit `emotion` on the technique, else derived from register and energy (a
    prediction, so it is labelled as derived where it matters)."""
    if character.get("emotion"):
        return list(character["emotion"])
    out = []
    for r in character.get("register") or []:
        out += EMOTION_BY_REGISTER.get(r, [])
    out += EMOTION_BY_ENERGY.get(int(character.get("energy") or 0), [])
    return sorted(set(out))


def _span(text: str) -> list[dict]:
    """'10-11.3s, 30.3-31.3s' or '3.0s' -> [{start, end}]."""
    out = []
    for a, b in re.findall(r"(\d+(?:\.\d+)?)\s*(?:-\s*(\d+(?:\.\d+)?))?\s*s", text or ""):
        start = float(a)
        out.append({"start": start, "end": float(b) if b else start})
    return out


def derived_parameters(category: str, measured: dict, judged: dict, span: list[dict]) -> tuple[dict, list[str]]:
    """Parameters any reference can give for a category, from its measurements and judged card fields."""
    p: dict = {}
    src: list[str] = []
    pacing, visual = measured.get("pacing") or {}, measured.get("visual") or {}
    if category in ("pacing", "structure"):
        reel = {k: pacing.get(k) for k in ("shot_median_s", "cuts_per_10s", "cuts_first_3s") if pacing.get(k) is not None}
        reel.update({k: visual.get(k) for k in ("changes_per_10s", "cutaway_share") if visual.get(k) is not None})
        # Pacing recipes ARE the reel's rhythm; for structure they are only the context the device lived in.
        if category == "pacing":
            p.update(reel)
        elif reel:
            p["reel_context"] = reel
        src.append("measured")
    if category in ("typography", "caption"):
        typo = judged.get("typography") or {}
        if isinstance(typo, dict) and isinstance(typo.get("value"), dict):
            p.update({k: v for k, v in typo["value"].items() if v not in (None, "")})
            src.append("judged")
        cap = measured.get("captions") or {}
        if cap.get("band"):
            p["caption_band"] = cap["band"]
            src.append("measured")
    if category == "colour":
        pal = measured.get("palette") or []
        if pal:
            p["palette"] = [c["hex"] for c in pal[:3]]
            src.append("measured")
        grade = judged.get("colour_grade") or {}
        if isinstance(grade, dict) and grade.get("value"):
            p["grade_notes"] = str(grade["value"])[:200]
            src.append("judged")
    if category == "sound":
        if measured.get("loudness_lufs") is not None:
            p["loudness_lufs"] = measured["loudness_lufs"]
        tempo = measured.get("tempo") or {}
        if (tempo.get("confidence") or 0) >= 3:
            p["bpm"] = tempo.get("bpm")
        src.append("measured")
    if category in ("transition", "motion", "hook") and span and visual.get("change_times"):
        lo, hi = min(s["start"] for s in span) - 0.5, max(s["end"] for s in span) + 0.5
        near = [t for t in visual["change_times"] if lo <= t <= hi]
        if near:
            p["visual_changes_at"] = near
            src.append("measured")
    if span:
        p["duration_s"] = round(sum(max(s["end"] - s["start"], 0) for s in span) / len(span), 2)
    return p, sorted(set(src))


def atomize(ref_id: str, items: list[dict], repo: Path | None = None) -> dict:
    """Extract one recipe per technique link on the reference's card (plus measured-only atoms for pacing and
    colour), write library/recipes/<ref-id>.json and update library/references.json. Idempotent: ids are stable
    (rcp-<ref>-<technique>), and metrics and status of existing recipes are kept."""
    from reels.refs.techniques import character, read_card

    repo = repo or find_repo_root()
    measured_p = repo / "refs" / ref_id / "measured.json"
    if not measured_p.exists():
        raise FileNotFoundError(f"run `reels refs analyze {ref_id}` first ({measured_p} missing)")
    measured = json.loads(measured_p.read_text(encoding="utf-8"))
    card_p = repo / "library" / "refs" / f"{ref_id}.md"
    card = read_card(card_p) if card_p.exists() else {"judged": {}, "borrow": [], "techniques": []}
    by_id = {t["id"]: t for t in items}
    out_p = recipes_dir(repo) / f"{ref_id}.json"
    old = {r["id"]: r for r in (json.loads(out_p.read_text(encoding="utf-8"))["recipes"] if out_p.exists() else [])}
    today = datetime.date.today().isoformat()
    recipes, warnings = [], []
    links = [l for l in card.get("techniques") or [] if isinstance(l, dict) and l.get("id")]
    ids_for = {l["id"]: f"rcp-{ref_id}-{l['id']}" for l in links if l["id"] in by_id}
    for link in links:
        t = by_id.get(link["id"])
        if not t:
            warnings.append(f"card links unknown technique {link['id']!r}")
            continue
        span = _span(str(link.get("at") or "")) or _span(" ".join(link.get("evidence") or []))
        params, src = derived_parameters(t["category"], measured, card["judged"], span)
        params.update(link.get("params") or {})
        ch = character(t)
        rid = ids_for[t["id"]]
        prev = old.get(rid, {})
        recipes.append({
            "id": rid, "technique_id": t["id"], "category": t["category"], "source_reference_id": ref_id,
            "name": t["name"], "timestamps": span, "frames": list(link.get("evidence") or []),
            "parameters": params,
            "characteristics": {**ch, "emotion": emotions({**ch, **(t.get("character") or {})})},
            "applies_when": list(link.get("applies_when") or []),
            "with": [ids_for[w] for w in link.get("with") or [] if w in ids_for],
            "reason": str(link.get("reason") or link.get("note") or ""),
            "confidence": round(float(link.get("confidence", 0.5)), 2),
            "provenance": {"extracted_from": sorted(set(["card", *src, *(["user"] if link.get("params") else [])])),
                           "analyst": "ref-analyst", "created": prev.get("provenance", {}).get("created", today)},
            "status": prev.get("status", "observed"),
            "metrics": prev.get("metrics", {"used": 0, "rated_good": 0, "rated_bad": 0}),
        })
    reference = {"id": ref_id, "note": measured.get("note", ""), "duration_s": measured.get("duration_s"),
                 "size": measured.get("size"), "measured_path": f"refs/{ref_id}/measured.json",
                 "card_path": f"library/refs/{ref_id}.md" if card_p.exists() else None,
                 "measured": {k: measured.get(k) for k in ("pacing", "visual", "loudness_lufs", "tempo", "palette", "captions")},
                 "judged": {k: ({"value": v.get("value"), "confidence": v.get("confidence")} if isinstance(v, dict) else v)
                            for k, v in (card["judged"] or {}).items()},
                 "recipe_ids": [r["id"] for r in recipes]}
    recipes_dir(repo).mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps({"source_reference_id": ref_id, "recipes": recipes}, indent=1, ensure_ascii=False) + "\n",
                     encoding="utf-8")
    idx_p = repo / "library" / "references.json"
    idx = json.loads(idx_p.read_text(encoding="utf-8")) if idx_p.exists() else {}
    idx[ref_id] = reference
    idx_p.write_text(json.dumps(idx, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    return {"ref": ref_id, "recipes": len(recipes), "path": str(out_p), "warnings": warnings}


def load_all(repo: Path | None = None) -> list[dict]:
    out = []
    for f in sorted(recipes_dir(repo).glob("*.json")):
        out += json.loads(f.read_text(encoding="utf-8")).get("recipes") or []
    return out


def validate(recipes: list[dict], items: list[dict], repo: Path | None = None) -> list[str]:
    from reels.refs.profile import SIGNALS

    repo = repo or find_repo_root()
    known = {t["id"] for t in items}
    refs = set(json.loads((repo / "library" / "references.json").read_text(encoding="utf-8")).keys()) \
        if (repo / "library" / "references.json").exists() else set()
    ids = [r.get("id") for r in recipes]
    errors = []
    for r in recipes:
        where = r.get("id", "?")
        for k in ("id", "technique_id", "category", "source_reference_id", "name", "timestamps", "parameters",
                  "characteristics", "confidence", "provenance", "status"):
            if k not in r:
                errors.append(f"{where}: missing {k}")
        if ids.count(r.get("id")) > 1:
            errors.append(f"{where}: duplicate id")
        if not re.fullmatch(r"rcp-[a-z0-9-]+", str(r.get("id", ""))):
            errors.append(f"{where}: id must look like rcp-<ref>-<technique>")
        if r.get("technique_id") not in known:
            errors.append(f"{where}: unknown technique {r.get('technique_id')!r}")
        if refs and r.get("source_reference_id") not in refs:
            errors.append(f"{where}: source_reference_id {r.get('source_reference_id')!r} is not in library/references.json")
        if r.get("status") not in STATUSES:
            errors.append(f"{where}: status must be observed, adapted or validated")
        if not 0 <= float(r.get("confidence", -1)) <= 1:
            errors.append(f"{where}: confidence must be 0-1")
        for ts in r.get("timestamps") or []:
            if ts.get("end", ts.get("start", 0)) < ts.get("start", 0):
                errors.append(f"{where}: a timestamp ends before it starts")
        for s in r.get("applies_when") or []:
            if s not in SIGNALS:
                errors.append(f"{where}: applies_when {s!r} is not a profile signal")
        for w in r.get("with") or []:
            if w not in ids:
                errors.append(f"{where}: with names unknown recipe {w!r}")
    return errors


def fit(recipe: dict, direction: dict, signals: dict | None = None) -> float:
    """How well one recipe suits THIS video: confidence, energy and register fit, applicability, validation."""
    ch = recipe.get("characteristics") or {}
    score = float(recipe.get("confidence", 0.5))
    e = int(ch.get("energy") or 0)
    if e:
        score -= 0.25 * abs(e - int(direction.get("energy", 2)))
    regs = set(ch.get("register") or [])
    if regs:
        score += 0.3 if regs & set(direction.get("registers") or []) else -0.3
    if signals is not None and recipe.get("applies_when"):
        score += 0.2 * sum(1 for s in recipe["applies_when"] if s in signals) / len(recipe["applies_when"])
    m = recipe.get("metrics") or {}
    score += 0.3 * (m.get("rated_good", 0) - m.get("rated_bad", 0)) / max(m.get("rated_good", 0) + m.get("rated_bad", 0) + 3, 1)
    if recipe.get("status") == "validated":
        score += 0.2
    return round(score, 3)


def best_for(technique_id: str, recipes: list[dict], direction: dict, signals: dict | None = None) -> list[dict]:
    """Recipes of one technique, best fit for this video first (different references compete on fit)."""
    pool = [r for r in recipes if r.get("technique_id") == technique_id]
    return sorted(pool, key=lambda r: (-fit(r, direction, signals), r["id"]))


def search(recipes: list[dict], query: str = "", category: str | None = None, reference: str | None = None,
           signal: str | None = None) -> list[dict]:
    q = re.findall(r"[a-z0-9]+", query.lower())
    out = []
    for r in recipes:
        if category and r.get("category") != category:
            continue
        if reference and r.get("source_reference_id") != reference:
            continue
        if signal and signal not in (r.get("applies_when") or []):
            continue
        text = " ".join([r.get("id", ""), r.get("name", ""), r.get("reason", ""), json.dumps(r.get("parameters"))]).lower()
        hits = sum(1 for x in q if x in text)
        if q and not hits:
            continue
        out.append((hits + float(r.get("confidence", 0)), r))
    return [r for _, r in sorted(out, key=lambda p: (-p[0], p[1]["id"]))]


def record_use(recipe_ids: list[str], good: list[str], bad: list[str], repo: Path | None = None) -> int:
    """A recipe used in a reel becomes `adapted`; rated good in use with none bad, `validated`."""
    changed = 0
    for f in recipes_dir(repo).glob("*.json"):
        data = json.loads(f.read_text(encoding="utf-8"))
        dirty = False
        for r in data.get("recipes") or []:
            if r["id"] not in recipe_ids:
                continue
            m = r.setdefault("metrics", {"used": 0, "rated_good": 0, "rated_bad": 0})
            m["used"] = m.get("used", 0) + 1
            if r["technique_id"] in good:
                m["rated_good"] = m.get("rated_good", 0) + 1
            if r["technique_id"] in bad:
                m["rated_bad"] = m.get("rated_bad", 0) + 1
            r["status"] = "validated" if m.get("rated_good", 0) >= 1 and not m.get("rated_bad", 0) else "adapted"
            dirty = True
            changed += 1
        if dirty:
            f.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return changed
