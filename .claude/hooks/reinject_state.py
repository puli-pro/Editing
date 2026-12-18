"""SessionStart hook (startup, compaction, resume): print where each project stands.

Its first line is also the visible proof that this project's hooks loaded: a session started outside
the repo folder never prints it, and then the approval hook is not active either.

Skill text can be trimmed by compaction; state on disk cannot. This prints one line per
project so Claude resumes from facts, not memory. Standard library only.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


def stage(p: Path) -> str:
    plan, approved = p / "edit_plan.json", p / "approved.json"
    if (p / "renders" / "final" / f"{p.name}.mp4").exists():
        s = "final rendered"
    elif approved.exists() and plan.exists():
        ok = json.loads(approved.read_text(encoding="utf-8")).get("plan_sha256") == hashlib.sha256(plan.read_bytes()).hexdigest()
        s = "approved, ready for final" if ok else "plan changed after approval: needs re-approval"
    elif any((p / "renders" / "draft").glob("*.mp4")):
        s = "draft rendered, waiting for the user's review"
    elif plan.exists():
        s = "plan written, not validated or drafted"
    elif (p / "analysis" / "takes_packed.md").exists():
        s = "ingested, no plan"
    elif any((p / "raw").glob("*")):
        s = "takes added, not ingested"
    else:
        s = "empty"
    qa = p / "qa" / "qa_report.json"
    if qa.exists():
        s += f"; last QA {'PASS' if json.loads(qa.read_text(encoding='utf-8')).get('pass') else 'FAIL'}"
    return s


def main() -> None:
    root = Path.cwd()
    for folder in (root, *root.parents):
        if (folder / "projects").is_dir() and (folder / "pyproject.toml").is_file():
            root = folder
            break
    print("reels: project hooks loaded (approval guard active).")
    projects = [p for p in sorted((root / "projects").glob("*")) if p.is_dir() and not p.name.startswith("_")]
    if not projects:
        return
    print("reels projects (from disk):")
    for p in projects:
        print(f"  {p.name}: {stage(p)}")
    _attention(root)
    print("Rules: never run `reels approve` or touch approved.json; QA fixes go in qa_patch.json.")
    lessons = root / "learnings" / "LESSONS.md"
    if lessons.exists():
        n = sum(1 for line in lessons.read_text(encoding="utf-8").splitlines() if line.startswith("- 20"))
        if n:
            print(f"{n} lesson(s) in learnings/LESSONS.md: read them before planning.")


def _attention(root: Path) -> None:
    """What needs attention, who owns it, and the next command (`reels status`, docs/autonomy-architecture-2026-12-18.md).
    Read from disk like everything here; skipped quietly if the package cannot be imported by this Python."""
    import sys

    try:
        sys.path.insert(0, str(root / "src"))
        from reels.env import load_env          # key names only: whether a stock key exists, never its value
        from reels.status import collect, format_items

        load_env(root / ".env")
        items = collect(root)
    except Exception:
        return
    if items:
        print("Needs attention (auto = `reels watch` may run it; Claude = judgment; you = the creator):")
        for line in format_items(items, limit=8).splitlines():
            print("  " + line)


if __name__ == "__main__":
    main()
