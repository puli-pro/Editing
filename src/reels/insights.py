"""`reels insights`: what the pipeline's own history says, across every video. Proposals, never applied.

Why (docs/autonomy-architecture-2026-12-18.md): QA reports, capability gaps and run results were written per project
and never read together, so a weakness that showed in every video never became a build task, and a slow or failing
machine looked like a pipeline problem. This reads them together:

- capability gaps that recur across videos (a picture the pipeline cannot make yet, needed again and again);
- QA checks that fail or warn in more than one video (a planner or template weakness, not one reel's bad luck);
- commands that keep failing with the same error, split into machine errors and pipeline errors (Infrastructure
  noise: a full disk or a busy GPU is not a regression);
- steps that became much slower than their own usual time;
- learning debt: finals never learned from or rated, and how much evidence the technique ranking has.

It writes `logs/insights.md` (machine-specific, like the journal) and gives `reels status` its repo-level items.
Nothing here changes a rule, a rating or the code: CLAUDE.md says learning comes only from explicit evaluations, so
each finding is a proposal for Claude and the creator to confirm. Standard library only.
"""

from __future__ import annotations

import json
import statistics
from collections import defaultdict
from pathlib import Path

from reels import journal
from reels.status import P_JUDGE, P_REPO, Item, projects

RECUR = 2                      # a finding in this many videos is a pattern, not one reel's problem
SLOW = 3.0                     # last run this many times its own median is an outlier
MIN_RUNS = 3                   # earlier successful runs needed before a median means anything


