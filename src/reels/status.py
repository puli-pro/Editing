"""`reels status`: the observer. What needs attention in every project, why, who owns it, and the exact next command.

Why (docs/autonomy-architecture-2026-12-18.md): the pipeline only moved when someone remembered the next command.
Three projects sat with takes and no ingest; a rendered final was never learned from; the creator's blockers (a
stock key, missing words, a stale approval) were buried in long reports. The observer reads the disk, never a
memory, and turns it into a short list of attention items.

Each item has an owner:
- `code`: a safe step the autopilot (`reels next`, `reels watch`) may run unasked (`auto: true`). Safe means it
  measures or plans and renders nothing: ingest, plan build, qa on an existing render.
- `claude`: a judgment step (review the story or the meaning, write or fix the plan, record what was learned).
- `creator`: only the creator can do it (approve, add a key, answer a question, ask for a render).
Nothing here renders a video or touches approved.json. Standard library only: the session-start hook imports it.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".mkv"}
STOCK_KEYS = ("PEXELS_API_KEY", "PIXABAY_API_KEY")

# Lower is more urgent. Creator blockers first (only they can unblock), then what code can do now, then judgment,
# then renders waiting for the creator's ask, then learning.
P_BLOCKER, P_CODE, P_JUDGE, P_ASK, P_LEARN, P_REPO = 1, 2, 3, 4, 5, 6


@dataclass
class Item:
    project: str                     # slug, or "" for the whole repo
    kind: str                        # stable id of the rule that raised it, e.g. "ingest", "story-review"
    owner: str                       # code | claude | creator
    priority: int
    title: str                       # one plain line
    why: str = ""                    # the evidence, short
    command: str = ""                # exact command line, without `uv run`
    auto: bool = False               # the autopilot may run `command` unasked
    paths: list[str] = field(default_factory=list)   # where to read more (just-in-time, never pasted)


def _mtime(p: Path) -> float:
    try:
        return p.stat().st_mtime
    except OSError:
        return 0.0


def _json(p: Path) -> dict | list | None:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def _takes(root: Path) -> list[Path]:
    raw = root / "raw"
    return sorted(p for p in raw.glob("*") if p.suffix.lower() in VIDEO_EXTS) if raw.is_dir() else []


def _latest(folder: Path, pattern: str = "*.mp4") -> Path | None:
    files = sorted(folder.glob(pattern), key=_mtime) if folder.is_dir() else []
    return files[-1] if files else None


def project_items(root: Path, repo: Path | None = None) -> list[Item]:
    """Attention items for one project folder, from what is on disk."""
    slug = root.name
    repo = repo or root.parent.parent
    a = root / "analysis"
    items: list[Item] = []
    add = items.append
    takes = _takes(root)
    words = a / "words.json"
    if not takes:
        if not (root / "edit_plan.json").exists():
            add(Item(slug, "no-takes", "creator", P_BLOCKER, "No takes yet: put the recordings in raw/",
                     paths=[str(root / "raw")]))
        return items
    newest_take = max(_mtime(t) for t in takes)
    if not words.exists():
        add(Item(slug, "ingest", "code", P_CODE, f"{len(takes)} take(s) waiting to be measured",
                 "raw/ has takes and there is no transcript yet", f"ingest {slug}", auto=True))
        return items
    if newest_take > _mtime(words) + 1:
        add(Item(slug, "ingest", "code", P_CODE, "A take changed after the last ingest",
                 "a file in raw/ is newer than analysis/words.json (the cache skips unchanged takes)",
                 f"ingest {slug}", auto=True))
        return items

    plan_p = root / "edit_plan.json"
    if not plan_p.exists():
        add(Item(slug, "plan", "claude", P_JUDGE, "Measured, no plan yet: run reels-plan",
                 "words.json exists, edit_plan.json does not", paths=[str(a / "takes_packed.md")]))
        return items
    plan = _json(plan_p) or {}

    # --- understanding: the drafts Claude must judge before pictures are planned from them ---
    story, sem = a / "story.json", a / "semantics.json"
    st = _json(story) if story.exists() else None
    if isinstance(st, dict) and st.get("status") != "reviewed":
        add(Item(slug, "story-review", "claude", P_JUDGE, "Story Graph is a draft: review roles, claims and emphasis",
                 "analysis/story.json status is draft", f"story {slug} --check", paths=[str(a / "story.md")]))
    sm = _json(sem) if sem.exists() else None
    if isinstance(sm, dict) and sm.get("status") != "reviewed":
        add(Item(slug, "meaning-review", "claude", P_JUDGE, "Meaning layer is a draft: check UI labels, key items, stock queries",
                 "analysis/semantics.json status is draft", f"semantics {slug} --check", paths=[str(a / "semantics.md")]))

    # The approval covers this exact plan and everything the final reads: nothing below may change it unasked.
    approved_p = root / "approved.json"
    approved = _json(approved_p) if approved_p.exists() else None
    approved_ok, approval_why = approval_state(root, approved)
    final_done = (root / "renders" / "final" / f"{slug}.mp4").exists()

    # --- planning: rebuild when what the planners read changed after they last ran ---
    visuals = a / "visuals.json"
    reviewed = isinstance(st, dict) and st.get("status") == "reviewed"
    inputs = [p for p in plan_inputs(root, repo) if p.exists()]
    changed = [p.name for p in inputs if _mtime(p) > _mtime(visuals) + 1] if visuals.exists() else []
    # A stock key added after the last build: the open stock requests can now be fetched (`plan build` fetches them).
    vis_doc = _json(visuals) if visuals.exists() else None
    if visuals.exists() and _brief_allows_web(root) and _open_stock(vis_doc) and _stock_key() \
            and _mtime(repo / ".env") > _mtime(visuals) + 1:
        changed.append("a stock key in .env")
    if reviewed and (not visuals.exists() or changed):
        why = ("changed since the last build: " + ", ".join(changed)) if changed else "story reviewed, no visual plan yet"
        if approved_ok and final_done:                     # delivered: a later input change is not this reel's work
            pass
        elif isinstance(approved, dict):                   # re-planning an approved reel voids the approval: Claude decides
            add(Item(slug, "plan-build", "claude", P_JUDGE, "Inputs changed after approval: re-plan only if the reel needs it "
                     "(it needs approval again)", why, f"plan build {slug}"))
        else:
            add(Item(slug, "plan-build", "code", P_CODE,
                     "Plan the pictures, pacing and layouts" if not visuals.exists() else "Re-plan: its inputs changed",
                     why, f"plan build {slug}", auto=True))

    # --- creator blockers found in the plan's own reports ---
    vis = vis_doc
    if isinstance(vis, dict) and _brief_allows_web(root) and not approved_ok:
        stock = _open_stock(vis)
        if stock and not _stock_key():
            add(Item(slug, "stock-key", "creator", P_BLOCKER,
                     f"{len(stock)} stock shot(s) wanted, no stock key: add PEXELS_API_KEY or PIXABAY_API_KEY to .env",
                     "; ".join(repr((r.get("queries") or [""])[0]) for r in stock[:3]),
                     paths=[str(a / "visuals.md")]))

    # --- graphics and renders: listed for the creator's ask, never run unasked (core development rules 1-4) ---
    missing = [i.get("id") for i in plan.get("inserts") or []
               if i.get("file") and not (root / i["file"]).exists() and i.get("id")]
    if missing:
        add(Item(slug, "inserts", "creator", P_ASK, f"{len(missing)} graphic(s) not drawn yet (renders: ask first)",
                 ", ".join(missing[:6]) + (" ..." if len(missing) > 6 else ""), f"insert {slug} {missing[0]}"))
    draft = _latest(root / "renders" / "draft")
    final = root / "renders" / "final" / f"{slug}.mp4"
    if reviewed and not missing and not approved_ok:
        if draft is None:
            add(Item(slug, "first-draft", "creator", P_ASK, "Ready for a first draft (renders: ask first)",
                     "story reviewed, plan built, every graphic drawn", f"render {slug} --draft"))
        elif _mtime(plan_p) > _mtime(draft) + 1 and not final.exists():
            add(Item(slug, "redraft", "creator", P_ASK, "The plan changed after the last draft (renders: ask first)",
                     f"latest draft {draft.name}", f"render {slug} --draft"))

    # --- QA: check a render that has no report, surface what it says ---
    qa_p = root / "qa" / "qa_report.json"
    newest_render = max((p for p in (draft, final if final.exists() else None) if p), key=_mtime, default=None)
    if newest_render and _mtime(newest_render) > _mtime(qa_p) + 1:
        add(Item(slug, "qa", "code", P_CODE, f"{newest_render.name} has not been checked",
                 "the newest render is newer than qa/qa_report.json", f"qa {slug} --no-drift", auto=True))
    # The last draft's QA findings, as constraints the next build acts on (plan/qa_feedback.py).
    qc_p = a / "qa_constraints.json"
    qc = _json(qc_p) if qc_p.exists() else None
    rows = (qc or {}).get("constraints") or [] if isinstance(qc, dict) else []
    plannable = [r for r in rows if r.get("lever") in ("visuals", "pacing")]
    if plannable and reviewed and _mtime(qc_p) > _mtime(visuals) + 1 and not final_done \
            and not any(i.kind == "plan-build" for i in items):
        why = "; ".join(r.get("message", "")[:80] for r in plannable[:2])
        if isinstance(approved, dict):
            add(Item(slug, "qa-replan", "claude", P_JUDGE, f"QA found {len(plannable)} thing(s) the planners can fix; "
                     "re-planning needs approval again", why, f"plan build {slug}"))
        else:
            add(Item(slug, "qa-replan", "code", P_CODE, f"Re-plan from the last draft's QA ({len(plannable)} finding(s))",
                     why, f"plan build {slug}", auto=True))
    judged = [r for r in rows if r.get("lever") == "claude" and r.get("level") == "fail"]
    if judged and not final_done:
        add(Item(slug, "qa-story", "claude", P_JUDGE, f"QA story finding(s) need your judgment: "
                 + ", ".join(sorted({r['check'] for r in judged})), judged[0].get("message", "")[:160],
                 paths=[str(qc_p)]))
    report = _json(qa_p) if qa_p.exists() else None
    if isinstance(report, dict):
        rel = report.get("release") or {}
        if rel.get("status") == "blocked":
            add(Item(slug, "qa-blocked", "claude", P_JUDGE, "QA blocks release: fix the failing checks in the plan",
                     "; ".join(b.get("message", "")[:90] for b in (rel.get("blockers") or [])[:2]),
                     paths=[str(qa_p)]))
        for w in [] if approved_ok else rel.get("warnings") or []:   # approving accepted what QA left open
            if w.get("severity") == "blocker":
                add(Item(slug, f"qa-{w.get('item') or w.get('check')}", "creator", P_BLOCKER,
                         "Decide: " + (w.get("message") or "")[:160], f"QA item {w.get('item') or w.get('check')}",
                         paths=[str(qa_p)]))

    # --- approval and delivery ---
    if isinstance(approved, dict) and not approved_ok:
        add(Item(slug, "re-approve", "creator", P_BLOCKER,
                 "Something the final reads changed after you approved: watch a new draft, then run `uv run reels "
                 f"approve {slug}` in your own terminal", approval_why))
    if approved_ok and (not final.exists() or _mtime(approved_p) > _mtime(final) + 1):
        add(Item(slug, "final", "claude", P_JUDGE, "Approved: render the final", "approved.json matches the plan",
                 f"render {slug} --final"))

    # --- learning debt: a final that taught the pipeline nothing (CLAUDE.md core rule 5) ---
    if final.exists() and approved_ok:
        if not (repo / "learnings" / "corrections" / f"{slug}.json").exists():
            add(Item(slug, "learn", "claude", P_LEARN, "Final delivered, corrections not recorded: run reels learn, then /reels-learn",
                     "no learnings/corrections/" + slug + ".json", f"learn {slug}"))
        if not _rated(repo, slug):
            add(Item(slug, "rate", "creator", P_LEARN, "Rate what worked in this reel so technique ranking learns",
                     "no rating for this reel in learnings/ratings.jsonl",
                     f"techniques rate {slug} --good <ids> --bad <ids>"))
    return items


def plan_inputs(root: Path, repo: Path) -> list[Path]:
    """What the planners read besides the plan: when one is newer than the Visual Plan, the plan is out of date."""
    a = root / "analysis"
    return [a / "story.json", a / "semantics.json", a / "words.json", root / "brief.yaml",
            root / "visual_overrides.json", repo / "learnings" / "glossary.yaml"]


def _brief_allows_web(root: Path) -> bool:
    return bool(re.search(r"^\s*allow_web_media:\s*true\b", _read(root / "brief.yaml"), re.M))


def _open_stock(vis) -> list[dict]:
    """Open stock requests (the same rule as plan/fetch.pending: stock media with queries, not dropped)."""
    if not isinstance(vis, dict):
        return []
    return [r for r in vis.get("requests") or [] if (r.get("kind") == "stock_media" or r.get("tier") == 3)
            and r.get("queries") and not str(r.get("status", "")).startswith("dropped")]


def _stock_key() -> bool:
    """Whether a stock key is set, by name only (the CLI and the hook load .env first). Values are never read here."""
    return any(os.environ.get(k) for k in STOCK_KEYS)


def approval_state(root: Path, approved) -> tuple[bool, str]:
    """(ok, why) by the same gate `render --final` applies (plan/approval.check_project: plan, preset, transcript,
    brief, glossary, measurements, graphics, every file the plan names). Falls back to the plan hash alone only if
    the package cannot be imported (a bare Python running the hook)."""
    if not isinstance(approved, dict):
        return False, "not approved"
    def by_plan_hash() -> tuple[bool, str]:
        sha = hashlib.sha256((root / "edit_plan.json").read_bytes()).hexdigest()
        ok = approved.get("plan_sha256") == sha
        return ok, "" if ok else "approved.json no longer matches edit_plan.json"

    try:
        from reels.plan.approval import ApprovalError, check_project
        from reels.project import Project

        check_project(Project(root.name, root))
        return True, ""
    except ImportError:                            # a Python without the package's dependencies: the plan hash only
        return by_plan_hash()
    except ApprovalError as exc:
        return False, str(exc).split(". Watch")[0].split(". Review")[0][:200]
    except Exception:                              # the full check could not run here: never guess either way
        return by_plan_hash()


def _read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8")
    except OSError:
        return ""


def _rated(repo: Path, slug: str) -> bool:
    for line in _read(repo / "learnings" / "ratings.jsonl").splitlines():
        try:
            if json.loads(line).get("slug") == slug:
                return True
        except ValueError:
            continue
    return False


def projects(repo: Path) -> list[Path]:
    root = repo / "projects"
    return [p for p in sorted(root.glob("*")) if p.is_dir() and not p.name.startswith(("_", "."))] if root.is_dir() else []


def repo_items(repo: Path) -> list[Item]:
    """Whole-repo items: the machine check and what the insights across projects found."""
    items: list[Item] = []
    if not (repo / ".platform.json").exists():
        items.append(Item("", "doctor", "code", P_CODE, "This machine has not been checked", "no .platform.json",
                          "doctor", auto=True))
    try:
        from reels.insights import attention

        items += attention(repo)
    except Exception:
        pass
    return items


def collect(repo: Path, slug: str | None = None) -> list[Item]:
    """Every attention item, most urgent first. With `slug`, only that project (and no repo items)."""
    items: list[Item] = []
    for p in projects(repo):
        if slug is None or p.name == slug:
            try:
                items += project_items(p, repo)
            except Exception as exc:                       # one broken project never hides the others
                items.append(Item(p.name, "unreadable", "claude", P_JUDGE, f"Could not read this project: {exc}"[:160]))
    if slug is None:
        items += repo_items(repo)
    return sorted(items, key=lambda i: (i.priority, i.project, i.kind))


def stage(root: Path) -> str:
    """One phrase for where a project stands (kept for the session-start hook)."""
    if (root / "renders" / "final" / f"{root.name}.mp4").exists():
        return "final rendered"
    if (root / "approved.json").exists():
        return "approved"
    if _latest(root / "renders" / "draft"):
        return "drafted"
    if (root / "edit_plan.json").exists():
        return "planned"
    if (root / "analysis" / "words.json").exists():
        return "ingested"
    return "takes added" if _takes(root) else "empty"


OWNER_LABEL = {"creator": "you", "claude": "Claude", "code": "auto"}


def format_items(items: list[Item], limit: int | None = None) -> str:
    """Short lines, most urgent first: owner, project, what, and the command."""
    if not items:
        return "Nothing needs attention."
    shown = items[:limit] if limit else items
    lines = []
    for it in shown:
        where = it.project or "repo"
        cmd = f"  ->  reels {it.command}" if it.command else ""
        lines.append(f"[{OWNER_LABEL.get(it.owner, it.owner):>6}] {where}: {it.title}{cmd}")
    if limit and len(items) > limit:
        lines.append(f"... {len(items) - limit} more: `uv run reels status`")
    return "\n".join(lines)


def as_json(items: list[Item]) -> list[dict]:
    return [asdict(i) for i in items]
