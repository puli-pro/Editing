"""Approval gate. `reels approve` hashes edit_plan.json into approved.json; `render --final`
refuses unless the current plan has exactly that hash.

`reels approve` also refuses to run without an interactive terminal. Claude Code's shell has
none, so Claude cannot approve its own plan; you run it yourself in PowerShell. Two more layers
back this up: the PreToolUse hook (.claude/hooks/require_approval.py) and the permissions.deny
rule on approved.json in .claude/settings.json.
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path


class ApprovalError(RuntimeError):
    pass


def plan_hash(plan_path: Path) -> str:
    return hashlib.sha256(plan_path.read_bytes()).hexdigest()


def file_hash(path: Path | None) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path and path.exists() else None


def check_approved(plan_path: Path, approved_path: Path, preset_path: Path | None = None,
                   inputs: dict | None = None) -> dict:
    if not approved_path.exists():
        raise ApprovalError("No approved.json. Review plan.md and the draft, then run "
                            "`uv run reels approve <slug>` yourself in a terminal.")
    approved = json.loads(approved_path.read_text(encoding="utf-8"))
    current = plan_hash(plan_path)
    if approved.get("plan_sha256") != current:
        raise ApprovalError("edit_plan.json changed after it was approved. Review the change and run "
                            "`uv run reels approve <slug>` again.")
    # The look lives in presets/<name>.yaml, outside the plan, so a preset edit after approval would
    # change the final without changing the plan hash. Approvals made before this check have no
    # preset_sha256 and are not blocked.
    if approved.get("preset_sha256") and approved["preset_sha256"] != file_hash(preset_path):
        raise ApprovalError("The preset (the reel's look) changed after it was approved. Watch a new draft "
                            "and run `uv run reels approve <slug>` again.")
    # Transcript, brief, glossary and graphic files: everything else the render reads (plan/fingerprints.py).
    if inputs is not None and approved.get("inputs") is not None:
        from reels.plan.fingerprints import compare_inputs

        changed, uncovered = compare_inputs(approved["inputs"], inputs, approved.get("inputs_version"))
        approved["uncovered"] = uncovered                      # read by the final render, never stored
        if changed:
            raise ApprovalError(f"Changed after you approved: {', '.join(changed)}. Watch a new draft and run "
                                "`uv run reels approve <slug>` again.")
    return approved


def check_project(project) -> dict:
    """The final render's gate for one project, exactly as `render --final` applies it: plan, preset and every input
    (plan/fingerprints.render_inputs). Raises ApprovalError. `reels status` calls this, so it never says "render the
    final" when the render would refuse."""
    from reels.paths import find_repo_root
    from reels.plan.fingerprints import render_inputs

    plan = json.loads(project.plan_path.read_text(encoding="utf-8"))
    preset = find_repo_root() / "presets" / f"{plan.get('preset')}.yaml"
    return check_approved(project.plan_path, project.approved_path, preset, inputs=render_inputs(project, plan))


def is_interactive_console() -> bool:
    """True only when a person can type into this process.

    On Windows, isatty() is also True for the NUL device (what agent shells use for stdin), so
    we additionally require GetConsoleMode to succeed on the stdin handle, which NUL fails.
    """
    if not sys.stdin or not sys.stdin.isatty():
        return False
    if sys.platform != "win32":
        return True
    import ctypes
    import msvcrt

    mode = ctypes.c_uint32()
    handle = msvcrt.get_osfhandle(sys.stdin.fileno())
    return bool(ctypes.windll.kernel32.GetConsoleMode(handle, ctypes.byref(mode)))


def approve(plan_path: Path, approved_path: Path, summary: dict, interactive: bool | None = None,
            ask=input, preset_path: Path | None = None, inputs: dict | None = None) -> dict:
    interactive = is_interactive_console() if interactive is None else interactive
    if not interactive:
        raise ApprovalError("`reels approve` must be run by you in an interactive terminal. "
                            "It cannot be run by Claude or a script.")
    print(f"Plan: {summary['segments']} segments, {summary['duration']:.1f} s, platform {summary['platform']}")
    for line in summary["lines"]:
        print(f"  {line}")
    try:
        answer = ask("Approve this plan for the final render? Type yes: ").strip().lower()
    except EOFError:
        raise ApprovalError("No answer received; not approved.") from None
    if answer != "yes":
        raise ApprovalError("Not approved.")
    patch = plan_path.with_name("qa_patch.json")
    record = {
        "plan_sha256": plan_hash(plan_path),
        # The QA patch in effect when you approved (None if none). A later change is allowed (it is
        # whitelisted and mechanical) but the final render says so.
        "qa_patch_sha256": hashlib.sha256(patch.read_bytes()).hexdigest() if patch.exists() else None,
        "preset_sha256": file_hash(preset_path),
        "inputs": inputs,
        "inputs_version": 2,                                   # plan/fingerprints.INPUTS_VERSION
        "approved_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "summary": summary,
    }
    approved_path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return record
