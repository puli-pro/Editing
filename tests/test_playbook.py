"""Playbook (library/playbook): schema, format and spine suggestions; the flash-safety and opening-line checks."""

import unittest
from pathlib import Path

import numpy as np

from reels.qa import framecheck as fc
from reels.qa import story as S
from reels.refs import playbook as pb
from reels.refs import resources as rs
from reels.refs import techniques as tq

REPO = Path(__file__).resolve().parents[1]


def suggest(*signals):
    return pb.suggest(pb.load(REPO), {"slug": "t", "signals": {s: 1 for s in signals}})


class PlaybookTests(unittest.TestCase):
    def test_the_playbook_is_valid(self):
        book = pb.load(REPO)
        self.assertEqual(pb.validate(book, tq.load(REPO), REPO), [])
        self.assertGreaterEqual(len(book["formats"]), 10)
        self.assertGreaterEqual(len(book["structures"]), 9)
        self.assertGreaterEqual(len(book["hooks"]), 10)
        self.assertTrue((REPO / "library" / "playbook" / "decision_policy.md").exists())

    def test_validate_catches_bad_entries(self):
        book = pb.load(REPO)
        book["formats"] = [dict(book["formats"][0], preset="no-such-preset",
                                detect={"any": ["not_a_signal"]}, prefer=["no-such-technique"])]
        book["structures"] = [dict(book["structures"][0], beats=[{"role": "intro", "purpose": "x"}])]
        errors = "\n".join(pb.validate(book, tq.load(REPO), REPO))
        for bit in ("no-such-preset", "not_a_signal", "no-such-technique", "intro"):
            self.assertIn(bit, errors)

    def test_formats_follow_the_footage(self):
        self.assertEqual(suggest("tutorial_steps")["format"]["id"], "screen-tutorial")
        self.assertEqual(suggest("story", "story_payoff")["format"]["id"], "personal-story")
        self.assertEqual(suggest("list_content", "fast_speech")["format"]["id"], "high-energy-list")
        self.assertEqual(suggest()["format"]["id"], "clean-talking-head")

    def test_a_format_can_bring_a_different_preset(self):
        # Not one house style: an energetic list reaches for the caps preset, a story for the calm one.
        self.assertEqual(suggest("list_content", "fast_speech")["format"]["preset"], "high-energy")
        self.assertEqual(suggest("story", "story_payoff")["format"]["preset"], "calm-story")

    def test_three_distinct_spines_and_a_pacing_mode(self):
        for signals in [(), ("tutorial_steps",), ("story",), ("list_content", "fast_speech")]:
            s = suggest(*signals)
            ids = [x["id"] for x in s["spines"]]
            self.assertEqual(len(ids), 3, signals)
            self.assertEqual(len(set(ids)), 3, signals)
            self.assertTrue(s["pacing"], signals)
        self.assertIn("hook-proof-steps-payoff", [x["id"] for x in suggest("tutorial_steps")["spines"]])

    def test_markdown_names_the_choice_to_make(self):
        md = pb.markdown(suggest("story"))
        self.assertIn("Three story spines", md)
        self.assertIn("decision_policy.md", md)

    def test_spine_technique_is_built(self):
        t = next(t for t in tq.load(REPO) if t["id"] == "structure-three-spine-choice")
        self.assertEqual(t["status"], "built")

    def test_new_rules_cite_known_resources(self):
        rules = {r["id"] for r in rs.load_rules(REPO)}
        for rid in ("flash-safety", "one-emphasis-system-per-phrase", "one-primary-motion-per-beat",
                    "font-glyph-coverage", "render-manifest"):
            self.assertIn(rid, rules)
        self.assertEqual(rs.validate(rs.load(REPO), rs.load_rules(REPO), tq.load(REPO)), [])


def frames(values, size=32):
    """Grey frames (n, h, w) uint8 from a per-frame brightness list."""
    return np.stack([np.full((size, size), v, dtype=np.uint8) for v in values])


class FlashSafetyTests(unittest.TestCase):
    def test_full_frame_strobe_fails(self):
        f = fc.check_flash_safety(frames([0, 255] * 30), fps=30)
        self.assertEqual(f.level, "fail")

    def test_one_flash_passes(self):
        f = fc.check_flash_safety(frames([20] * 10 + [255] * 2 + [20] * 18), fps=30)
        self.assertEqual(f.level, "pass")

    def test_slow_fade_is_not_a_flash(self):
        f = fc.check_flash_safety(frames(np.linspace(0, 255, 60).astype(np.uint8)), fps=30)
        self.assertEqual(fc.flash_rate(frames(np.linspace(0, 255, 60).astype(np.uint8)), 30)[0], 0)
        self.assertEqual(f.level, "pass")

    def test_small_corner_flash_passes(self):
        g = frames([20] * 60)
        g[1::2, :6, :6] = 255                      # a small graphic blinking in one corner
        self.assertEqual(fc.check_flash_safety(g, fps=30).level, "pass")

    def test_half_frame_strobe_fails(self):
        g = frames([20] * 60)
        g[1::2, :, :16] = 255
        self.assertEqual(fc.check_flash_safety(g, fps=30).level, "fail")

    def test_bright_to_bright_is_not_a_flash(self):
        # Both states above the dark limit: a change in white, not a general flash.
        self.assertEqual(fc.check_flash_safety(frames([235, 255] * 30), fps=30).level, "pass")


def hook(claim, **kw):
    return {"nodes": [dict({"id": "n01", "role": "hook", "claim": claim}, **kw)]}


class OpeningLineTests(unittest.TestCase):
    def test_weak_openers_warn(self):
        for claim in ("In this video I will show you three tricks", "Ee video lo meeku cheptanu", "12/05", "500"):
            self.assertEqual(S.check_opening_line(hook(claim))[0].level, "warn", claim)

    def test_a_specific_line_passes(self):
        f = S.check_opening_line(hook("I cut my grocery bill in half with one change to how I shop"))[0]
        self.assertEqual(f.level, "pass")

    def test_a_long_hook_warns_by_word_ids(self):
        f = S.check_opening_line(hook("long", from_word="w_0001", to_word="w_0030"))[0]
        self.assertEqual(f.level, "warn")
        self.assertEqual(f.data["words"], 30)

    def test_no_hook_no_finding(self):
        self.assertEqual(S.check_opening_line({"nodes": [{"id": "n01", "role": "claim", "claim": "x"}]}), [])


if __name__ == "__main__":
    unittest.main()
