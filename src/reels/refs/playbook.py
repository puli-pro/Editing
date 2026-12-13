"""The editing playbook (library/playbook/): formats, story spines, hook archetypes, pacing modes, sound cues and the
release checklist, consolidated from the knowledge base (Knowledge_base_for editing.md, Parts II and III).

`suggest(profile)` reads a video's profile signals and returns, best first: the content formats it looks like, three
story spines to compare (the least clichéd of the best-fitting ones first), hook archetypes, a pacing mode and the
nearest preset. It is a starting point for the plan, not a decision: the Compatibility Engine still selects the
techniques, and the creator and Claude still choose the spine.

Code measures and ranks; Claude judges. Every list here is data in YAML, validated against the signal vocabulary,
the technique library, the Story Graph roles and the presets, so the playbook cannot drift from the pipeline.
"""

from __future__ import annotations

from pathlib import Path

from reels.paths import find_repo_root
from reels.project import load_yaml

SEVERITIES = ("blocker", "warning", "polish")
CHECK_STATUSES = ("automated", "partial", "review", "not_yet")
CUE_STATUSES = ("auto", "moment", "not_yet")
CUT_STATUSES = ("built", "candidate")
LABELS = ("source_fact", "synthesis")


def play_dir(repo: Path | None = None) -> Path:
    return (repo or find_repo_root()) / "library" / "playbook"


def load(repo: Path | None = None) -> dict:
    d = play_dir(repo)
    pacing = load_yaml(d / "pacing.yaml") or {}
    return {
        "formats": list(load_yaml(d / "formats.yaml") or []),
        "structures": list(load_yaml(d / "structures.yaml") or []),
        "hooks": list(load_yaml(d / "hooks.yaml") or []),
        "modes": list(pacing.get("modes") or []),
        "cuts": list(pacing.get("cuts") or []),
        "intensity": list(pacing.get("intensity") or []),
        "cues": list(load_yaml(d / "sfx_cues.yaml") or []),
        "checklist": list(load_yaml(d / "qa_checklist.yaml") or []),
    }


def validate(pb: dict, techniques: list[dict], repo: Path | None = None) -> list[str]:
    from reels.plan.story import HOOK_FORMULAS, ROLES
    from reels.refs.profile import SIGNALS

    repo = repo or find_repo_root()
    presets = {p.stem for p in (repo / "presets").glob("*.yaml")}
    tech = {t.get("id") for t in techniques}
    errors: list[str] = []

    def ids(kind: str) -> set:
        items = pb[kind]
        seen = [x.get("id") for x in items]
        for x in set(i for i in seen if seen.count(i) > 1):
            errors.append(f"{kind}: duplicate id {x!r}")
        return set(seen)

    spines, hooks, modes, cuts = ids("structures"), ids("hooks"), ids("modes"), ids("cuts")
    ids("formats")
    ids("checklist")

    def signals(where: str, names) -> None:
        for s in names or []:
            if s not in SIGNALS:
                errors.append(f"{where}: unknown signal {s!r}")

    def techs(where: str, names) -> None:
        for t in names or []:
            if t not in tech:
                errors.append(f"{where}: unknown technique {t!r}")

    for f in pb["formats"]:
        w = f"formats.yaml:{f.get('id')}"
        det = f.get("detect") or {}
        signals(w, [*(det.get("all") or []), *(det.get("any") or []), *(det.get("avoid") or [])])
        if f.get("preset") not in presets:
            errors.append(f"{w}: preset {f.get('preset')!r} not in presets/")
        if f.get("pacing") not in modes:
            errors.append(f"{w}: pacing {f.get('pacing')!r} not in pacing.yaml modes")
        for s in f.get("spines") or []:
            if s not in spines:
                errors.append(f"{w}: unknown spine {s!r}")
        for h in f.get("hooks") or []:
            if h not in hooks:
                errors.append(f"{w}: unknown hook archetype {h!r}")
        techs(w, f.get("prefer"))
        techs(w, f.get("avoid_techniques"))
        if set(f.get("prefer") or []) & set(f.get("avoid_techniques") or []):
            errors.append(f"{w}: a technique is both preferred and avoided")
    for s in pb["structures"]:
        w = f"structures.yaml:{s.get('id')}"
        signals(w, [*(s.get("fits") or []), *(s.get("avoid") or [])])
        if not s.get("beats"):
            errors.append(f"{w}: no beats")
        for b in s.get("beats") or []:
            if b.get("role") not in ROLES:
                errors.append(f"{w}: beat role {b.get('role')!r} is not a Story Graph role ({', '.join(ROLES)})")
        for h in s.get("hooks") or []:
            if h not in hooks:
                errors.append(f"{w}: unknown hook archetype {h!r}")
        if s.get("cliche") not in (0, 1, 2):
            errors.append(f"{w}: cliche must be 0, 1 or 2")
        if s.get("label") not in LABELS:
            errors.append(f"{w}: label must be one of {', '.join(LABELS)}")
    for h in pb["hooks"]:
        w = f"hooks.yaml:{h.get('id')}"
        signals(w, h.get("fits"))
        techs(w, h.get("techniques"))
        if h.get("formula") not in HOOK_FORMULAS:
            errors.append(f"{w}: formula {h.get('formula')!r} is not a Story Graph hook_formula")
    for m in pb["modes"]:
        w = f"pacing.yaml:{m.get('id')}"
        signals(w, m.get("fits"))
        if m.get("preset") not in presets:
            errors.append(f"{w}: preset {m.get('preset')!r} not in presets/")
        for c in m.get("cuts") or []:
            if c not in cuts:
                errors.append(f"{w}: unknown cut {c!r}")
    for c in pb["cuts"]:
        w = f"pacing.yaml:cut {c.get('id')}"
        if c.get("technique"):
            techs(w, [c["technique"]])
        if c.get("reels") not in CUT_STATUSES:
            errors.append(f"{w}: reels must be built or candidate")
    for q in pb["cues"]:
        if q.get("reels") not in CUE_STATUSES:
            errors.append(f"sfx_cues.yaml:{q.get('event')}: reels must be one of {', '.join(CUE_STATUSES)}")
    for c in pb["checklist"]:
        w = f"qa_checklist.yaml:{c.get('id')}"
        if c.get("severity") not in SEVERITIES:
            errors.append(f"{w}: severity must be one of {', '.join(SEVERITIES)}")
        if (c.get("reels") or {}).get("status") not in CHECK_STATUSES:
            errors.append(f"{w}: reels.status must be one of {', '.join(CHECK_STATUSES)}")
    return errors


