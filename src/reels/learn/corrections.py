"""What the creator corrected: diffs between consecutive plan versions, plus the final caption fixes and QA patches.

Facts only (no judgement): `reels learn` prints them and the /reels-learn skill turns the ones that generalise into
short rules in learnings/LESSONS.md, with the creator's OK.
"""

from __future__ import annotations

import json
from pathlib import Path

from reels.learn.history import load, snapshots


def _segs(plan: dict) -> dict[str, dict]:
    return {s.get("id"): s for s in plan.get("segments") or []}


def diff(old: dict, new: dict) -> list[dict]:
    """Corrections from one plan version to the next."""
    out: list[dict] = []
    a, b = _segs(old), _segs(new)
    for sid in a.keys() - b.keys():
        out.append({"kind": "segment_cut", "segment": sid, "reason": a[sid].get("reason", "")})
    for sid in b.keys() - a.keys():
        out.append({"kind": "segment_added", "segment": sid, "reason": b[sid].get("reason", "")})
    for sid in a.keys() & b.keys():
        x, y = a[sid], b[sid]
        if (x.get("from_word"), x.get("to_word")) != (y.get("from_word"), y.get("to_word")):
            out.append({"kind": "segment_trimmed", "segment": sid,
                        "was": [x.get("from_word"), x.get("to_word")], "now": [y.get("from_word"), y.get("to_word")]})
        for field in ("zoom", "pad_ms", "center", "push", "tighten"):
            if x.get(field) != y.get(field):
                out.append({"kind": f"{field}_changed", "segment": sid, "was": x.get(field), "now": y.get(field)})
    for field in ("preset", "platform", "tighten_pauses_ms", "music"):
        if old.get(field) != new.get(field):
            out.append({"kind": f"{field}_changed", "was": old.get(field), "now": new.get(field)})
    oc, nc = old.get("captions") or {}, new.get("captions") or {}
    for field in ("mode", "words_per_card", "emphasis", "suppress_during_inserts"):
        if oc.get(field) != nc.get(field):
            out.append({"kind": f"captions_{field}_changed", "was": oc.get(field), "now": nc.get(field)})
    oi = {i.get("id"): i for i in old.get("inserts") or []}
    ni = {i.get("id"): i for i in new.get("inserts") or []}
    for iid in oi.keys() - ni.keys():
        out.append({"kind": "insert_removed", "insert": iid, "reason": oi[iid].get("reason", "")})
    for iid in ni.keys() - oi.keys():
        out.append({"kind": "insert_added", "insert": iid, "mode": ni[iid].get("mode", "overlay"),
                    "reason": ni[iid].get("reason", "")})
    for iid in oi.keys() & ni.keys():
        moved = {k: [oi[iid].get(k), ni[iid].get(k)] for k in ("x", "y", "scale", "from_word", "to_word", "mode")
                 if oi[iid].get(k) != ni[iid].get(k)}
        if moved:
            out.append({"kind": "insert_changed", "insert": iid, "changes": moved})
    os_, ns = {c.get("id") for c in old.get("sfx") or []}, {c.get("id") for c in new.get("sfx") or []}
    out += [{"kind": "sfx_removed", "cue": c} for c in sorted(os_ - ns)]
    out += [{"kind": "sfx_added", "cue": c} for c in sorted(ns - os_)]
    return out


def word_fixes(plan: dict, words_path: Path) -> list[dict]:
    """Caption fixes in the plan (each one confirmed by the creator, by the skills' rule)."""
    words = {}
    if words_path.exists():
        words = {w["id"]: w["text"] for w in json.loads(words_path.read_text(encoding="utf-8"))["words"]}
    out = []
    for wid, v in (plan.get("word_overrides") or {}).items():
        text = v.get("text", "") if isinstance(v, dict) else str(v)
        was = (v.get("was") if isinstance(v, dict) else None) or words.get(wid, "")
        if was and text and was != text:
            out.append({"word": wid, "was": was, "text": text})
    return out


def qa_patches(project_root: Path) -> list[dict]:
    out = []
    for name in ("qa_patch.json", "qa_patch.stale.json"):
        p = project_root / name
        if p.exists():
            d = json.loads(p.read_text(encoding="utf-8"))
            out.append({k: v for k, v in d.items() if k not in ("plan_sha256",)})
    return out


STORY_FIELDS = ("role", "importance", "viewer_effect", "energy_target", "need", "hook_formula", "section")


