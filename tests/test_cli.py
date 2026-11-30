"""The CLI exposes the whole workflow and is honest about unbuilt steps."""

from __future__ import annotations

import contextlib
import io
import unittest

from reels import cli


def run_cli(*argv):
    err = io.StringIO()
    with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
        code = cli.main(list(argv))
    return code, err.getvalue()


class CliTests(unittest.TestCase):
    def test_unbuilt_commands_name_their_phase_and_exit_2(self):
        cases = {
            ("insert", "demo"): "Phase 5",
            ("refs", "analyze", "ref1"): "Phase 5",
            ("cutout", "demo"): "Phase 7",
        }
        for argv, phase in cases.items():
            with self.subTest(argv=argv):
                code, err = run_cli(*argv)
                self.assertEqual(code, cli.EXIT_NOT_BUILT)
                self.assertIn(phase, err)

    def test_phase1_commands_explain_a_missing_project(self):
        for argv in (("ingest", "no-such-project"), ("plan", "validate", "no-such-project"),
                     ("render", "no-such-project", "--final"), ("sheet", "no-such-project")):
            with self.subTest(argv=argv):
                code, err = run_cli(*argv)
                self.assertEqual(code, 1)
                self.assertIn("No project", err)

    def test_new_rejects_bad_slugs(self):
        code, err = run_cli("new", "Bad Slug!")
        self.assertEqual(code, 1)
        self.assertIn("lowercase slug", err)

    def test_render_requires_draft_or_final(self):
        with self.assertRaises(SystemExit):
            run_cli("render", "demo")

    def test_no_command_prints_help(self):
        self.assertEqual(run_cli()[0], 0)


if __name__ == "__main__":
    unittest.main()
