"""`reels plan build <slug>`: the planners in one fixed order, repeated until the plan stops changing.

Audit 2026-12-13: `visuals`, `pacing` and `layouts` read what the others wrote, so running them once by hand gave a
different plan from running them twice. Here they run until a round changes nothing, so a second build is identical.
Nothing is rendered and nothing is approved.
"""
from __future__ import annotations

from typing import Callable

from reels.project import Project

ONCE = (("asr-fix", "--apply"),)                                        # caption spelling first: graphics are built on it
# style before the pictures: words per card, caption motion and the punch strength are read by visuals and pacing.
ROUND = (("profile",), ("style", "--apply"), ("visuals", "--apply"), ("pacing", "--apply"), ("layouts", "--apply"))
MAX_ROUNDS = 6


def build(project: Project, run: Callable[[list[str]], int], log=print) -> dict:
    """`run` executes one `reels` command line. {"rounds": n, "converged": bool}; raises RuntimeError on a failed step."""
    def step(cmd: tuple) -> None:
        argv = [cmd[0], project.slug, *cmd[1:]]
        log(f"build: reels {' '.join(argv)}")
        if run(argv) != 0:
            raise RuntimeError(f"`reels {' '.join(argv)}` failed; fix it and build again")

    # The plan records the transcript its word IDs were written against; a later re-transcription is then refused
    # (plan validate) instead of silently moving the cuts. Only a plan that records none is stamped here.
    import json

    from reels.plan.fingerprints import transcript_hash

    plan = json.loads(project.plan_path.read_text(encoding="utf-8"))
    if not plan.get("transcript") and transcript_hash(project):
        plan["transcript"] = transcript_hash(project)
        project.plan_path.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        log("build: the plan now records which transcript its word IDs refer to")
    # Caption spelling first: the story draft and every graphic are built on these words.
    for cmd in ONCE:
        step(cmd)
    # Measurements and the story draft are made only when missing: a reviewed story is never overwritten.
    if not (project.analysis / "prosody.json").exists():
        step(("prosody",))
    if not (project.analysis / "story.json").exists():
        step(("story",))
    seen = [project.plan_path.read_bytes()]
    for n in range(1, MAX_ROUNDS + 1):
        for cmd in ROUND:
            step(cmd)
        now = project.plan_path.read_bytes()
        if now == seen[-1]:
            return {"rounds": n, "converged": True}
        if now in seen:                                                  # it swings between plans: more rounds will not help
            return {"rounds": n, "converged": False}
        seen.append(now)
    return {"rounds": MAX_ROUNDS, "converged": False}
