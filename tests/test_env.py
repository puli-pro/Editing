from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from reels.env import load_env, parse_env


class EnvTests(unittest.TestCase):
    def test_parse_handles_comments_quotes_and_empty_values(self):
        text = '# c\nHF_TOKEN="hf_abc"\nEMPTY=\nexport A=1\nB=two # note\nC=\'x y\'\nnot a line\n'
        self.assertEqual(parse_env(text), {"HF_TOKEN": "hf_abc", "A": "1", "B": "two", "C": "x y"})

    def test_shell_value_wins_and_names_only_are_returned(self):
        path = Path(tempfile.mkdtemp()) / ".env"
        path.write_text("REELS_T1=from_file\nREELS_T2=from_file\n", encoding="utf-8")
        with mock.patch.dict(os.environ, {"REELS_T1": "from_shell"}, clear=False):
            applied = load_env(path)
            self.assertEqual(os.environ["REELS_T1"], "from_shell")
            self.assertEqual(os.environ["REELS_T2"], "from_file")
            self.assertEqual(applied, ["REELS_T2"])

    def test_missing_file_is_fine(self):
        self.assertEqual(load_env(Path(tempfile.mkdtemp()) / ".env"), [])


if __name__ == "__main__":
    unittest.main()
