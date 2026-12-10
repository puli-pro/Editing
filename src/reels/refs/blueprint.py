"""`reels techniques blueprint <slug>`: an editing blueprint Claude turns into edit_plan.json.

From the recipe of techniques this video earns (techniques.select), for each technique:
- the best concrete recipe atom for THIS video (recipes.best_for: fit to its energy and register, confidence,
  validation), with the parameters to adapt and the reference it came from; alternatives from other references
- where it can land: word windows from `reels devices` (graphics) and `reels moments` (beats), never seconds
- why it belongs: the signals that earned it and the relations to the rest of the blueprint, each with its basis
  (validated / observed / curated / predicted)
- how to verify it in the frames
Nothing is applied: the plan stays Claude's to write and the creator's to approve.
"""

from __future__ import annotations

import json
import re


def windows_for(technique: dict, devices: list[dict], moments: list[dict]) -> list[dict]:
    """Word windows where a technique can land, from the devices and moments the words earned."""
    ap = technique.get("apply") or {}
    out = []
    tpl = ap.get("insert_template")
    eff = ap.get("insert_effect")
    if tpl:
        for d in devices:
            if d.get("template") == tpl and d.get("from_word") and (not eff or d.get("effect") == eff):
                out.append({"from_word": d["from_word"], "to_word": d["to_word"], "text": d.get("text", "")[:80],
                            "from": f"devices:{d['device']}"})
    mt = ap.get("moment")
    if mt:
        for m in moments:
            if m.get("type") == mt:
                out.append({"from_word": m["from_word"], "to_word": m["to_word"], "text": m.get("text", "")[:80],
                            "from": f"moments:{mt}"})
    return out


# Structure vs paint (creator, 2026-12-10): a reference teaches LAYOUT (where things sit, how they move, the order
# of steps); its PAINT (colours, surfaces, textures, grade) belongs to that video. Copying the paint made every reel
# look recycled (the orange fluted UI card on every tutorial). Paint is shown as context only and decided per video
# by `reels look` (theme from the footage) and the surface rule (devices_html.pick_surface).
PAINT_KEYS = {"surface", "hue", "colour", "color", "palette", "grade", "grade_notes", "background", "fill", "texture",
              "gradient", "tint"}
PAINT_WORDS = re.compile(r"\b(orange|purple|red|blue|green|yellow|pink|teal|gold|neon|gradient|fluted|ribbed|"
                         r"texture|hue|tint|grain|glow)\b", re.I)


def split_paint(params: dict) -> tuple[dict, dict]:
    """(layout, paint): paint keys, and any value that names a colour or texture, are reference-only."""
    layout, paint = {}, {}
    for k, v in (params or {}).items():
        (paint if k.lower() in PAINT_KEYS or (isinstance(v, str) and PAINT_WORDS.search(v)) else layout)[k] = v
    return layout, paint


