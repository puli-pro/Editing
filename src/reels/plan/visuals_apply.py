"""Write the visual plan into edit_plan.json (Phase 16.6): `reels visuals <slug> --apply`.

Automatic entries carry `"source": "auto"`. Re-running replaces them and never touches an entry the creator or Claude
wrote by hand (no `source`, or `"source": "manual"`): manual input is an override, never overwritten. Nothing is rendered
(`reels insert <slug> <id>` builds each file) and the plan still needs the creator's approval (`reels approve`).
"""
from __future__ import annotations

import json
from pathlib import Path

from reels.plan.inserts import purpose_for

REPO = Path(__file__).resolve().parents[3]
ZONE_Y = {"above-head": 0.2, "chest": 0.6, "band": 0.78}


def _meta(template: str) -> dict:
    p = REPO / "hyperframes" / "templates" / template / "template.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


MIN_AUTO_SCALE = 0.5



def _template_data(template: str, data: dict) -> dict:
    """The planner's picture data in the shape the template's builder reads. `ui-steps` takes screens and steps; the
    planner works in rows and taps (one panel, each tap a spoken word)."""
    if template == "ui-steps" and "screens" not in data:
        labels = [r if isinstance(r, str) else r.get("label", "") for r in data.get("rows") or []]
        taps = data.get("taps") or []
        typed = {t["row"] for t in taps if t.get("do") == "type"}
        # Every spoken action keeps its kind: "enter" types into a field, "pay" presses the screen's button, the rest
        # tap a row. Before, only taps survived this step and the typing the builder can draw was never asked for.
        rows = [{"label": lab, "field": ""} if lab in typed else lab for lab in labels]
        button = next((t["row"] for t in taps if t.get("do") == "button"), None)
        steps = []
        for t in taps:
            if t.get("do") == "button":
                steps.append({"do": "tap", "row": t["row"], "at": t.get("at")})
            elif t.get("row") in labels:
                steps.append({"do": "type" if t.get("do") == "type" else "tap", "row": t["row"], "at": t.get("at")})
        screen = {"title": data.get("title", ""), "rows": rows}
        if button:
            screen["button"] = button
        out = {"screens": [screen], "steps": steps}
        if data.get("domain"):
            out["domain"] = data["domain"]
        return out
    return data


def _entry(slug_id: str, template: str, data: dict, from_word: str, to_word: str, reason: str) -> dict:
    meta = _meta(template)
    card = meta.get("mode") == "card"
    e = {"id": slug_id, "template": template, "file": f"inserts/{slug_id}.{'mp4' if card else 'mov'}",
         "from_word": from_word, "to_word": to_word, "data": _template_data(template, data), "reason": reason, "source": "auto"}
    if template == "follow-cta":                  # the button's word is the insert's own text (no data builder)
        e["text"] = str(data.get("text") or "Follow")
    if card:
        e.update(mode="card", captions="dock")
    else:
        e.update(x=0.5, y=ZONE_Y.get(meta.get("zone", "chest"), 0.6), scale=float(meta.get("scale", 0.8)), place="auto")
    return e


def _open_fields(data) -> list[str]:
    """Fields still holding a placeholder (`?`, `@?`): the creator's answer is missing, so the picture is held back
    rather than rendered with a question mark in it."""
    import re

    found = []
    if isinstance(data, dict):
        for k, v in data.items():
            found += [f"{k}.{f}" if f else str(k) for f in _open_fields(v)] if isinstance(v, (dict, list)) else (
                [str(k)] if isinstance(v, str) and re.fullmatch(r"[@#]?\?", v.strip()) else [])
    elif isinstance(data, list):
        for v in data:
            found += _open_fields(v)
    return found


