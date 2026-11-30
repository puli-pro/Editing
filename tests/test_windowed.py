"""Overlapping-window decoding: every word once, in order, despite weak window ends; loops collapsed."""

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
WEAK_TAIL_S = 3.0  # like the real model: the last seconds of a window come back as one stretched word


class FakePipeline:
    def __init__(self, model):
        pass

    def transcribe(self, samples, clip_timestamps, **kw):
        segs = []
        for clip in clip_timestamps:
            s0, s1 = clip["start"], clip["end"]
            words = []
            k = int(np.ceil(s0 / WORD_EVERY - 1e-9))
            while k * WORD_EVERY < s1:
                s, e = k * WORD_EVERY, k * WORD_EVERY + 0.3
                if s >= s1 - WEAK_TAIL_S and s1 < len(samples) / RATE - 0.01:
                    words.append(NS(word=" stretched", start=s, end=s1, probability=0.99))
                    break
                text = f"w{k}" if e <= s1 else f"w{k}�"
                words.append(NS(word=" " + text, start=s, end=min(e, s1), probability=0.9))
                k += 1
            segs.append(NS(start=words[0].start if words else s0, words=words))
        return segs, NS(language="te")


class FakeSequentialModel:
    """Same behaviour, called once per window with that window's samples."""

    def __init__(self, starts):
        self.starts = iter(starts)
        self.pipe = FakePipeline(None)

    def transcribe(self, chunk, **kw):
        s0 = next(self.starts)
        segs, info = self.pipe.transcribe(np.zeros(10**8), [{"start": s0, "end": s0 + len(chunk) / RATE}])
        for seg in segs:            # sequential decoding reports times relative to the window
            for w in seg.words:
                w.start, w.end = w.start - s0, w.end - s0
        return segs, info


class WindowedTests(unittest.TestCase):
    TOTAL = 34.0

    def run_engine(self, batch: bool, overlap: float):
        engine = FasterWhisperEngine(windowed=True, chunk_length=10, overlap=overlap)
        engine.batch_windows = batch
        step = 10 - overlap
        padded = self.TOTAL + overlap
        starts = [0.0]
        while starts[-1] + 10 < padded:
            starts.append(starts[-1] + step)
        engine._model = FakeSequentialModel(starts)
        fake_fw = types.ModuleType("faster_whisper")
        fake_fw.decode_audio = lambda path, sampling_rate: np.zeros(int(self.TOTAL * RATE), dtype=np.float32)
        fake_fw.BatchedInferencePipeline = FakePipeline
        with mock.patch.dict(sys.modules, {"faster_whisper": fake_fw}):
            return engine.transcribe("clip.wav", "te")

    def check(self, t):
        texts = [w.text for w in t.words]
        expected = [f"w{k}" for k in range(int(self.TOTAL / WORD_EVERY) + 1) if k * WORD_EVERY + 0.3 <= self.TOTAL]
        self.assertEqual(texts, expected)                     # none lost, none doubled, no stretched filler
        self.assertEqual([w.id for w in t.words][:3], ["w_0001", "w_0002", "w_0003"])
        self.assertTrue(all(a.start <= b.start for a, b in zip(t.words, t.words[1:])))

    def test_sequential_every_word_once_despite_weak_window_ends(self):
        self.check(self.run_engine(batch=False, overlap=5.0))

    def test_batched_every_word_once_despite_weak_window_ends(self):
        self.check(self.run_engine(batch=True, overlap=5.0))


class CollapseTests(unittest.TestCase):
    def w(self, text, s):
        return Word("", text, s, s + 0.3, 0.9, "")

    def test_loops_collapse_but_a_real_double_stays(self):
        words = [self.w("ఓపెన్", i * 0.4) for i in range(4)] + [self.w("షాప్", 2.0)]
        out = collapse_repeats(words)
        self.assertEqual([x.text for x in out], ["ఓపెన్", "ఓపెన్", "షాప్"])
        self.assertAlmostEqual(out[1].end, 1.5)               # absorbed the looped time

    def test_alternating_words_are_untouched(self):
        words = [self.w(t, i * 0.4) for i, t in enumerate(["click", "చేయండి", "click", "చేయండి"])]
        self.assertEqual(len(collapse_repeats(words)), 4)


if __name__ == "__main__":
    unittest.main()