def build(project, items: list[dict], recipe: dict, recipes: list[dict]) -> dict:
    from reels.plan.devices import suggest as suggest_devices
    from reels.plan.load import load_and_validate, load_words
    from reels.plan.moments import suggest as suggest_moments
    from reels.plan.schema import overrides_map
    from reels.refs import relations as rel
    from reels.refs.recipes import best_for, fit
    from reels.render.run import _glossary

    _, result, _, _ = load_and_validate(project)
    plan = json.loads(project.plan_path.read_text(encoding="utf-8"))
    words, overrides, glossary = load_words(project), overrides_map(plan), _glossary(project)
    devices = suggest_devices(words, result.segments, None, overrides, glossary, project.brief(), plan)
    moments = suggest_moments(words, result.segments, None, overrides, glossary)
    by_id = {t["id"]: t for t in items}
    direction, signals = recipe.get("direction") or {}, recipe.get("signals") or {}
    edges = rel.build(items, recipes)
    chosen_ids = [c["id"] for c in recipe["chosen"]]
    steps = []
    for c in recipe["chosen"]:
        t = by_id[c["id"]]
        options = best_for(t["id"], recipes, direction, signals)
        pick = options[0] if options else None
        relations = []
        for other in chosen_ids:
            if other == t["id"]:
                continue
            info = rel.between(t["id"], other, edges, items)
            if info["edges"] or abs(info["compatibility"]) >= 0.3:
                relations.append({"with": other, "compatibility": info["compatibility"], "basis": info["basis"]})
        steps.append({
            "technique": t["id"], "category": t["category"], "name": t["name"], "core": c["core"],
            "because": c["because"],
            "recipe": ({"id": pick["id"], "source_reference_id": pick["source_reference_id"], "fit": fit(pick, direction, signals),
                        "parameters": split_paint(pick["parameters"])[0],
                        "paint_reference_only": split_paint(pick["parameters"])[1], "reason": pick.get("reason", ""),
                        "timestamps_in_reference": pick["timestamps"], "status": pick["status"]} if pick else None),
            "alternatives": [{"id": o["id"], "source_reference_id": o["source_reference_id"], "fit": fit(o, direction, signals)}
                             for o in options[1:4]],
            "where": windows_for(t, devices, moments),
            "apply": t.get("apply") or {},
            # Evidence before estimates: stored relations (validated > observed > curated) first, predictions after.
            "relations": sorted(relations, key=lambda r: (-rel.BASIS_RANK[r["basis"]], -abs(r["compatibility"])))[:6],
            "verify": t.get("verify") or [],
        })
    order = ["hook", "structure", "pacing", "caption", "typography", "graphics", "transition", "motion", "colour",
             "sound", "composition"]
    steps.sort(key=lambda s: (s["core"], order.index(s["category"]) if s["category"] in order else 99))
    return {"slug": project.slug, "direction": direction, "checks": recipe.get("checks"),
            "steps": steps, "unplaced": [s["technique"] for s in steps
                                         if not s["core"] and not s["where"] and (s["apply"].get("insert_template") or s["apply"].get("moment"))]}


def markdown(bp: dict) -> str:
    d = bp["direction"]
    lines = [f"# Editing blueprint: {bp['slug']}", "",
             f"Direction: energy {d.get('energy')} (1 calm - 3 high), registers {', '.join(d.get('registers') or [])}.",
             "Each step: the technique, the recipe to adapt (from which reference), where it can land (word windows), "
             "why, and how to verify it. Relations show their basis: validated > observed > curated > predicted.", ""]
    for s in bp["steps"]:
        if s["core"]:
            continue
        lines.append(f"## {s['name']} ({s['technique']})")
        lines.append(f"- because: {', '.join(f'{k} ({v})' for k, v in s['because'].items())}")
        r = s["recipe"]
        if r:
            own = {k: v for k, v in r["parameters"].items() if k not in ("reel_context", "visual_changes_at")}
            params = ", ".join(f"{k}={v}" for k, v in list(own.items())[:8]) or "(measured context only, see blueprint.json)"
            lines.append(f"- recipe: `{r['id']}` from **{r['source_reference_id']}** (fit {r['fit']}, {r['status']}): {params}")
            if r.get("paint_reference_only"):
                paint = "; ".join(f"{k}={v}" for k, v in r["paint_reference_only"].items())
                lines.append(f"  - reference paint, do not copy (decide from this video: `reels look`, surface auto): {paint}")
            if r["reason"]:
                lines.append(f"  - why it worked there: {r['reason']}")
        else:
            lines.append("- recipe: none extracted yet (technique-level only)")
        for a in s["alternatives"]:
            lines.append(f"  - alternative: `{a['id']}` from {a['source_reference_id']} (fit {a['fit']})")
        if s["where"]:
            for w in s["where"][:4]:
                lines.append(f"- where: {w['from_word']}..{w['to_word']} ({w['from']}): {w['text']}")
        lines.append(f"- apply: {', '.join(f'{k}: {v}' for k, v in s['apply'].items())}")
        for rl in s["relations"][:4]:
            lines.append(f"- with {rl['with']}: {rl['compatibility']:+.2f} ({rl['basis']})")
        lines.append(f"- verify: {'; '.join(s['verify'])}")
        lines.append("")
    core = [s["technique"] for s in bp["steps"] if s["core"]]
    lines += ["## Core craft (always on)", "", ", ".join(core), ""]
    if bp["unplaced"]:
        lines += ["## Needs a place", "", "No word window was suggested for: " + ", ".join(bp["unplaced"])
                  + ". Choose the words by reading the transcript, or drop the technique.", ""]
    return "\n".join(lines)