def build(doc: dict) -> list[dict]:
    out = []
    for it in doc["items"]:
        c = it["choice"]
        if c["type"] == "asset":                 # a library clip fills the stage a layout leaves (Phase 17)
            out.append({"id": f"{it['node']}-stage", "file": f"inserts/{it['node']}-stage.mp4", "mode": "stage",
                        "from_word": it.get("graphic_from_word") or it["from_word"], "to_word": it["to_word"],
                        "reason": it["reason"], "source": "auto", "_asset": c["asset"], "template": None,
                        "purpose": purpose_for(it.get("role"), it.get("intent")), "fallback": "none: the speaker fills the frame"})
            continue
        if c["type"] != "primitive":
            continue
        e = _entry(f"{it['node']}-{c['name'].replace('_', '-')}", c["template"], c["data"],
                   it.get("graphic_from_word") or it["from_word"], it["to_word"], it["reason"])
        e["purpose"] = purpose_for(it.get("role"), it.get("intent"))
        e["fallback"] = "none: the face carries the idea"
        out.append(e)
    for pe in [*(doc.get("persistent") or []), *(doc.get("wordplay") or [])]:
        out.append(_entry(pe["id"], pe["template"], pe["data"], pe["from_word"], pe["to_word"], pe["reason"]))
    return out


def _overlap(a: dict, b: dict) -> bool:
    return a["from_word"] <= b["to_word"] and b["from_word"] <= a["to_word"]


def apply(plan: dict, doc: dict) -> tuple[dict, dict]:
    """(new plan, report). Manual inserts win any time overlap by dropping the automatic one."""
    plan = {**plan, "segments": [dict(s) for s in plan.get("segments") or []]}
    for s in plan["segments"]:                   # an earlier automatic stage layout is re-derived from the plan below
        if (s.get("layout") or {}).get("source") == "auto":
            s.pop("layout")
    # Speech Design's lockups are re-derived after the pictures (plan/speech_design.py): they never block a picture.
    speech = [i for i in plan.get("inserts") or [] if i.get("source") == "speech"]
    manual = [i for i in plan.get("inserts") or [] if i.get("source") not in ("auto", "speech")]
    new, skipped, held, stage = [], [], [], []
    for e in build(doc):
        if e.get("mode") == "stage":
            clash = next((m for m in manual if _overlap(e, m) and m.get("template") != "title-header"), None)
            if clash:                                 # the creator's own insert owns this moment: no clip under it
                skipped.append((e, clash))
                continue
            seg = next((s for s in plan.get("segments") or [] if s["from_word"] <= e["from_word"] and e["to_word"] <= s["to_word"]), None)
            if seg is None:
                held.append((e["id"], ["a segment of its own: the idea crosses a cut, so split the segment on this idea first"]))
                continue
            if not seg.get("layout"):                 # a layout the creator wrote stays; ours is marked `source: auto`
                seg["layout"] = {"mode": "lower_stage", "source": "auto"}
            stage.append((e["id"], e.pop("_asset")))
            e.pop("template", None)
            new.append((e, None))
            continue
        open_f = _open_fields(e["data"])
        steps_ = e["data"].get("steps") or []
        if e["template"] == "ui-steps" and len(steps_) < 2 and not any(st.get("do") == "type" for st in steps_):
            open_f.append("steps (fewer than two rows are things the speaker names)")
        if open_f:
            held.append((e["id"], open_f))
            continue
        clash = next((m for m in manual if _overlap(e, m) and m["template"] != "title-header"), None)
        (skipped if clash else new).append((e, clash))
    out = {**plan, "inserts": manual + [e for e, _ in new] + speech}
    caps = dict(plan.get("captions") or {})
    cap_note = "kept (you set emphasis by hand)"
    if not caps.get("emphasis") or caps.get("source") == "auto":
        picked = (doc.get("captions") or {}).get("captions") or {}
        # Only what the CONTENT picked goes into the plan: the words (and how much larger they are set). How captions
        # are shown (display, highlight, emphasis style) is the style's decision (`reels style`), so an automatic
        # caption block never pins the house defaults over it; older automatic blocks lose those keys here.
        for k in ("display", "highlight", "emphasis_style"):
            caps.pop(k, None)
        caps.update({k: v for k, v in picked.items() if k in ("emphasis", "emphasis_scale")})
        caps["source"] = "auto"
        out["captions"] = caps
        cap_note = f"{len(picked.get('emphasis', []))} key words picked out"
    return out, {"added": [e["id"] for e, _ in new], "skipped": [(e["id"], m["id"]) for e, m in skipped],
                 "kept_manual": [m["id"] for m in manual], "captions": cap_note, "held": held, "stage": stage}


