"""qa_patch bound to its plan, Tenglish captions, hidden-word overrides, command-length guard."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from reels.asr.base import Word
from reels.plan.qa_patch import load_patch, save_patch
from reels.plan.schema import Resolved, caption_mode, validate
from reels.render.captions_ass import caption_text, timeline_words


class PatchBindingTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.plan = {"schema_version": 1, "segments": [{"id": "hook"}]}
        (self.root / "edit_plan.json").write_text(json.dumps(self.plan), encoding="utf-8")

    def test_patch_applies_to_the_plan_it_was_made_for(self):
        save_patch(self.root, {"gain_db": 1.5}, self.plan)
        self.assertEqual(load_patch(self.root, self.plan, log=lambda m: None)["gain_db"], 1.5)

    def test_patch_for_an_older_plan_is_set_aside_not_applied(self):
        save_patch(self.root, {"gain_db": 1.5, "caption_backing": True}, self.plan)
        (self.root / "edit_plan.json").write_text(json.dumps({**self.plan, "x": 1}), encoding="utf-8")
        said = []
        self.assertEqual(load_patch(self.root, self.plan, log=said.append), {})
        self.assertFalse((self.root / "qa_patch.json").exists())
        self.assertTrue((self.root / "qa_patch.stale.json").exists())
        self.assertIn("different edit_plan.json", said[0])

    def test_patch_without_a_binding_is_treated_as_stale(self):
        (self.root / "qa_patch.json").write_text('{"gain_db": 2.0}', encoding="utf-8")
        self.assertEqual(load_patch(self.root, self.plan, log=lambda m: None), {})


class TenglishTests(unittest.TestCase):
    def test_tenglish_spells_english_words_as_english(self):
        self.assertEqual(caption_text("మొబైల్", "tenglish"), "mobile")      # not "mobail"
        self.assertEqual(caption_text("లేదంటే", "tenglish"), "ledante")
        self.assertEqual(caption_text("సెట్టింగ్స్", "tenglish"), "settings")

    def test_caption_mode_priority(self):
        self.assertEqual(caption_mode({}, "tenglish"), "tenglish")
        self.assertEqual(caption_mode({}, "te-en"), "tenglish")                         # Tenglish is the default
        self.assertEqual(caption_mode({}, "te-en", "te-mixed"), "te-mixed")             # brief beats default
        self.assertEqual(caption_mode({"captions": {"mode": "te-script"}}, "te-en", "tenglish"), "te-script")

    def test_tenglish_speech_uses_the_telugu_engine(self):
        from reels.ingest.transcribe import asr_settings

        self.assertEqual(asr_settings({"speech_language": "tenglish"})["language"], "te")

    def test_english_captions_are_still_refused_for_tenglish_speech(self):
        words = [Word("w_0001", "మీ", 0.1, 0.4, 0.9, "s_001", "a.mp4")]
        plan = {"schema_version": 1, "platform": "reels", "preset": "p", "captions": {"mode": "english"},
                "segments": [{"id": "a", "from_word": "w_0001", "to_word": "w_0001", "reason": "r"}]}
        v = validate(plan, words, {"a.mp4": 2.0}, {"length_seconds": {"target": [0, 60]}}, 2.0, {"p"}, "tenglish")
        self.assertTrue(any("translation is not supported" in e for e in v.errors))


class HiddenWordTests(unittest.TestCase):
    def test_empty_override_hides_the_word_and_keeps_the_card_break(self):
        words = [Word("w_0001", "బ్యాంక్", 0.1, 0.4, 0.9, "s_001", "a.mp4"),
                 Word("w_0002", "రంగ్", 0.45, 0.8, 0.9, "s_001", "a.mp4")]
        seg = Resolved("a", "a.mp4", 0.0, 1.0, 1.0, None, ["w_0001", "w_0002"], "", "", 30)
        tw = timeline_words([seg], words, {"w_0001": "background", "w_0002": ""})
        self.assertEqual([t.text for t in tw], ["background"])
        self.assertTrue(tw[-1].last_in_segment)

    def test_empty_override_validates_but_whitespace_does_not(self):
        words = [Word("w_0001", "a", 0.1, 0.4, 0.9, "s_001", "a.mp4")]
        base = {"schema_version": 1, "platform": "reels", "preset": "p",
                "segments": [{"id": "a", "from_word": "w_0001", "to_word": "w_0001", "reason": "r"}]}
        plat = {"length_seconds": {"target": [0, 60]}}
        ok = validate({**base, "word_overrides": {"w_0001": ""}}, words, {"a.mp4": 2.0}, plat, 2.0, {"p"})
        bad = validate({**base, "word_overrides": {"w_0001": "  "}}, words, {"a.mp4": 2.0}, plat, 2.0, {"p"})
        self.assertTrue(ok.ok, ok.errors)
        self.assertFalse(bad.ok)


class BriefTargetTests(unittest.TestCase):
    def test_reel_longer_than_the_brief_target_warns(self):
        words = [Word("w_0001", "a", 0.1, 0.4, 0.9, "s_001", "a.mp4"), Word("w_0002", "b", 49.0, 50.0, 0.9, "s_001", "a.mp4")]
        plan = {"schema_version": 1, "platform": "reels", "preset": "p",
                "segments": [{"id": "a", "from_word": "w_0001", "to_word": "w_0002", "reason": "r"}]}
        plat = {"length_seconds": {"target": [15, 60]}}
        v = validate(plan, words, {"a.mp4": 60.0}, plat, 2.0, {"p"}, target_seconds=45)
        self.assertTrue(any("brief's target of 45 s" in w for w in v.warnings), v.warnings)
        v = validate(plan, words, {"a.mp4": 60.0}, plat, 2.0, {"p"}, target_seconds=55)
        self.assertFalse(any("brief's target" in w for w in v.warnings))


class CommandLengthTests(unittest.TestCase):
    def test_overlong_commands_fail_with_a_clear_message(self):
        from reels.ff import FFmpegError, run

        with self.assertRaises(FFmpegError) as ctx:
            run(["ffmpeg"] + ["-i", "x" * 100] * 400)
        self.assertIn("over the Windows limit", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
