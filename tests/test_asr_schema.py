"""The engine-neutral transcript format every ASR adapter writes."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from reels.asr.base import SCHEMA_VERSION, Segment, Transcript, Word, segment_id, word_id


class TranscriptSchemaTests(unittest.TestCase):
    def test_ids_are_stable_and_sortable(self):
        self.assertEqual(word_id(42), "w_0042")
        self.assertEqual(segment_id(7), "s_007")
        self.assertLess(word_id(9), word_id(10))

    def test_round_trip_keeps_telugu_and_null_confidence(self):
        t = Transcript(
            engine="sarvam", model="saaras:v4", language="te", audio="clip.wav", duration=2.0,
            words=[Word("w_0001", "నమస్కారం", 0.10, 0.82, None, "s_001"),
                   Word("w_0002", "Claude", 0.90, 1.30, 0.91, "s_001")],
            segments=[Segment("s_001", 0.10, 1.30, "నమస్కారం Claude")],
            word_timestamps="aligned",
        )
        path = t.write(Path(tempfile.mkdtemp()) / "analysis" / "words.json")
        raw = path.read_text(encoding="utf-8")
        self.assertIn("నమస్కారం", raw)  # written as UTF-8, not \u escapes
        data = json.loads(raw)
        self.assertEqual(data["schema_version"], SCHEMA_VERSION)
        self.assertIsNone(data["words"][0]["conf"])
        self.assertEqual(data["word_timestamps"], "aligned")
        self.assertEqual(t.text, "నమస్కారం Claude")


if __name__ == "__main__":
    unittest.main()