def autoplace(project, fixes: dict) -> tuple[list[str], list[str]]:
    """Move auto inserts to the free spot the face check found. Hand-written inserts are the creator's: never moved.
    Returns (what was moved, ids left alone)."""
    import json

    path = project.root / "edit_plan.json"
    plan = json.loads(path.read_text(encoding="utf-8"))
    done, left = [], []
    for ins in plan.get("inserts") or []:
        fix = fixes.get(ins.get("id"))
        if not fix:
            continue
        if ins.get("source") != "auto":
            left.append(ins["id"])
            continue
        if float(fix.get("scale", ins.get("scale", 1.0))) < MIN_AUTO_SCALE:       # too small to read: no room, so no picture
            plan["inserts"] = [i for i in plan["inserts"] if i is not ins]
            done.append(f"{ins['id']} dropped: the only free spot would shrink it to {fix['scale']} (below {MIN_AUTO_SCALE}), so the face holds this idea")
            continue
        ins.update(fix)
        done.append(f"{ins['id']} -> " + ", ".join(f"{k} {v}" for k, v in fix.items()))
    path.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return done, left


def drop_without_room(project) -> list[str]:
    """Before any graphic is rendered: an automatic overlay with no free spot on the planned frame is dropped from the
    plan, and its idea stays on the face. The render's face guard is the same rule; checking here saves rendering
    graphics that could never be placed (close-ups, two-shots, a face that fills the frame: drama test 2026-12-19).

    Uses the planned crop, the faces and hands as they land on the output, the creator's fixed graphics and the
    template's canvas size. Hand-written inserts are never touched. Returns one line per dropped insert."""
    import json

    from reels.paths import find_repo_root
    from reels.plan.inserts import face_hits, painted_rect
    from reels.plan.load import load_and_validate
    from reels.plan.placement import place as compositor_place
    from reels.render.captions_ass import caption_zone
    from reels.render.run import faces_in_frame, fixed_rects, hands_in_frame

    plan, result, platform, preset = load_and_validate(project)
    auto = [i for i in result.inserts if getattr(i, "place", "") == "auto" and i.mode == "overlay"]
    auto_ids = {i["id"] for i in plan.get("inserts") or [] if i.get("source") == "auto"}
    auto = [i for i in auto if i.id in auto_ids]
    if not auto:
        return []
    faces_out = faces_in_frame(project, result, preset)
    if not faces_out:
        return []
    hands_out = hands_in_frame(project, result, preset)
    templates = find_repo_root() / "hyperframes" / "templates"
    for ins in auto:                                       # not rendered yet: the template's canvas gives the shape
        if not ins.width and ins.template:
            meta = templates / ins.template / "template.json"
            if meta.is_file():
                size = (json.loads(meta.read_text(encoding="utf-8")).get("size") or [0, 0])
                ins.width, ins.height = int(size[0]), int(size[1])
    cz = caption_zone(platform)
    zone = {**(platform.get("safe_zone") or {"x": [65, 1015], "y": [270, 1250]}),
            "band_top": cz["band_top"], "band_bottom": cz["y"][1]}
    obstacles = fixed_rects(result.inserts)
    dropped: list[str] = []
    for ins in sorted(auto, key=lambda i: i.start):
        if not ins.width:
            continue                                       # unknown shape: the render decides, as before
        spot = compositor_place(ins, faces_out, zone, obstacles, hands_out)
        if spot:
            ins.x, ins.y, ins.scale = spot[0], spot[1], spot[2]
            obstacles.append((ins.start, ins.end, painted_rect(ins)))
        elif face_hits([ins], faces_out):
            dropped.append(ins.id)
    if not dropped:
        return []
    plan["inserts"] = [i for i in plan.get("inserts") or [] if i.get("id") not in dropped]
    project.plan_path.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return [f"{d} dropped: no free spot beside the faces on its words (the face holds this idea)" for d in dropped]
