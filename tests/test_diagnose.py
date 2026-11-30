"""Untranscribed-speech detection: speech the detector hears that no word covers."""

from __future__ import annotations

import unittest

from reels.ingest.diagnose import uncovered
from reels.ingest.transcribe import asr_settings


class UncoveredTests(unittest.TestCase):
    def test_a_missed_phrase_inside_speech_is_reported(self):
        regions = [(0.0, 40.0)]                                   # continuous speech (music bed)
        words = [(t, t + 0.3) for t in [x * 0.4 for x in range(0, 75)]]          # 0-30 s covered
        words += [(t, t + 0.3) for t in [32.0 + x * 0.4 for x in range(0, 20)]]  # 32-40 s covered
        gaps = uncovered(regions, words)
        self.assertEqual(len(gaps), 1)
        a, b = gaps[0]
        self.assertTrue(29.9 < a < 30.2 and 31.7 < b < 31.8, gaps)

    def test_short_breaths_are_ignored(self):
        words = [(0.0, 1.0), (1.5, 2.5)]                          # 0.5 s gap
        self.assertEqual(uncovered([(0.0, 2.5)], words), [])

    def test_speech_after_the_last_word_is_reported(self):
        self.assertEqual(uncovered([(0.0, 5.0)], [(0.0, 2.0)]), [(2.25, 5.0)])


class SwallowedTests(unittest.TestCase):
    def test_a_stretched_word_reveals_missed_speech(self):
        from types import SimpleNamespace as W

        from reels.ingest.diagnose import swallowed

        words = [W(start=t, end=t + 0.28) for t in [x * 0.3 for x in range(20)]]
        words.append(W(start=6.0, end=7.44))          # "వినిపి" over 1.44 s
        self.assertEqual(swallowed(words), [(6.45, 7.44)])
        self.assertEqual(swallowed(words[:20]), [])


class LanguageSettingTests(unittest.TestCase):
    def test_blank_language_means_detect(self):
        self.assertEqual(asr_settings({"speech_language": ""})["speech_language"], "auto")
        self.assertEqual(asr_settings({})["speech_language"], "auto")

    def test_explicit_language_is_kept(self):
        self.assertEqual(asr_settings({"speech_language": "en"})["language"], "en")


if __name__ == "__main__":
    unittest.main()
