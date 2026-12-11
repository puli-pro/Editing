"""Write the visual plan into edit_plan.json (Phase 16.6): `reels visuals <slug> --apply`.

Automatic entries carry `"source": "auto"`. Re-running replaces them and never touches an entry the creator or Claude
wrote by hand (no `source`, or `"source": "manual"`): manual input is an override, never overwritten. Nothing is rendered
(`reels insert <slug> <id>` builds each file) and the plan still needs the creator's approval (`reels approve`).
"""
from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ZONE_Y = {"above-head": 0.2, "chest": 0.6, "band": 0.78}


def _meta(template: str) -> dict:
    p = REPO / "hyperframes" / "templates" / template / "template.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _entry(slug_id: str, template: str, data: dict, from_word: str, to_word: str, reason: str) -> dict:
    meta = _meta(template)
    card = meta.get("mode") == "card"
    e = {"id": slug_id, "template": template, "file": f"inserts/{slug_id}.{'mp4' if card else 'mov'}",
         "from_word": from_word, "to_word": to_word, "data": data, "reason": reason, "source": "auto"}
    if card:
        e.update(mode="card", captions="dock")
    else:
        e.update(x=0.5, y=ZONE_Y.get(meta.get("zone", "chest"), 0.6), scale=float(meta.get("scale", 0.8)))
    return e


def build(doc: dict) -> list[dict]:
    out = []
    for it in doc["items"]:
        c = it["choice"]
        if c["type"] != "primitive":
            continue
        out.append(_entry(f"{it['node']}-{c['name'].replace('_', '-')}", c["template"], c["data"],
                          it.get("graphic_from_word") or it["from_word"], it["to_word"], it["reason"]))
    for pe in doc.get("persistent") or []:
        out.append(_entry(pe["id"], pe["template"], pe["data"], pe["from_word"], pe["to_word"], pe["reason"]))
    return out


def _overlap(a: dict, b: dict) -> bool:
    return a["from_word"] <= b["to_word"] and b["from_word"] <= a["to_word"]


def apply(plan: dict, doc: dict) -> tuple[dict, dict]:
    """(new plan, report). Manual inserts win any time overlap by dropping the automatic one."""
    manual = [i for i in plan.get("inserts") or [] if i.get("source") != "auto"]
    new, skipped = [], []
    for e in build(doc):
        clash = next((m for m in manual if _overlap(e, m) and m["template"] != "title-header"), None)
        (skipped if clash else new).append((e, clash))
    out = {**plan, "inserts": manual + [e for e, _ in new]}
    caps = dict(plan.get("captions") or {})
    cap_note = "kept (you set emphasis by hand)"
    if not caps.get("emphasis") or caps.get("source") == "auto":
        picked = (doc.get("captions") or {}).get("captions") or {}
        caps.update(picked)
        caps["source"] = "auto"
        out["captions"] = caps
        cap_note = f"{len(picked.get('emphasis', []))} key words picked out"
    return out, {"added": [e["id"] for e, _ in new], "skipped": [(e["id"], m["id"]) for e, m in skipped],
                 "kept_manual": [m["id"] for m in manual], "captions": cap_note}