def story_diff(drafted: dict | None, reviewed: dict | None) -> list[dict]:
    """What the review changed in the Story Graph, from the machine draft (analysis/story.draft.json) to the reviewed
    graph: merged or split ideas, roles, importance, viewer effect, links and rewritten claims. Ideas are matched by
    their first word (ids are renumbered when ideas merge), so a correction always names transcript words.
    The draft heuristics learn from these; the transcript and the reviewed graph are never changed."""
    if not drafted or not reviewed or reviewed.get("status") != "reviewed":
        return []
    from reels.plan.story import importance_of, links_of, viewer_effect_of

    a = {n.get("from_word"): n for n in drafted.get("nodes") or []}
    b = {n.get("from_word"): n for n in reviewed.get("nodes") or []}
    out: list[dict] = []
    ends_a = {n.get("to_word") for n in a.values()}
    ends_b = {n.get("to_word") for n in b.values()}
    def num(wid) -> int:
        try:
            return int(str(wid).rsplit("_", 1)[-1])
        except ValueError:
            return -1
    spans = [(num(n.get("from_word")), num(n.get("to_word"))) for n in b.values()]
    for w in sorted(a.keys() - b.keys()):
        # Inside a reviewed idea: merged into it. Inside none: the idea was trimmed from the reel.
        kind = "story_merged" if any(x <= num(w) <= y for x, y in spans) else "story_removed"
        out.append({"kind": kind, "from_word": w, "was": a[w].get("role"),
                    "importance": a[w].get("importance"), "claim": a[w].get("claim", "")[:80]})
    for w in sorted(b.keys() - a.keys()):
        out.append({"kind": "story_split", "from_word": w, "now": b[w].get("role"), "claim": b[w].get("claim", "")[:80]})
    if ends_a != ends_b and not out:
        out.append({"kind": "story_boundaries_changed", "was": len(a), "now": len(b)})
    resolved = {"importance": importance_of, "viewer_effect": viewer_effect_of}
    for w in sorted(a.keys() & b.keys()):
        x, y = a[w], b[w]
        for field in STORY_FIELDS:
            get = resolved.get(field, lambda n, f=field: n.get(f))
            if get(x) != get(y):
                out.append({"kind": f"story_{field}_changed", "from_word": w, "was": get(x), "now": get(y)})
        lx = {(k["type"], a.get(_from_of(drafted, k["to"]), {}).get("from_word")) for k in links_of(x)}
        ly = {(k["type"], b.get(_from_of(reviewed, k["to"]), {}).get("from_word")) for k in links_of(y)}
        out += [{"kind": "story_link_removed", "from_word": w, "type": t, "to_word": to} for t, to in sorted(lx - ly, key=str)]
        out += [{"kind": "story_link_added", "from_word": w, "type": t, "to_word": to} for t, to in sorted(ly - lx, key=str)]
        if " ".join(str(x.get("claim", "")).split()) != " ".join(str(y.get("claim", "")).split()):
            out.append({"kind": "story_claim_rewritten", "from_word": w, "was": x.get("claim", "")[:80],
                        "now": y.get("claim", "")[:80]})
    return out


def _from_of(story: dict, node_id: str) -> str | None:
    return next((n.get("from_word") for n in story.get("nodes") or [] if n.get("id") == node_id), None)


def _story_files(project_root: Path) -> tuple[dict | None, dict | None]:
    def read(name: str) -> dict | None:
        p = project_root / "analysis" / name
        try:
            return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
        except (OSError, ValueError):
            return None
    return read("story.draft.json"), read("story.json")


def extract(project_root: Path) -> dict:
    from reels.learn.history import first_seen

    hist = snapshots(project_root)
    # Corrections start at the first plan the creator saw (a rendered draft); earlier versions are Claude's planning.
    start = first_seen(project_root)
    versions = [load(p) for p in hist[start:]] if start is not None else [load(p) for p in hist[-1:]]
    plan_path = project_root / "edit_plan.json"
    if plan_path.exists():
        current = json.loads(plan_path.read_text(encoding="utf-8"))
        if not versions or versions[-1] != current:
            versions.append(current)
    changes = []
    for k, (a, b) in enumerate(zip(versions, versions[1:]), 1):
        changes += [{**c, "version": k + 1} for c in diff(a, b)]
    final = versions[-1] if versions else {}
    return {"project": project_root.name, "versions": len(versions), "changes": changes,
            "baseline": hist[start].name if start is not None and hist else None,
            "word_fixes": word_fixes(final, project_root / "analysis" / "words.json"),
            "qa_patches": qa_patches(project_root),
            "story_corrections": story_diff(*_story_files(project_root))}


def candidate_lessons(c: dict) -> list[str]:
    """Plain facts phrased as candidate rules; the skill keeps only those that generalise."""
    out = []
    cuts = [x for x in c["changes"] if x["kind"] == "segment_cut"]
    if cuts:
        out.append("Cut on review: " + "; ".join(f"{x['segment']} ({x['reason']})" for x in cuts[:5]))
    zooms = [x for x in c["changes"] if x["kind"] == "zoom_changed"]
    if zooms:
        lower = sum(1 for x in zooms if (x["now"] or 1) < (x["was"] or 1))
        out.append(f"Zoom changed on {len(zooms)} segment(s), {lower} lowered: punch-ins were too strong" if lower
                   else f"Zoom raised on {len(zooms)} segment(s)")
    if any(x["kind"] == "preset_changed" for x in c["changes"]):
        p = next(x for x in c["changes"] if x["kind"] == "preset_changed")
        out.append(f"Look changed from {p['was']} to {p['now']}")
    moved = [x for x in c["changes"] if x["kind"] == "insert_changed"]
    if moved:
        out.append(f"{len(moved)} insert(s) repositioned after review (check placement rules)")
    if any(p.get("caption_backing") for p in c["qa_patches"]):
        out.append("QA needed a caption backing for contrast: light clothing or background (plan for it)")
    story = c.get("story_corrections") or []
    if story:
        kinds: dict[str, int] = {}
        for x in story:
            kinds[x["kind"]] = kinds.get(x["kind"], 0) + 1
        roles = [f"{x['was']}->{x['now']}" for x in story if x["kind"] == "story_role_changed"]
        out.append("Story review changed the draft: " + ", ".join(f"{k.removeprefix('story_')} x{v}" for k, v in sorted(kinds.items()))
                   + (f" (roles {', '.join(roles[:4])})" if roles else ""))
    if c["word_fixes"]:
        out.append(f"{len(c['word_fixes'])} caption fix(es) learned into the glossary; they are suggested on the next reel")
    return out
