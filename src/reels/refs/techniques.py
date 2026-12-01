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
APPLY_KEYS = ("insert_template", "insert_pip", "moment", "transition", "preset", "plan", "auto")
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
            elif k == "moment" and v not in moments:
                errors.append(f"{where}: moment type {v!r} is not in library/moments.yaml")
            elif k == "transition" and v not in ("ease", "cut", "flash"):
                errors.append(f"{where}: transition must be ease, cut or flash")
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
    blocked = [s for s in t.get("avoid") or [] if s in signals]
    if blocked:
        return False, [], f"avoided on {', '.join(blocked)}"
    hits = [s for s in [*need_all, *need_any] if s in signals]
    if need_any and not any(s in signals for s in need_any):
        return False, [], f"none of {', '.join(need_any)}"
    if not need_any and not need_all and not t.get("core"):
        return False, [], "no signal earns it (generic, not core)"
    return True, list(dict.fromkeys(hits)), ""


def outcome_score(t: dict) -> float:
    s = t.get("_stats") or {}
    used = s.get("used", 0)
    if not used:
        return 0.0
    return round((s.get("kept", 0) + 2 * s.get("added", 0) - 1.5 * s.get("removed", 0)) / used, 3)


def select(items: list[dict], profile: dict) -> dict:
    """The recipe for one video: what to use, why, how to apply it, how to verify it; and what was left out."""
    signals = profile.get("signals") or {}
    duration = float(profile.get("duration_s") or 45)
    budget = max(3.0, round(duration / SECONDS_PER_UNIT, 1))
    by_id = {t["id"]: t for t in items}
    fits = {}
    for t in items:
        ok, hits, why = relevant(t, signals)
        fits[t["id"]] = (ok, hits, why)
    scored = []
    for t in items:
        ok, hits, _ = fits[t["id"]]
        if not ok or t.get("status") == "candidate":
            continue
        pair_bonus = 0.5 * sum(1 for p in t.get("pairs_with") or [] if fits.get(p, (False,))[0])
        # Specific beats generic: a signal the technique demands (`all`) says more than one it merely accepts.
        specific = 0.4 * len((t.get("signals") or {}).get("all") or [])
        score = (evidence_weight(t) + 0.6 * len(hits) + specific + outcome_score(t) + pair_bonus
                 + (0.5 if t.get("status") == "proven" else 0.0))
        scored.append((round(score, 3), t, hits))
    scored.sort(key=lambda p: (not p[1].get("core"), -p[0], p[1]["id"]))
    chosen, left, slots, spent = [], [], {}, 0.0
    # Dependent techniques (`requires`: any of these ids) are decided after the ones they lean on.
    scored.sort(key=lambda p: bool(p[1].get("requires")))
    for score, t, hits in scored:
        req = t.get("requires") or []
        if req and not any(c["id"] in req for c in chosen):
            left.append({"id": t["id"], "why": f"needs one of {', '.join(req)} in the recipe"})
            continue
        cost = 0.0 if t.get("core") else float(t.get("cost", 1))
        slot = t.get("slot")
        clash = next((c["id"] for c in chosen if t["id"] in (c.get("conflicts") or [])
                      or c["id"] in (t.get("conflicts") or [])), None)
        if slot and slot in slots:
            left.append({"id": t["id"], "why": f"slot {slot} taken by {slots[slot]}"})
            continue
        if clash:
            left.append({"id": t["id"], "why": f"conflicts with {clash}"})
            continue
        if spent + cost > budget:
            left.append({"id": t["id"], "why": f"over the density budget ({budget:g} units for {duration:g} s)"})
            continue
        spent += cost
        if slot:
            slots[slot] = t["id"]
        chosen.append({"id": t["id"], "category": t["category"], "name": t["name"], "score": score,
                       "core": bool(t.get("core")), "cost": cost, "status": t["status"],
                       "because": {s: signals[s] for s in hits}, "apply": t.get("apply") or {},
                       "verify": t.get("verify") or [], "conflicts": t.get("conflicts") or [],
                       "sources": sorted({e["source"] for e in t.get("evidence") or []})})
    for t in items:
        ok, _, why = fits[t["id"]]
        if not ok:
            left.append({"id": t["id"], "why": why})
        elif t.get("status") == "candidate":
            left.append({"id": t["id"], "why": "idea not built yet (candidate)"})
    order = {c: k for k, c in enumerate(CATEGORIES)}
    chosen.sort(key=lambda c: (order.get(c["category"], 99), not c["core"], -c["score"]))
    return {"slug": profile.get("slug"), "duration_s": duration, "budget": budget, "spent": round(spent, 2),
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
        if k == "auto":
            continue
        if k == "insert_template":
            checks.append(any(_insert_template(i) == v or _insert_template(i).startswith(v) for i in inserts))
        elif k == "insert_pip":
            checks.append(any(i.get("pip") for i in inserts))
        elif k == "moment":
            checks.append(any(m.get("type") == v for m in plan.get("moments") or []))
        elif k == "transition":
            checks.append(any(s.get("transition") == v for s in plan.get("segments") or []) or v == "ease")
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
            if r is False:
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

def record_outcomes(items: list[dict], first: tuple[dict, dict], last: tuple[dict, dict],
                    repo: Path | None = None) -> dict:
    """Compare the first plan with the final one: techniques kept, removed by the creator, or added later.
    `first` and `last` are (plan, preset). Updates learnings/technique_stats.json; returns this reel's changes."""
    a = {t["id"] for t in items if realised(t, *first)}
    b = {t["id"] for t in items if realised(t, *last)}
    change = {"kept": sorted(a & b), "removed": sorted(a - b), "added": sorted(b - a)}
    p = stats_path(repo)
    stats = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    for tid in a | b:
        s = stats.setdefault(tid, {"used": 0, "kept": 0, "removed": 0, "added": 0})
        s["used"] += 1
    for k in ("kept", "removed", "added"):
        for tid in change[k]:
            stats[tid][k] += 1
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(stats, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return change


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
    for link in card.get("techniques") or []:
        if isinstance(link, dict) and link.get("id") in known:
            found.setdefault(link["id"], []).append({
                "source": source, "kind": "observed", "confidence": round(float(link.get("confidence", 0.5)), 2),
                "at": ", ".join(link.get("evidence") or []) or "card", "note": str(link.get("note", ""))[:160]})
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
    return {"ref": ref_id, "evidence_added": added, "matched": sorted(found), "inbox": inbox}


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
