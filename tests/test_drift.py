"""The drift score fails a steady offset and tolerates scatter around zero."""

from __future__ import annotations

import random
import unittest
from types import SimpleNamespace as W

from reels.qa.drift import score


def words(offset_ms=0.0, jitter_ms=0.0, n=80, seed=1, outliers=0.0, outlier_ms=0.0):
    rng = random.Random(seed)
    exp = [W(text=f"w{i}", start=i * 0.4) for i in range(n)]
    heard = []
    for i in range(n):
        spread = outlier_ms if rng.random() < outliers else jitter_ms
        heard.append(W(text=f"w{i}", start=i * 0.4 + (offset_ms + rng.uniform(-spread, spread)) / 1000))
    return exp, heard


class DriftScoreTests(unittest.TestCase):
    def test_in_sync_passes(self):
        self.assertTrue(score(*words())["pass"])

    def test_steady_200ms_offset_fails(self):
        r = score(*words(offset_ms=200))
        self.assertFalse(r["pass"])
        self.assertEqual(r["mean_signed_ms"], 200)

    def test_outliers_around_zero_pass_with_jitter_warning(self):
        # The measured Telugu pattern: most words tight, ~10% off by up to ~300 ms either way.
        r = score(*words(jitter_ms=30, outliers=0.12, outlier_ms=320))
        self.assertTrue(r["pass"], r)
        self.assertTrue(r["jitter_warning"])

    def test_wide_scatter_on_every_word_fails(self):
        self.assertFalse(score(*words(jitter_ms=180))["pass"])

    def test_too_few_matches_fails(self):
        exp, heard = words()
        self.assertFalse(score(exp, heard[:20])["pass"])


if __name__ == "__main__":
    unittest.main()
