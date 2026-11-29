"""PreToolUse hook for Bash/PowerShell: keep the approval gate in the user's hands.

Denies, with a reason Claude can read and act on:
  1. `reels approve ...`                 only the user approves, in their own terminal
  2. any command that writes, moves or deletes approved.json
  3. `reels render <slug> --final`        unless approved.json matches the current edit_plan.json

The CLI enforces 3 by itself and refuses 1 without a real console; this hook stops the attempt
before it runs and also covers raw ffmpeg/shell tricks. Standard library only.
Input: the hook JSON on stdin. Output: a PreToolUse deny decision on stdout, or nothing (allow).
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

APPROVE = re.compile(r"\breels(\.exe)?\b[^\n;&|]*\bapprove\b")
FINAL_RENDER = re.compile(r"\breels(\.exe)?\b[^\n;&|]*\brender\s+(?P<slug>[a-z0-9][a-z0-9-]*)\b[^\n;&|]*--final\b")
WRITES_APPROVED = re.compile(
    r"approved\.json.*(>|\b(Set-Content|Add-Content|Out-File|New-Item|Copy-Item|Move-Item|Remove-Item|rm|mv|cp|del|tee|touch)\b)"
    r"|(>|\b(Set-Content|Add-Content|Out-File|New-Item|Copy-Item|Move-Item|Remove-Item|rm|mv|cp|del|tee|touch)\b).*approved\.json"
    r"|approved\.json.*\.(write_text|write_bytes|open\()|open\([^)]*approved\.json[^)]*['\"][wa]",
    re.IGNORECASE)


def deny(reason: str) -> None:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))
    sys.exit(0)


def project_root(cwd: Path) -> Path:
    for folder in (cwd, *cwd.parents):
        if (folder / "pyproject.toml").is_file() and (folder / "projects").is_dir():
            return folder
    return cwd


def check(command: str, cwd: Path) -> str | None:
    if APPROVE.search(command):
        return ("Only the user approves a plan. Ask them to review the draft and run "
                "`uv run reels approve <slug>` in their own terminal.")
    if WRITES_APPROVED.search(command):
        return "approved.json is written only by `reels approve`, which the user runs. Do not create, edit or delete it."
    m = FINAL_RENDER.search(command)
    if m:
        project = project_root(cwd) / "projects" / m.group("slug")
        plan, approved = project / "edit_plan.json", project / "approved.json"
        if not approved.exists():
            return (f"No approval for {m.group('slug')}. Render a draft, ask the user to watch it and run "
                    f"`uv run reels approve {m.group('slug')}` themselves.")
        try:
            want = json.loads(approved.read_text(encoding="utf-8")).get("plan_sha256")
        except (OSError, json.JSONDecodeError):
            return "approved.json is unreadable; ask the user to approve again."
        if not plan.exists() or hashlib.sha256(plan.read_bytes()).hexdigest() != want:
            return ("edit_plan.json changed after the user approved it. Show them the change and ask them to "
                    f"run `uv run reels approve {m.group('slug')}` again. QA fixes belong in qa_patch.json.")
    return None


def main() -> None:
    raw = sys.stdin.buffer.read()
    try:
        # utf-8-sig: PowerShell pipes a byte-order mark first; plain json.load failed on it and
        # the hook silently allowed everything (found by an end-to-end test).
        event = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"require_approval hook: could not read the event ({exc}); command not checked", file=sys.stderr)
        return
    command = (event.get("tool_input") or {}).get("command") or ""
    reason = check(command, Path(event.get("cwd") or Path.cwd()))
    if reason:
        deny(reason)


if __name__ == "__main__":
    main()
