"""Overlapping-window decoding: every word once, in order, no half-words; loops collapsed."""

from __future__ import annotations

import sys
import types
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import numpy as np

from reels.asr.base import Word
from reels.asr.faster_whisper import FasterWhisperEngine, collapse_repeats

RATE = 16000
WORD_EVERY = 0.4   # continuous speech, no pauses (music bed)


class FakeModel:
    """Pretends the audio holds word k at k*0.4 s. A word cut by the window edge comes back
    garbled, like the real model at a chunk boundary."""

    def __init__(self, total_s):
        self.total = total_s
        self.offset = 0.0

    def transcribe(self, chunk, **kw):
        dur = len(chunk) / RATE
        words = []
        k = int(self.offset / WORD_EVERY)
        while k * WORD_EVERY < self.offset + dur:
            s, e = k * WORD_EVERY, k * WORD_EVERY + 0.3
            if s >= self.offset:
                text = f"w{k}" if e <= self.offset + dur else f"w{k}�-cut"
                words.append(NS(word=" " + text, start=s - self.offset, end=min(e, self.offset + dur) - self.offset,
                                probability=0.9))
            k += 1
        self.offset += dur - 2.0     # next window starts 2 s earlier than this one ended
        return [NS(words=words)], NS(language="te")


class WindowedTests(unittest.TestCase):
    def test_every_word_once_in_order(self):
        total = 34.0
        model = FakeModel(total)
        engine = FasterWhisperEngine(windowed=True, chunk_length=10, overlap=2.0)
        engine._model = model
        fake_fw = types.ModuleType("faster_whisper")
        fake_fw.decode_audio = lambda path, sampling_rate: np.zeros(int(total * RATE), dtype=np.float32)
        with mock.patch.dict(sys.modules, {"faster_whisper": fake_fw}):
            t = engine.transcribe("clip.wav", "te")
        texts = [w.text for w in t.words]
        expected = [f"w{k}" for k in range(int(total / WORD_EVERY) + 1) if k * WORD_EVERY + 0.3 <= total]
        self.assertEqual(texts, expected)                       # none lost, none doubled
        self.assertFalse(any("�" in x or "cut" in x for x in texts))
        self.assertEqual([w.id for w in t.words][:3], ["w_0001", "w_0002", "w_0003"])
        self.assertTrue(all(a.start <= b.start for a, b in zip(t.words, t.words[1:])))


class CollapseTests(unittest.TestCase):
    def w(self, text, s):
        return Word("", text, s, s + 0.3, 0.9, "")

    def test_loops_collapse_but_a_real_double_stays(self):
        words = [self.w("ఓపెన్", i * 0.4) for i in range(4)] + [self.w("షాప్", 2.0)]
        out = collapse_repeats(words)
        self.assertEqual([x.text for x in out], ["ఓపెన్", "ఓపెన్", "షాప్"])
        self.assertAlmostEqual(out[1].end, 1.5)                 # absorbed the looped time

    def test_alternating_words_are_untouched(self):
        words = [self.w(t, i * 0.4) for i, t in enumerate(["click", "చేయండి", "click", "చేయండి"])]
        self.assertEqual(len(collapse_repeats(words)), 4)


if __name__ == "__main__":
    unittest.main()
