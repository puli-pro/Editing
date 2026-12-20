"""`hold`: a segment keeps the scene before its first word or after its last (movie clips, music buttons)."""

from __future__ import annotations

import unittest

from reels.plan.schema import HOLD_GAP_S, overrides_map, validate
from tests.test_plan_and_captions import DUR, PLATFORM, WORDS, plan, seg


class HoldTests(unittest.TestCase):
    def check(self, p):
        return validate(p, WORDS, DUR, PLATFORM, 2.0, {"clean-punch"})

    def test_hold_after_runs_to_the_take_end(self):
        v = self.check(plan(seg("end", "w_0005", "w_0006", hold=["after"])))
        self.assertTrue(v.ok, v.errors)
        self.assertAlmostEqual(v.segments[0].end, DUR["b.mp4"], delta=1 / 30)

    def test_hold_before_runs_from_the_take_start(self):
        v = self.check(plan(seg("open", "w_0005", "w_0006", hold=["before"])))
        self.assertEqual(v.segments[0].start, 0.0)

    def test_hold_stops_short_of_the_next_word(self):
        v = self.check(plan(seg("one", "w_0001", "w_0003", hold=["after"])))
        self.assertTrue(v.ok, v.errors)
        self.assertLessEqual(v.segments[0].end, WORDS[3].start - HOLD_GAP_S + 1 / 30)
        self.assertGreater(v.segments[0].end, WORDS[2].end + 0.3)   # longer than the 120 ms pad

    def test_uncaptioned_segment_hides_its_words_only(self):
        p = plan(seg("talk", "w_0001", "w_0002"), seg("chant", "w_0003", "w_0004", captions=False),
                 word_overrides={"w_0004": {"text": "Sorry!", "was": "Sorry"}})
        self.assertTrue(self.check(p).ok)
        ov = overrides_map(p)
        self.assertEqual(ov["w_0003"], "")
        self.assertEqual(ov["w_0004"], "Sorry!")          # an explicit override wins
        self.assertNotIn("w_0001", ov)

    def test_bad_hold_is_an_error(self):
        v = self.check(plan(seg("one", "w_0001", "w_0003", hold=["forever"])))
        self.assertFalse(v.ok)


if __name__ == "__main__":
    unittest.main()