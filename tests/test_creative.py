"""Creative pass: pause tightening ("cut every breath"), key-word caption emphasis, retention checks."""

import unittest

from reels.asr.base import Word
from reels.plan.schema import JUMP_ZOOM, Resolved, tighten, validate
from reels.qa.checks import check_retention, visual_changes
from reels.render.captions_ass import TimedWord, build_ass, key_word

# Five words with a long pause (0.8 s) after the second and a short one (0.1 s) after the fourth.
WORDS = [Word("w_0001", "Turn", 0.0, 0.3, 0.9, "s", "a.mp4"), Word("w_0002", "on", 0.35, 0.6, 0.9, "s", "a.mp4"),
         Word("w_0003", "mono", 1.4, 1.8, 0.9, "s", "a.mp4"), Word("w_0004", "audio", 1.85, 2.3, 0.9, "s", "a.mp4"),
         Word("w_0005", "now", 2.4, 2.7, 0.9, "s", "a.mp4")]
PLATFORM = {"length_seconds": {"target": [1, 60], "max": 180}}


def plan(**seg):
    s = {"id": "a", "from_word": "w_0001", "to_word": "w_0005", "zoom": 1.0, "reason": "r"}
    s.update(seg)
    return {"schema_version": 1, "platform": "reels", "preset": "editorial", "segments": [s]}


class TightenTests(unittest.TestCase):
    def test_long_pause_is_cut_short_pause_kept(self):
        segs, cut, saved = tighten(plan()["segments"], WORDS, 220, 2.0)
        self.assertEqual(cut, 1)
        self.assertEqual([(s["from_word"], s["to_word"]) for s in segs], [("w_0001", "w_0002"), ("w_0003", "w_0005")])
        self.assertAlmostEqual(saved, 0.8 - 0.09, places=2)
        self.assertEqual(segs[1]["zoom"], JUMP_ZOOM)                      # the jump cut changes framing

    def test_resolved_reel_is_shorter_and_pieces_are_not_rejoined(self):
        loose = validate(plan(), WORDS, {"a.mp4": 5.0}, PLATFORM, 2.0, {"editorial"})
        tight = validate(plan(), WORDS, {"a.mp4": 5.0}, PLATFORM, 2.0, {"editorial"}, tighten_ms=220)
        self.assertEqual(len(tight.segments), 2)
        self.assertTrue(tight.segments[1].tight)
        self.assertLess(tight.duration, loose.duration - 0.5)
        self.assertGreater(tight.segments[1].start - tight.segments[0].end, 0.5)   # the pause is gone
        self.assertTrue(any("tightened" in w for w in tight.warnings))

    def test_segment_can_opt_out(self):
        segs, cut, _ = tighten(plan(tighten=False)["segments"], WORDS, 220, 2.0)
        self.assertEqual((len(segs), cut), (1, 0))


class EmphasisTests(unittest.TestCase):
    def tw(self, text, raw=None):
        return TimedWord(text, 0.0, 0.3, False, "", raw or text)

    def test_numbers_beat_names_beat_long_words(self):
        card = [self.tw("settings"), self.tw("3"), self.tw("Claude")]
        self.assertEqual(key_word(card, ("Claude",)).text, "3")
        self.assertEqual(key_word([self.tw("settings"), self.tw("Claude")], ("Claude",)).text, "Claude")
        self.assertEqual(key_word([self.tw("turn"), self.tw("accessibility")], ()).text, "accessibility")
        self.assertIsNone(key_word([self.tw("on"), self.tw("the")], ()))

    def test_english_term_inside_telugu_is_the_key(self):
        card = [self.tw("మీరు"), self.tw("mono", raw="మోనో"), self.tw("చేయండి")]
        self.assertEqual(key_word(card, ()).text, "mono")

    def test_keywords_mode_tints_one_word_per_card_not_every_word(self):
        seg = [Resolved("a", "a.mp4", 0.0, 3.0, 1.0, None, [w.id for w in WORDS[2:4]], "", "", 90)]
        words = [Word("w_0003", "mono", 0.1, 0.5, 0.9, "s", "a.mp4"), Word("w_0004", "accessibility", 0.6, 1.2, 0.9, "s", "a.mp4")]
        preset = {"captions": {"highlight": "keywords", "words_per_card": [1, 2], "accent": "#B9A6FF"}}
        ass = build_ass(seg, words, {}, preset, {})
        events = [l for l in ass.splitlines() if l.startswith("Dialogue")]
        self.assertEqual(len(events), 1)                                   # one event per card, no karaoke
        self.assertEqual(events[0].count("\\c&HFFA6B9&"), 1)               # one tinted word
        self.assertIn("&HFFA6B9&}ACCESSIBILITY", events[0])
        chosen = build_ass(seg, words, {}, preset, {}, emphasis={"w_0003"})
        self.assertIn("&HFFA6B9&}MONO", chosen)                            # the plan's choice wins


class RetentionTests(unittest.TestCase):
    def info(self, zooms, inserts=()):
        segs, t = [], 0.0
        for k, z in enumerate(zooms):
            segs.append({"source": "a.mp4", "start": t, "end": t + 3.0, "zoom": z, "crop": {"w": 1, "h": 1, "x": 0, "y": 0}})
            t += 3.0
        return {"segments": segs, "inserts": list(inserts)}

    def test_invisible_cuts_do_not_count_as_change(self):
        self.assertEqual(visual_changes(self.info([1.0, 1.0, 1.0])), [0.0, 9.0])
        self.assertEqual(visual_changes(self.info([1.0, 1.1, 1.0])), [0.0, 3.0, 6.0, 9.0])

    def test_long_static_stretch_and_missing_hook_warn(self):
        found = check_retention(self.info([1.0, 1.0, 1.0]), 6.0, caption_starts=[1.6])
        self.assertEqual([f.level for f in found], ["warn", "warn"])

    def test_cards_and_punch_ins_pass(self):
        info = self.info([1.0, 1.1, 1.0], inserts=[{"start": 0.0, "end": 1.0}])
        found = check_retention(info, 6.0, caption_starts=[0.3])
        self.assertEqual([f.level for f in found], ["pass"])


if __name__ == "__main__":
    unittest.main()
