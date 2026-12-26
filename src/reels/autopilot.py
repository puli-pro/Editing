"""`reels next <slug>` and `reels watch`: the autopilot. Runs the safe steps the observer found, then stops at a gate.

Why (docs/autonomy-architecture-2026-12-18.md): the same sequence was typed again every round (`draft.ps1` ...
`draft6.ps1`), and new footage waited until someone asked. The autopilot is the "act" step of observe, act, verify,
remember: it asks `reels status` what is next, runs it if it is on the safe list, looks again, and repeats.

Limits (Building effective agents: ground truth every step, stopping conditions; core development rules 1-4):
- Only items the observer marks `auto` run, and only commands on SAFE: they measure or plan and render nothing.
  Graphics, drafts, finals and approval are never run here; they are reported for Claude or the creator.
- At most `max_steps` steps; a step that fails stops the run; the same step twice in a row with nothing changed
  stops the run (no loops).
- One autopilot at a time (`logs/autopilot.lock`), so GPU steps (ingest) never overlap.
- Every step is a journaled child run of this one.
"""

from __future__ import annotations

import os
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Callable

from reels import status as st

# The commands the autopilot may run unasked: none of them renders video or touches approval.
SAFE = {"ingest", "plan build", "qa", "doctor"}
LOCK_STALE_S = 6 * 3600


class Busy(RuntimeError):
    pass


def _cmd_name(command: str) -> str:
    words = command.split()
    return " ".join(words[:2]) if words[:1] == ["plan"] else (words[0] if words else "")


def runnable(item: st.Item) -> bool:
    return item.auto and item.owner == "code" and _cmd_name(item.command) in SAFE and "--fix" not in item.command \
        and "--final" not in item.command and "--draft" not in item.command


@contextmanager
def lock(repo: Path):
    p = repo / "logs" / "autopilot.lock"
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists() and time.time() - p.stat().st_mtime > LOCK_STALE_S:
        p.unlink(missing_ok=True)                                  # a crashed run left it behind
    try:
        fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise Busy(f"another autopilot is running (remove {p} if it is not)") from None
    try:
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        yield
    finally:
        p.unlink(missing_ok=True)


def step_once(repo: Path, slug: str | None, run: Callable[[list[str]], int], dry_run: bool = False,
              log=print) -> tuple[st.Item | None, int | None]:
    """Run the most urgent safe item (of one project, or of all). (item, exit code) or (None, None) when none."""
    items = st.collect(repo, slug)
    todo = [i for i in items if runnable(i)]
    if not todo:
        return None, None
    item = todo[0]
    argv = item.command.split()
    log(f"next: {item.project or 'repo'}: {item.title}  ->  reels {item.command}")
    if dry_run:
        return item, 0
    if argv[:1] == ["ingest"]:
        argv.append("--no-prompt")                                 # an unattended run never waits for an answer
    return item, run(argv)


def run_until_gate(repo: Path, slug: str | None, run: Callable[[list[str]], int], max_steps: int = 5,
                   dry_run: bool = False, log=print) -> dict:
    """Run safe steps until none is left, one fails, one repeats, or `max_steps`. Returns what ran and what waits."""
    done: list[dict] = []
    stop = "nothing safe left to run"
    last = None
    with lock(repo):
        for _ in range(max_steps):
            item, code = step_once(repo, slug, run, dry_run, log)
            if item is None:
                break
            key = (item.project, item.command)
            done.append({"project": item.project, "command": item.command, "exit": code})
            if dry_run:
                stop = "dry run: shows the first step only"
                break
            if code != 0:
                stop = f"`reels {item.command}` failed (exit {code}); see `reels journal --failed`"
                break
            if key == last:
                stop = f"`reels {item.command}` ran twice and the observer still asks for it; stopped to avoid a loop"
                break
            last = key
        else:
            stop = f"step limit ({max_steps}) reached"
    waiting = [i for i in st.collect(repo, slug) if not runnable(i)]
    return {"ran": done, "stopped": stop, "waiting": waiting}


def watch(repo: Path, run: Callable[[list[str]], int], every_s: int | None = None, max_steps: int = 10,
          log=print, sleep=time.sleep, rounds: int | None = None) -> int:
    """All projects: run the safe steps, report what waits. Once, or every `every_s` seconds (a long-running watcher)."""
    n = 0
    while True:
        n += 1
        try:
            res = run_until_gate(repo, None, run, max_steps=max_steps, log=log)
        except Busy as exc:
            log(f"watch: {exc}")
            res = None
        if res is not None:
            log(f"watch: ran {len(res['ran'])} step(s); {res['stopped']}")
            if res["waiting"]:
                log(st.format_items(res["waiting"], limit=8))
        if not every_s or (rounds is not None and n >= rounds):
            return 0 if res is not None and all((d.get("exit") or 0) == 0 for d in res["ran"]) else 1
        sleep(every_s)
