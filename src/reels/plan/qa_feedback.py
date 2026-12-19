"""QA findings as constraints for the next build: the pipeline corrects its own plan from what the draft showed.

Why (pipeline audit 2026-12-15 §4, creator 2026-12-18): `reels qa` measured story and motion problems (a 10 s window
where nothing changes, an idea that wanted a picture and got none, framing that moves at most cuts), but only
whitelisted mechanical fields could be patched. Everything else waited for someone to re-plan by hand. Now:

    render --draft -> qa (writes analysis/qa_constraints.json) -> plan build (visuals and pacing read it) -> draft

Each finding goes to the part that can act on it:
- `visuals`: a still window or an uncovered idea becomes a strong need on the idea under it, so discovery looks for a
  picture there. The usual limits still hold (no third graphic in a row, the picture budget, hook and ask on the face).
- `pacing`: framing that changes at too many cuts lengthens the dwell between framing changes.
- `claude`: story findings (hook payoff, opening line, pacing arc, variety, series title, caption impact) need judgment.
- `pipeline`: motion findings the plan cannot fix (eye jump, steady speaker, skin tone) are code work; `reels insights`
  collects them across videos.

The file belongs to the render it came from. A newer draft's QA replaces it; a build never edits it. Nothing here
renders or approves anything.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

LEVERS = {"change density": "visuals", "beat coverage": "visuals", "cut rhythm": "pacing",
          "hook payoff": "claude", "story judgment": "claude", "opening line": "claude", "pacing arc": "claude", "variety": "claude",
          "persistent title": "claude", "caption impact": "claude", "slip shown": "claude",
          "eye line": "pipeline", "speaker position": "pipeline", "skin tone": "pipeline"}
NEED_STRENGTH = 0.8                    # above discovery's 0.5 floor and its 0.6 asset floor
DWELL_SCALE = {"fail": 1.5, "warn": 1.25}
WINDOW_S = 10.0


def path(project) -> Path:
    return project.analysis / "qa_constraints.json"


def from_report(report: dict) -> list[dict]:
    """The report's actionable rows: fail or warn on a check with a lever. A beat-coverage row the Visual Plan already
    recorded as a capability gap or a deliberate face hold is not actionable (nothing to add)."""
    out = []
    for f in report.get("findings") or []:
        lever = LEVERS.get(f.get("check"))
        if not lever or f.get("level") not in ("fail", "warn"):
            continue
        data = f.get("data") or {}
        if f["check"] == "beat coverage" and (data.get("recorded_gap") or data.get("decided_hold") or data.get("held")):
            continue
        out.append({"check": f["check"], "level": f["level"], "lever": lever, "message": f.get("message", ""),
                    "data": data})
    return out


def write(project, report: dict) -> Path | None:
    """analysis/qa_constraints.json from this QA report (removed when nothing is actionable)."""
    rows = from_report(report)
    p = path(project)
    if not rows:
        if p.exists():
            p.unlink()
        return None
    doc = {"render": report.get("render"), "checked_at": report.get("checked_at")
           or datetime.now().astimezone().isoformat(timespec="seconds"), "constraints": rows}
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return p


def load(project) -> list[dict]:
    p = path(project)
    if not p.exists():
        return []
    try:
        return list(json.loads(p.read_text(encoding="utf-8")).get("constraints") or [])
    except (ValueError, OSError):
        return []


def visual_needs(constraints: list[dict], items: list[dict]) -> dict[str, list[dict]]:
    """{node: [need]} for the Visual Plan: the idea under a still window, and an idea QA found uncovered."""
    out: dict[str, list[dict]] = {}

    def add(node: str, why: str) -> None:
        out.setdefault(node, []).append({"kind": "attention_reset", "strength": NEED_STRENGTH, "evidence": f"QA: {why}"})

    for c in constraints:
        if c.get("lever") != "visuals":
            continue
        d = c.get("data") or {}
        if c["check"] == "beat coverage" and d.get("node"):
            add(str(d["node"]), "the last draft showed nothing for this idea")
        elif c["check"] == "change density" and isinstance(d.get("at"), (int, float)):
            lo, hi = float(d["at"]), float(d["at"]) + WINDOW_S
            faces = [(min(hi, float(i.get("end", 0))) - max(lo, float(i.get("start", 0))), i) for i in items
                     if (i.get("choice") or {}).get("type") == "face" and i.get("role") not in ("hook", "cta")]
            faces = [(ov, i) for ov, i in faces if ov > 0]
            if faces:
                ov, it = max(faces, key=lambda x: x[0])
                add(str(it["node"]), f"the last draft changed {'nothing' if c['level'] == 'fail' else 'too little'} on "
                                     f"screen from {lo:.1f} s to {hi:.1f} s")
    return out


def dwell_scale(constraints: list[dict]) -> float:
    """How much longer to hold a framing between changes: framing moved at too many cuts in the last draft."""
    scale = 1.0
    for c in constraints:
        if c.get("lever") == "pacing" and c["check"] == "cut rhythm":
            scale = max(scale, DWELL_SCALE.get(c.get("level"), 1.0))
    return scale


def summary(constraints: list[dict]) -> str:
    by: dict[str, int] = {}
    for c in constraints:
        by[c["lever"]] = by.get(c["lever"], 0) + 1
    return ", ".join(f"{n} for {k}" for k, n in sorted(by.items()))
