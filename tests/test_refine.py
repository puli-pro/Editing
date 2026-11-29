"""Word-edge snapping: starts and ends move out of silence, never into a word."""

from __future__ import annotations

import unittest

from reels.asr.base import Word
from reels.asr.refine import LEAD_S, TAIL_S, snap_words


def w(n, start, end):
    return Word(f"w_{n:04d}", f"word{n}", start, end, 0.9, "s_001")


class SnapTests(unittest.TestCase):
    def test_early_start_after_pause_moves_to_onset(self):
        # Whisper says word 2 starts at 1.20, but the audio is silent until 1.60.
        words = [w(1, 0.2, 0.9), w(2, 1.20, 1.9)]
        out, moved = snap_words(words, [(0.95, 1.60)])
        self.assertAlmostEqual(out[1].start, 1.60 - LEAD_S, places=3)
        self.assertEqual(moved, 1)

    def test_late_end_before_pause_moves_to_offset(self):
        words = [w(1, 0.2, 1.40), w(2, 2.0, 2.5)]
        out, _ = snap_words(words, [(1.00, 1.95)])
        self.assertAlmostEqual(out[0].end, 1.00 + TAIL_S, places=3)

    def test_late_start_after_pause_is_pulled_back(self):
        words = [w(1, 0.2, 0.9), w(2, 1.85, 2.4)]          # sound really returns at 1.60
        out, _ = snap_words(words, [(0.95, 1.60)])
        self.assertAlmostEqual(out[1].start, 1.60 - LEAD_S, places=3)

    def test_words_in_continuous_speech_are_untouched(self):
        words = [w(1, 0.2, 0.5), w(2, 0.52, 0.9)]
        out, moved = snap_words(words, [(2.0, 3.0)])
        self.assertEqual((out[0].start, out[1].start, moved), (0.2, 0.52, 0))

    def test_offset_maps_wav_time_to_source_time(self):
        out, _ = snap_words([w(1, 1.30, 2.0)], [(0.0, 1.0)], offset=0.5)  # silence 0.5-1.5 in source
        self.assertAlmostEqual(out[0].start, 1.5 - LEAD_S, places=3)


if __name__ == "__main__":
    unittest.main()
