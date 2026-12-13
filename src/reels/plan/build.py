"""`reels plan build <slug>`: the planners in one fixed order, repeated until the plan stops changing.

Audit 2026-12-13: `visuals`, `pacing` and `layouts` read what the others wrote, so running them once by hand gave a
different plan from running them twice. Here they run until a round changes nothing, so a second build is identical.
Nothing is rendered and nothing is approved.
"""
from __future__ import annotations

from typing import Callable

from reels.project import Project

ONCE = (("asr-fix", "--apply"),)                                        # caption spelling first: graphics are built on it
ROUND = (("profile",), ("visuals", "--apply"), ("pacing", "--apply"), ("layouts", "--apply"))
MAX_ROUNDS = 6


def build(project: Project, run: Callable[[list[str]], int], log=print) -> dict:
    """`run` executes one `reels` command line. {"rounds": n, "converged": bool}; raises RuntimeError on a failed step."""
    def step(cmd: tuple) -> None:
        argv = [cmd[0], project.slug, *cmd[1:]]
        log(f"build: reels {' '.join(argv)}")
        if run(argv) != 0:
            raise RuntimeError(f"`reels {' '.join(argv)}` failed; fix it and build again")

    # Measurements and the story draft are made only when missing: a reviewed story is never overwritten.
    if not (project.analysis / "prosody.json").exists():
        step(("prosody",))
    if not (project.analysis / "story.json").exists():
        step(("story",))
    for cmd in ONCE:
        step(cmd)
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
