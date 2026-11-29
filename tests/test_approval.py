"""The approval gate: only a person at a console can approve, and only that exact plan renders."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from reels.plan.approval import ApprovalError, approve, check_approved, plan_hash

SUMMARY = {"segments": 1, "duration": 3.0, "platform": "reels", "lines": ["hook ..."]}


class ApprovalTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.plan = self.dir / "edit_plan.json"
        self.plan.write_text('{"schema_version": 1}\n', encoding="utf-8")
        self.approved = self.dir / "approved.json"

    def test_non_interactive_is_refused_and_writes_nothing(self):
        with self.assertRaises(ApprovalError):
            approve(self.plan, self.approved, SUMMARY, interactive=False)
        self.assertFalse(self.approved.exists())

    def test_stdin_from_nul_is_not_a_console(self):
        # Agent shells give programs a NUL stdin; on Windows isatty() is True for NUL.
        code = "from reels.plan.approval import is_interactive_console as f; print(f())"
        out = subprocess.run([sys.executable, "-c", code], stdin=subprocess.DEVNULL,
                             capture_output=True, text=True, check=True).stdout.strip()
        self.assertEqual(out, "False")

    def test_anything_but_yes_is_refused(self):
        with self.assertRaises(ApprovalError):
            approve(self.plan, self.approved, SUMMARY, interactive=True, ask=lambda _: "y")
        self.assertFalse(self.approved.exists())

    def test_final_render_needs_matching_hash(self):
        with self.assertRaises(ApprovalError):
            check_approved(self.plan, self.approved)          # nothing approved yet
        self.approved.write_text(json.dumps({"plan_sha256": plan_hash(self.plan)}), encoding="utf-8")
        check_approved(self.plan, self.approved)              # exact plan: allowed
        self.plan.write_text('{"schema_version": 1, "changed": true}\n', encoding="utf-8")
        with self.assertRaises(ApprovalError):
            check_approved(self.plan, self.approved)          # edited after approval: refused


if __name__ == "__main__":
    unittest.main()