def _fit(spec: dict, signals: dict) -> tuple[bool, float, list[str]]:
    """(fits, score, signals that earned it) for a detect block {all, any, avoid}."""
    need_all = spec.get("all") or []
    need_any = spec.get("any") or []
    if any(s not in signals for s in need_all) or any(s in signals for s in spec.get("avoid") or []):
        return False, 0.0, []
    hits = [s for s in [*need_all, *need_any] if s in signals]
    if need_any and not any(s in signals for s in need_any):
        return False, 0.0, []
    return True, 1.5 * len(need_all) + len([s for s in need_any if s in signals]), hits


def rank_formats(pb: dict, signals: dict) -> list[dict]:
    out = []
    for f in pb["formats"]:
        ok, score, hits = _fit(f.get("detect") or {}, signals)
        if not ok:
            continue
        if not (f.get("detect") or {}).get("any") and not (f.get("detect") or {}).get("all"):
            score = 0.1                                  # the default: always fits, always last
        out.append({"id": f["id"], "name": f["name"], "score": round(score, 2), "because": hits, "format": f})
    out.sort(key=lambda x: (-x["score"], x["id"]))
    return out


def rank_spines(pb: dict, signals: dict, formats: list[dict], n: int = 3) -> list[dict]:
    """Three spines to compare: fit to the footage, a bonus for the leading format's own list, then least clichéd."""
    lead = formats[0]["format"].get("spines") or [] if formats else []
    out = []
    for s in pb["structures"]:
        if any(a in signals for a in s.get("avoid") or []):
            continue
        hits = [x for x in s.get("fits") or [] if x in signals]
        bonus = 1.0 if s["id"] in lead else 0.0
        out.append({"id": s["id"], "name": s["name"], "fit": len(hits) + bonus, "cliche": s.get("cliche", 1),
                    "because": hits, "beats": s.get("beats") or [], "payoff": s.get("payoff", ""), "hooks": s.get("hooks") or []})
    out.sort(key=lambda x: (-x["fit"], x["cliche"], x["id"]))
    top = out[:n]
    # The least clichéd of the best-fitting goes first (knowledge base 9.2 rule 6), but never one that fits worse.
    best = top[0]["fit"] if top else 0
    top.sort(key=lambda x: (x["fit"] < best, x["cliche"], -x["fit"], x["id"]))
    return top