def _json(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def gaps(repo: Path) -> dict[str, list[str]]:
    """need -> videos whose Visual Plan recorded it as a capability gap."""
    out: dict[str, set] = defaultdict(set)
    for p in projects(repo):
        vis = _json(p / "analysis" / "visuals.json")
        for g in (vis or {}).get("gaps") or [] if isinstance(vis, dict) else []:
            if g.get("need"):
                out[g["need"]].add(p.name)
    return {k: sorted(v) for k, v in out.items()}


def qa_patterns(repo: Path) -> dict[tuple[str, str], list[str]]:
    """(check, level) -> videos whose latest QA report has it at fail or warn."""
    out: dict[tuple, set] = defaultdict(set)
    for p in projects(repo):
        rep = _json(p / "qa" / "qa_report.json")
        for f in (rep or {}).get("findings") or [] if isinstance(rep, dict) else []:
            if f.get("level") in ("fail", "warn") and f.get("check"):
                out[(f["check"], f["level"])].add(p.name)
    return {k: sorted(v) for k, v in out.items()}


def failure_streaks(rows: list[dict]) -> list[dict]:
    """Command + project whose last two top runs failed with the same error: retrying will not help."""
    last: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        last[(r.get("command"), r.get("slug"))].append(r)
    out = []
    for (cmd, slug), runs in last.items():
        if len(runs) >= 2 and not runs[-1].get("ok") and not runs[-2].get("ok") \
                and (runs[-1].get("error") or "") == (runs[-2].get("error") or ""):
            out.append({"command": cmd, "slug": slug, "error": runs[-1].get("error") or "(no message)",
                        "kind": runs[-1].get("error_kind") or "pipeline", "at": runs[-1].get("at")})
    return out


def slow_steps(rows: list[dict]) -> list[dict]:
    """A command whose latest successful run took SLOW times its own median of earlier successful runs."""
    by: dict[str, list[float]] = defaultdict(list)
    for r in rows:
        if r.get("ok") and isinstance(r.get("seconds"), (int, float)):
            by[r.get("command") or ""].append(float(r["seconds"]))
    out = []
    for cmd, secs in by.items():
        if len(secs) > MIN_RUNS:
            med = statistics.median(secs[:-1])
            if med >= 1.0 and secs[-1] > SLOW * med:
                out.append({"command": cmd, "last": round(secs[-1], 1), "median": round(med, 1)})
    return out


def failure_rates(rows: list[dict]) -> dict[str, dict]:
    """command -> runs, pipeline failures, machine failures."""
    out: dict[str, dict] = defaultdict(lambda: {"runs": 0, "pipeline": 0, "infrastructure": 0})
    for r in rows:
        c = out[r.get("command") or "?"]
        c["runs"] += 1
        if not r.get("ok"):
            c[r.get("error_kind") or "pipeline"] += 1
    return dict(out)


def learning(repo: Path) -> dict:
    """How much the pipeline has been taught: ratings, lessons, rated techniques, finals not learned from."""
    lines = [ln for ln in _read(repo / "learnings" / "ratings.jsonl").splitlines() if ln.strip()]
    stats = _json(repo / "learnings" / "technique_stats.json") or {}
    lessons = sum(1 for ln in _read(repo / "learnings" / "LESSONS.md").splitlines() if ln.startswith("- "))
    finals = [p.name for p in projects(repo) if (p / "renders" / "final" / f"{p.name}.mp4").exists()]
    unlearned = [s for s in finals if not (repo / "learnings" / "corrections" / f"{s}.json").exists()]
    return {"ratings": len(lines), "rated_techniques": sum(1 for v in stats.values() if (v or {}).get("rated")),
            "lessons": lessons, "finals": finals, "not_learned": unlearned}


def _read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8")
    except OSError:
        return ""


def analyse(repo: Path) -> dict:
    rows = [r for r in journal.read(repo) if not r.get("parent")] or []
    every = journal.read(repo)
    return {"gaps": gaps(repo), "qa": qa_patterns(repo), "streaks": failure_streaks(every),
            "slow": slow_steps(every), "rates": failure_rates(rows), "learning": learning(repo),
            "runs": len(every)}


def attention(repo: Path, found: dict | None = None) -> list[Item]:
    """Repo-level attention items for `reels status`."""
    f = found or analyse(repo)
    items: list[Item] = []
    for need, vids in sorted(f["gaps"].items(), key=lambda kv: -len(kv[1])):
        if len(vids) >= RECUR:
            items.append(Item("", f"gap-{need}", "claude", P_REPO,
                              f"Capability gap '{need}' in {len(vids)} videos: a build task for the pipeline",
                              ", ".join(vids), "insights", paths=["library/capabilities.yaml"]))
    for (check, level), vids in sorted(f["qa"].items(), key=lambda kv: (kv[0][1] != "fail", -len(kv[1]))):
        if len(vids) >= RECUR:
            items.append(Item("", f"qa-pattern-{check}", "claude", P_REPO,
                              f"QA '{check}' {'fails' if level == 'fail' else 'warns'} in {len(vids)} videos: fix it in the pipeline",
                              ", ".join(vids), "insights"))
    for s in f["streaks"]:
        where = s["slug"] or ""
        if s["kind"] == "infrastructure":
            items.append(Item(where, f"infra-{s['command']}", "creator", P_JUDGE,
                              f"`reels {s['command']}` failed twice on the machine, not the pipeline: {s['error'][:110]}",
                              "free disk, memory or the GPU, then run it again", s["command"] + (f" {where}" if where else "")))
        else:
            items.append(Item(where, f"failing-{s['command']}", "claude", P_JUDGE,
                              f"`reels {s['command']}` failed twice with the same error: {s['error'][:110]}",
                              "retrying will not help; read the journal", "journal" + (f" {where}" if where else "") + " --failed"))
    return items


def markdown(found: dict) -> str:
    L = ["# Insights across every video", "",
         "Written by `reels insights` from the QA reports, Visual Plans and the run journal. These are proposals: "
         "a pattern becomes a rule, a rating or code only when Claude and the creator confirm it.", ""]
    lr = found["learning"]
    L += ["## Learning", "",
          f"- Ratings: {lr['ratings']}; techniques with a rating: {lr['rated_techniques']}; lessons: {lr['lessons']}.",
          f"- Finals: {', '.join(lr['finals']) or 'none'}; not learned from yet: {', '.join(lr['not_learned']) or 'none'}.", ""]
    L += ["## Capability gaps (what the pipeline could not show)", ""]
    L += [f"- `{k}`: {len(v)} video(s) ({', '.join(v)})" for k, v in sorted(found["gaps"].items(), key=lambda kv: -len(kv[1]))] or ["- none recorded"]
    L += ["", "## QA findings by check (latest report of each video)", ""]
    L += [f"- {lvl.upper()} `{chk}`: {len(v)} video(s) ({', '.join(v)})"
          for (chk, lvl), v in sorted(found["qa"].items(), key=lambda kv: (kv[0][1] != "fail", -len(kv[1])))] or ["- none"]
    L += ["", f"## Runs ({found['runs']} in the journal)", ""]
    rates = found["rates"]
    if rates:
        L += ["| Command | Runs | Pipeline failures | Machine failures |", "|---|---|---|---|"]
        L += [f"| {c} | {r['runs']} | {r['pipeline']} | {r['infrastructure']} |"
              for c, r in sorted(rates.items(), key=lambda kv: -kv[1]["runs"])]
    else:
        L += ["- no runs recorded yet (the journal starts with this change)"]
    if found["streaks"]:
        L += ["", "### Failing twice in a row", ""]
        L += [f"- `reels {s['command']}` {s['slug'] or ''} ({s['kind']}): {s['error']}" for s in found["streaks"]]
    if found["slow"]:
        L += ["", "### Slower than usual", ""]
        L += [f"- `reels {s['command']}`: last {s['last']} s, usually {s['median']} s" for s in found["slow"]]
    return "\n".join(L) + "\n"


def write(repo: Path) -> tuple[Path, dict]:
    found = analyse(repo)
    out = repo / "logs" / "insights.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(markdown(found), encoding="utf-8")
    return out, found
