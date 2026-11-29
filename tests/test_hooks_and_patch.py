"""The approval hook and the qa_patch whitelist. Commands are only parsed, never executed."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from reels.plan.qa_patch import apply_to_plan, validate_patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("require_approval", ROOT / ".claude" / "hooks" / "require_approval.py")
hook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hook)


class HookTests(unittest.TestCase):
    def setUp(self):
        self.repo = Path(tempfile.mkdtemp())
        (self.repo / "pyproject.toml").write_text("[project]\n", encoding="utf-8")
        self.proj = self.repo / "projects" / "demo"
        self.proj.mkdir(parents=True)
        (self.proj / "edit_plan.json").write_text('{"schema_version": 1}\n', encoding="utf-8")

    def approve_current_plan(self):
        h = hashlib.sha256((self.proj / "edit_plan.json").read_bytes()).hexdigest()
        (self.proj / "approved.json").write_text(json.dumps({"plan_sha256": h}), encoding="utf-8")

    def test_approve_is_always_refused(self):
        for cmd in ("uv run reels approve demo", "reels.exe approve demo", "echo yes | uv run reels approve demo"):
            with self.subTest(cmd=cmd):
                self.assertIn("Only the user approves", hook.check(cmd, self.repo))

    def test_touching_approved_json_is_refused(self):
        for cmd in ("echo {} > projects/demo/approved.json", "Set-Content projects\\demo\\approved.json x",
                    "rm projects/demo/approved.json", "Copy-Item a.json projects/demo/approved.json",
                    "python -c \"open('projects/demo/approved.json','w')\""):
            with self.subTest(cmd=cmd):
                self.assertIsNotNone(hook.check(cmd, self.repo))

    def test_reading_approved_json_is_fine(self):
        self.assertIsNone(hook.check("cat projects/demo/approved.json", self.repo))

    def test_final_render_needs_matching_approval(self):
        cmd = "uv run reels render demo --final"
        self.assertIn("No approval", hook.check(cmd, self.repo))
        self.approve_current_plan()
        self.assertIsNone(hook.check(cmd, self.repo))
        (self.proj / "edit_plan.json").write_text('{"schema_version": 1, "x": 2}\n', encoding="utf-8")
        self.assertIn("changed after the user approved", hook.check(cmd, self.repo))

    def test_end_to_end_with_a_byte_order_mark(self):
        import subprocess
        import sys

        event = {"tool_name": "Bash", "cwd": str(self.repo), "tool_input": {"command": "uv run reels render demo --final"}}
        raw = b"\xef\xbb\xbf" + json.dumps(event).encode("utf-8")       # what PowerShell pipes
        out = subprocess.run([sys.executable, str(ROOT / ".claude" / "hooks" / "require_approval.py")],
                             input=raw, capture_output=True, check=True).stdout.decode("utf-8")
        decision = json.loads(out)["hookSpecificOutput"]
        self.assertEqual(decision["permissionDecision"], "deny")

    def test_drafts_and_other_commands_pass(self):
        for cmd in ("uv run reels render demo --draft", "uv run reels qa demo --fix", "git status"):
            with self.subTest(cmd=cmd):
                self.assertIsNone(hook.check(cmd, self.repo))


class FaceCoverTests(unittest.TestCase):
    def test_caption_across_the_eyes_of_a_big_face_is_caught(self):
        from reels.qa.checks import _overlap_share, covers_face

        face = (300, 800, 780, 1400)          # 480x600 face
        cap = (250, 980, 830, 1032)           # 52 px band at eye level
        self.assertLess(_overlap_share(face, cap), 0.12)      # an area rule would miss it
        self.assertTrue(covers_face(face, cap))

    def test_caption_on_the_hair_or_beside_the_face_is_fine(self):
        from reels.qa.checks import covers_face

        face = (300, 800, 780, 1400)
        self.assertFalse(covers_face(face, (250, 790, 830, 842)))     # top of the head only
        self.assertFalse(covers_face(face, (800, 1000, 1000, 1052)))  # beside the face


class PatchTests(unittest.TestCase):
    PLAN = {"segments": [{"id": "hook", "pad_ms": [60, 120]}], "captions": {"words_per_card": 3}}

    def test_within_limits_is_valid_and_applies(self):
        patch = {"caption_y_px": -24, "gain_db": 1.5, "words_per_card": 2,
                 "segment_pad_ms": {"hook": [40, 200]}, "reasons": ["x"]}
        self.assertEqual(validate_patch(patch, self.PLAN), [])
        rendered = apply_to_plan(self.PLAN, patch)
        self.assertEqual(rendered["segments"][0]["pad_ms"], [40, 200])
        self.assertEqual(rendered["captions"]["words_per_card"], 2)
        self.assertEqual(self.PLAN["segments"][0]["pad_ms"], [60, 120])      # original untouched

    def test_out_of_limits_and_unknown_fields_are_refused(self):
        bad = [{"caption_y_px": 200}, {"gain_db": 6}, {"words_per_card": 9},
               {"segment_pad_ms": {"hook": [60, 290]}},        # moves the cut 170 ms
               {"segment_pad_ms": {"nope": [60, 120]}}, {"zoom": 1.5}]
        for patch in bad:
            with self.subTest(patch=patch):
                self.assertTrue(validate_patch(patch, self.PLAN))


if __name__ == "__main__":
    unittest.main()