def rank_hooks(pb: dict, signals: dict, formats: list[dict], spines: list[dict], n: int = 3) -> list[dict]:
    wanted = set((formats[0]["format"].get("hooks") or []) if formats else []) | {h for s in spines[:1] for h in s["hooks"]}
    out = []
    for h in pb["hooks"]:
        hits = [x for x in h.get("fits") or [] if x in signals]
        score = len(hits) + (1.0 if h["id"] in wanted else 0.0)
        if score:
            out.append({"id": h["id"], "name": h["name"], "score": score, "because": hits, "formula": h.get("formula"),
                        "techniques": h.get("techniques") or [], "treatment": h.get("treatment", "")})
    out.sort(key=lambda x: (-x["score"], x["id"]))
    return out[:n]


def rank_mode(pb: dict, signals: dict, formats: list[dict]) -> dict | None:
    lead = formats[0]["format"].get("pacing") if formats else None
    best = None
    for m in pb["modes"]:
        hits = [x for x in m.get("fits") or [] if x in signals]
        score = len(hits) + (1.5 if m["id"] == lead else 0.0)
        cand = {"id": m["id"], "name": m["name"], "score": score, "because": hits, "preset": m.get("preset"),
                "behaviour": m.get("behaviour", ""), "cuts": m.get("cuts") or []}
        if best is None or (score, m["id"] == lead) > (best["score"], best["id"] == lead):
            best = cand
    return best


def suggest(pb: dict, profile: dict) -> dict:
    signals = profile.get("signals") or {}
    formats = rank_formats(pb, signals)
    spines = rank_spines(pb, signals, formats)
    hooks = rank_hooks(pb, signals, formats, spines)
    mode = rank_mode(pb, signals, formats)
    lead = formats[0]["format"] if formats else {}
    return {"slug": profile.get("slug"), "signals": sorted(signals),
            "formats": [{k: v for k, v in f.items() if k != "format"} for f in formats[:3]],
            "format": {k: lead.get(k) for k in ("id", "name", "evidence", "grammar", "preset", "prefer",
                                                 "avoid_techniques", "captions", "sound", "fallback", "qa")},
            "spines": spines, "hooks": hooks, "pacing": mode}


def markdown(s: dict) -> str:
    f = s["format"]
    lines = [f"# Playbook for {s.get('slug') or 'this video'}", "",
             "Generated by `reels playbook`. A starting point for the plan: compare the spines, pick one and say why in "
             "plan.md. Techniques still come from `reels techniques select`.", "",
             "## Format", ""]
    for k, x in enumerate(s["formats"]):
        lines.append(f"{k + 1}. **{x['name']}** (`{x['id']}`, score {x['score']}): {', '.join(x['because']) or 'default'}")
    lines += ["", f"Lead format **{f.get('name')}**: evidence {f.get('evidence')}; grammar {f.get('grammar')}.",
              f"- Nearest preset: `{f.get('preset')}`",
              f"- Captions: {f.get('captions')}", f"- Sound: {f.get('sound')}", f"- Fallback: {f.get('fallback')}",
              f"- Reach for: {', '.join(f'`{t}`' for t in f.get('prefer') or [])}",
              f"- Stay away from: {', '.join(f'`{t}`' for t in f.get('avoid_techniques') or []) or 'nothing specific'}",
              f"- QA hardest on: {', '.join(f.get('qa') or [])}", "",
              "## Three story spines to compare", ""]
    st = s.get("steering")
    if st:
        lines[lines.index("## Three story spines to compare")] = (
            f"Technique selection is steered by **{st['name']}** ({st['why']}): `reels techniques select` raises "
            f"{', '.join(f'`{t}`' for t in st['prefer']) or 'nothing'} and leaves out "
            f"{', '.join(f'`{t}`' for t in st['avoid']) or 'nothing'} unless the footage demands it. Fix it with "
            "`reels playbook <slug> --format <id>` (or `none`).\n\n## Three story spines to compare")
    for k, sp in enumerate(s["spines"]):
        tag = " (suggested: least clichéd of the best fits)" if k == 0 else ""
        lines.append(f"{k + 1}. **{sp['name']}**{tag}: fits {', '.join(sp['because']) or 'by format'}; cliché {sp['cliche']}/2")
        lines.append("   " + " -> ".join(f"{b['role']} ({b['purpose']})" for b in sp["beats"]))
        lines.append(f"   Payoff: {sp['payoff']}")
    lines += ["", "## Hook archetypes", ""]
    for h in s["hooks"]:
        lines.append(f"- **{h['name']}** (Story Graph hook_formula `{h['formula']}`): {h['treatment']} "
                     f"Techniques: {', '.join(f'`{t}`' for t in h['techniques'])}")
    p = s.get("pacing") or {}
    if p:
        lines += ["", "## Pacing", "", f"**{p['name']}** (preset nearest: `{p['preset']}`): {p['behaviour']} "
                  f"Cuts: {', '.join(p['cuts'])}."]
    lines += ["", "Rules that always apply: library/playbook/decision_policy.md.", ""]
    return "\n".join(lines)


