"""Hardening pass after the first real clip: loanwords, pacing, backing, clean, reference scoring."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from reels.asr.base import Word
from reels.plan.qa_patch import validate_patch
from reels.plan.schema import Resolved, pacing_warnings
from reels.render.captions_ass import build_ass, caption_text
from reels.render.loanwords import skeleton, to_english


class LoanwordTests(unittest.TestCase):
    def test_loanwords_from_the_real_clip_come_back_in_english(self):
        cases = {"సెట్టింగ్స్": "settings", "మొబైల్": "mobile", "బ్యాటరీ": "battery", "క్లిక్": "click",
                 "ఆక్సెసిబిలిటీ": "accessibility", "ఆల్వేస్": "always", "వీడియో": "video",
                 "డిస్ప్లేని": "display ని"}
        for te, en in cases.items():
            with self.subTest(te=te):
                self.assertEqual(to_english(te), en)

    def test_native_telugu_words_are_never_converted(self):
        for te in ["మీకు", "మన", "చాలా", "ఉంటుంది", "చేయండి", "తర్వాత", "ఎక్కువ", "కానీ", "మీరు", "సరే",
                   "అది", "అంతర్", "క్లిగ్"]:
            with self.subTest(te=te):
                self.assertIsNone(to_english(te))     # మీకు->mic, అది->audio, అంతర్->enter, క్లిగ్->college

    def test_glossary_words_are_recognised(self):
        self.assertEqual(to_english("క్లాడ్", ("Claude",)), "Claude")

    def test_skeleton_collapses_spelling_variants(self):
        self.assertEqual(skeleton("settings"), skeleton("settings"))
        self.assertEqual(skeleton("notification"), skeleton("notifikeshan"))

    def test_mixed_mode_keeps_telugu_and_swaps_loanwords(self):
        self.assertEqual(caption_text("సెట్టింగ్స్", "te-mixed"), "settings")
        self.assertEqual(caption_text("మీకు", "te-mixed"), "మీకు")
        self.assertEqual(caption_text("సెట్టింగ్స్", "te-script"), "సెట్టింగ్స్")


def res(sid, start, dur, zoom=1.0):
    return Resolved(sid, "a.mp4", start, start + dur, zoom, None, ["w_0001"], "", "", round(dur * 30))


class PacingTests(unittest.TestCase):
    def test_long_hold_is_flagged(self):
        w = pacing_warnings([res("a", 0, 5), res("b", 5, 20.8, 1.1)], 8, 0.1)
        self.assertTrue(any("b holds one frame for 20.8 s" in x for x in w), w)

    def test_invisible_cuts_count_as_one_hold(self):
        w = pacing_warnings([res("a", 0, 5), res("b", 5, 5)], 8, 0.1)       # same zoom, contiguous
        self.assertTrue(any("a+b holds one frame for 10.0 s" in x for x in w), w)

    def test_alternating_zoom_passes(self):
        self.assertEqual(pacing_warnings([res("a", 0, 4), res("b", 4, 4, 1.15), res("c", 8, 4)], 8, 0.1), [])

    def test_slow_hook_is_flagged(self):
        self.assertTrue(any(x.startswith("hook:") for x in pacing_warnings([res("a", 0, 4)], 8, 0.9)))


class BackingTests(unittest.TestCase):
    def test_backing_switches_to_a_translucent_box(self):
        seg = Resolved("a", "a.mp4", 0.0, 1.0, 1.0, None, ["w_0001"], "", "", 30)
        words = [Word("w_0001", "hello", 0.1, 0.5, 0.9, "s_001", "a.mp4")]
        plain = build_ass([seg], words, {}, {}, {})
        boxed = build_ass([seg], words, {}, {}, {}, backing=True)
        self.assertIn(",1,7,0,2,", plain)
        self.assertIn("&H66000000", boxed)                 # one translucent box per line
        self.assertIn(",4,4,0,2,", boxed)                  # BorderStyle 4, crisp 4 px outline

    def test_backing_is_a_whitelisted_patch_field(self):
        self.assertEqual(validate_patch({"caption_backing": True}, {"segments": []}), [])
        self.assertTrue(validate_patch({"caption_backing": "yes"}, {"segments": []}))


class MaintainTests(unittest.TestCase):
    def setUp(self):
        self.repo = Path(tempfile.mkdtemp())
        (self.repo / "pyproject.toml").write_text('[project]\nname = "reels"\n', encoding="utf-8")
        self.proj = self.repo / "projects" / "demo"
        (self.proj / "renders" / "draft").mkdir(parents=True)
        (self.proj / "renders" / "work" / "20261130-100000").mkdir(parents=True)
        (self.proj / "analysis").mkdir()

    def test_clean_keeps_newest_drafts_and_removes_the_rest(self):
        from reels.maintain import clean

        d = self.proj / "renders" / "draft"
        names = ["demo-20261130-100000", "demo-20261130-110000", "demo-20261130-120000", "demo-20261130-120000-25fps"]
        for n in names:
            (d / f"{n}.mp4").write_bytes(b"x" * 1000)
        with mock.patch("reels.project.find_repo_root", return_value=self.repo):
            doomed, _ = clean("demo", keep=2)
        left = sorted(p.name for p in d.glob("*.mp4"))
        self.assertEqual(left, ["demo-20261130-110000.mp4", "demo-20261130-120000.mp4"])
        self.assertFalse((self.proj / "renders" / "work" / "20261130-100000").exists())

    def test_reference_scoring(self):
        from reels.maintain import reference_score, score_text

        self.assertEqual(score_text("మీ దగ్గర మొబైల్", "మీ దగ్గర మొబైల్")["wer"], 0.0)
        (self.proj / "analysis" / "words.json").write_text(json.dumps(
            {"engine": "faster-whisper", "model": "m", "meta": {}, "segments": [],
             "words": [{"text": t} for t in ["మీ", "దగ్గర", "మొబైల్"]]}), encoding="utf-8")
        (self.proj / "reference.txt").write_text("# comment\nమీ దగ్గర వీవో మొబైల్\n", encoding="utf-8")
        with mock.patch("reels.project.find_repo_root", return_value=self.repo):
            r = reference_score("demo")
        self.assertAlmostEqual(r["wer"], 0.25)            # one missing word of four


if __name__ == "__main__":
    unittest.main()