# --- the format as an input to selection ---------------------------------------------------------------------------

def format_by_id(pb: dict, fid: str) -> dict | None:
    return next((f for f in pb["formats"] if f["id"] == fid), None)


def steer(fmt: dict | None, why: str = "") -> dict | None:
    """What the Compatibility Engine needs from a format: techniques to reach for and to stay away from."""
    if not fmt:
        return None
    return {"id": fmt["id"], "name": fmt.get("name", fmt["id"]), "prefer": list(fmt.get("prefer") or []),
            "avoid": list(fmt.get("avoid_techniques") or []), "preset": fmt.get("preset"), "why": why}


def format_for(profile: dict, project=None, repo: Path | None = None) -> dict | None:
    """The format that steers selection for this video.

    Order: the planner's own choice (`analysis/format.json` {"format": id}, written by `reels playbook <slug>
    --format <id>`; "none" turns steering off), then the playbook's best match for the profile's signals. The default
    talking-head format steers only lightly (it prefers three basics and avoids nothing)."""
    import json

    pb = load(repo)
    if project is not None:
        p = project.analysis / "format.json"
        if p.exists():
            try:
                fid = json.loads(p.read_text(encoding="utf-8")).get("format")
            except (OSError, ValueError):
                fid = None
            if fid == "none":
                return None
            f = format_by_id(pb, fid) if fid else None
            if f:
                return steer(f, "chosen in analysis/format.json")
    ranked = rank_formats(pb, profile.get("signals") or {})
    if not ranked:
        return None
    top = ranked[0]
    return steer(top["format"], f"playbook match: {', '.join(top['because']) or 'default'}")


# --- the release call (knowledge base 30.1, 30.3) -------------------------------------------------------------------

def release(findings: list[dict], checklist: list[dict]) -> dict:
    """Label each QA finding with its checklist item and severity, and make the release call.

    blocked       a finding failed (any failure blocks, as `reels qa` always has), listed with its severity
    needs_review  nothing failed, but a blocker or warning item warned, or a blocker item is checked only by eye
    ready         nothing failed or warned on a blocker or warning item

    `human` lists the checklist items no automated check covers, so the frame review and the creator know what is
    still theirs to look at."""
    by_finding: dict[str, dict] = {}
    for item in checklist:
        for name in item.get("findings") or []:
            by_finding.setdefault(name, item)
    labelled = []
    for f in findings:
        item = by_finding.get(f.get("check"))
        labelled.append({"check": f.get("check"), "level": f.get("level"), "message": f.get("message"),
                         "item": item["id"] if item else None,
                         "severity": item["severity"] if item else ("blocker" if f.get("level") == "fail" else "warning")})
    fails = [x for x in labelled if x["level"] == "fail"]
    warns = [x for x in labelled if x["level"] == "warn" and x["severity"] in ("blocker", "warning")]
    human = [{"id": c["id"], "check": c["check"], "severity": c["severity"], "where": (c.get("reels") or {}).get("where")}
             for c in checklist if (c.get("reels") or {}).get("status") in ("review", "partial", "not_yet")
             and c["severity"] != "polish"]
    status = "blocked" if fails else ("needs_review" if warns or any(h["severity"] == "blocker" for h in human) else "ready")
    return {"status": status,
            "blockers": [x for x in fails],
            "warnings": warns,
            "human": human}
