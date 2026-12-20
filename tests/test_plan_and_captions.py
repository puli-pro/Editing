"""Plan validation, word-to-time resolution, crops and caption timing, with no media needed."""

from __future__ import annotations

import unittest

from reels.asr.base import Word
from reels.plan.schema import FPS, validate
from reels.render.captions_ass import build_ass, cards, display_text, timeline_words
from reels.render.graph import crop_for

PLATFORM = {"length_seconds": {"target": [1, 60], "max": 180},
            "safe_zone": {"x": [65, 1015], "y": [270, 1250]}}
PRESET = {"captions": {"words_per_card": [1, 3], "accent": "#FFD400", "case": "upper"}}


def w(n, text, start, end, src="a.mp4"):
    return Word(f"w_{n:04d}", text, start, end, 0.9, "s_001", source=src)


WORDS = [w(1, "Most", 0.50, 0.80), w(2, "people", 0.85, 1.20), w(3, "think.", 1.25, 1.60),
         w(4, "Sorry", 2.40, 2.80), w(5, "Hello", 0.20, 0.60, "b.mp4"), w(6, "there", 0.65, 1.00, "b.mp4")]
DUR = {"a.mp4": 5.0, "b.mp4": 3.0}


def plan(*segments, **extra):
    return {"schema_version": 1, "platform": "reels", "preset": "clean-punch",
            "segments": list(segments), **extra}


def seg(sid, a, b, **kw):
    return {"id": sid, "from_word": a, "to_word": b, "reason": "test", **kw}


class PlanTests(unittest.TestCase):
    def check(self, p):
        return validate(p, WORDS, DUR, PLATFORM, 2.0, {"clean-punch"})

    def test_valid_plan_resolves_padding_without_touching_neighbours(self):
        v = self.check(plan(seg("one", "w_0001", "w_0003")))
        self.assertTrue(v.ok, v.errors)
        s = v.segments[0]
        self.assertAlmostEqual(s.start, 0.44, places=3)               # 60 ms before "Most"
        self.assertGreaterEqual(s.end, 1.60)                          # never cuts "think."
        self.assertLess(s.end, WORDS[3].start)                        # never reaches "Sorry"
        self.assertAlmostEqual(round(s.duration * FPS), s.duration * FPS, places=6)  # whole frames
        self.assertEqual(s.text, "Most people think.")

    def test_cut_between_consecutive_words_keeps_all_audio(self):
        # "think." ends 1.60 and "Sorry" starts 2.40: 0.8 s the model may simply have missed.
        v = self.check(plan(seg("one", "w_0001", "w_0003"), seg("two", "w_0004", "w_0004")))
        a, b = v.segments
        self.assertAlmostEqual(a.end, b.start, places=4)           # no audio dropped
        self.assertAlmostEqual(a.duration * FPS, round(a.duration * FPS), places=6)
        self.assertGreater(b.end, WORDS[3].end)                    # "Sorry" still whole

    def test_non_consecutive_cut_still_drops_the_middle(self):
        v = self.check(plan(seg("one", "w_0001", "w_0002"), seg("two", "w_0004", "w_0004")))
        a, b = v.segments
        self.assertLess(a.end, WORDS[2].start + 0.01)               # "think." cut out
        self.assertGreater(b.start, WORDS[2].end - 0.01)

    def test_errors_are_specific(self):
        cases = {
            "existing word IDs": seg("x", "w_0001", "w_9999"),
            "different takes": seg("x", "w_0001", "w_0006"),
            "comes after": seg("x", "w_0003", "w_0001"),
            "zoom": seg("x", "w_0001", "w_0002", zoom=2.5),
            "pad_ms": seg("x", "w_0001", "w_0002", pad_ms=[0, 999]),
            "reason": {"id": "x", "from_word": "w_0001", "to_word": "w_0002"},
        }
        for needle, s in cases.items():
            with self.subTest(needle=needle):
                v = self.check(plan(s))
                self.assertFalse(v.ok)
                self.assertTrue(any(needle in e for e in v.errors), v.errors)

    def test_overrides_must_name_real_words(self):
        v = self.check(plan(seg("one", "w_0001", "w_0002"), word_overrides={"w_0404": "Claude"}))
        self.assertTrue(any("w_0404" in e for e in v.errors))

    def test_short_reel_warns_but_passes(self):
        p = dict(PLATFORM, length_seconds={"target": [15, 60], "max": 180})
        v = validate(plan(seg("one", "w_0001", "w_0002")), WORDS, DUR, p, 2.0, {"clean-punch"})
        self.assertTrue(v.ok)
        self.assertTrue(any("outside" in x for x in v.warnings))


class CaptionTests(unittest.TestCase):
    def resolved(self):
        return validate(plan(seg("a", "w_0001", "w_0003"), seg("b", "w_0005", "w_0006")),
                        WORDS, DUR, PLATFORM, 2.0, {"clean-punch"}).segments

    def test_words_move_onto_the_output_timeline(self):
        segs = self.resolved()
        tw = timeline_words(segs, WORDS, {})
        self.assertAlmostEqual(tw[0].start, WORDS[0].start - segs[0].start, places=3)
        self.assertAlmostEqual(tw[3].start, segs[0].duration + (WORDS[4].start - segs[1].start), places=3)

    def test_cards_break_at_sentence_end_and_at_cuts(self):
        groups = cards(timeline_words(self.resolved(), WORDS, {}), 3)
        self.assertEqual([[x.text for x in g] for g in groups], [["Most", "people", "think."], ["Hello", "there"]])

    def test_cards_never_end_on_a_weak_word_or_leave_an_orphan(self):
        from reels.render.captions_ass import TimedWord

        def tw(texts):
            out = [TimedWord(t, i * 0.3, i * 0.3 + 0.25, False) for i, t in enumerate(texts)]
            out[-1].last_in_segment = True
            return out

        g = cards(tw(["up", "here", "on", "the", "station."]), 3)
        self.assertEqual([[x.text for x in c] for c in g], [["up", "here"], ["on", "the", "station."]])
        g = cards(tw(["Hi", "and", "happy", "Thanksgiving."]), 3)
        self.assertEqual([[x.text for x in c] for c in g], [["Hi", "and"], ["happy", "Thanksgiving."]])

    def test_display_text_and_overrides(self):
        self.assertEqual(display_text("think."), "THINK")
        self.assertEqual(display_text("really?"), "REALLY?")
        self.assertEqual(display_text("తెలుగు,"), "తెలుగు")
        ass = build_ass(self.resolved(), WORDS, {"w_0005": "Namaste"}, PRESET, PLATFORM)
        self.assertIn("NAMASTE", ass)
        self.assertIn("\\c&H00D4FF&", ass)                            # accent on the spoken word
        self.assertIn(",670,1", ass)                                  # bottom margin = 1920 - 1250


class CaptionModeTests(unittest.TestCase):
    TE = [w(1, "నమస్కారం", 0.2, 0.8), w(2, "Claude", 0.9, 1.3)]

    def segs(self, p=None):
        p = p or plan(seg("a", "w_0001", "w_0002"))
        return validate(p, self.TE, {"a.mp4": 3.0}, PLATFORM, 2.0, {"clean-punch"}, "te").segments

    def test_tenglish_writes_telugu_in_latin_letters(self):
        ass = build_ass(self.segs(), self.TE, {}, PRESET, PLATFORM, mode="tenglish")
        self.assertIn("NAMASKARAM", ass)        # typed Tenglish: a long aa is short in a longer word
        self.assertNotIn("Style: Telugu", ass.split("[Events]")[1])   # all-Latin cards use the Latin style

    def test_te_script_keeps_telugu_and_mixes_fonts(self):
        ass = build_ass(self.segs(), self.TE, {}, PRESET, PLATFORM, mode="te-script")
        self.assertIn("నమస్కారం", ass)
        self.assertIn(",Telugu,", ass)
        self.assertIn("\\fnMontserrat", ass)                          # English word inside a Telugu card

    def test_cards_pop_in_once(self):
        ass = build_ass(self.segs(), self.TE, {}, PRESET, PLATFORM, mode="te-script")
        events = [l for l in ass.splitlines() if l.startswith("Dialogue")]
        self.assertIn(r"{\fscx92\fscy92\t(0,90,\fscx100\fscy100)}", events[0])
        self.assertNotIn("\x0c", ass)                                  # no stray form feeds from escapes
        self.assertNotIn("\\t(0,90", events[1])                       # second word of the same card

    def test_english_captions_for_telugu_speech_are_refused(self):
        p = plan(seg("a", "w_0001", "w_0002"), captions={"mode": "english"})
        v = validate(p, self.TE, {"a.mp4": 3.0}, PLATFORM, 2.0, {"clean-punch"}, "te")
        self.assertTrue(any("translation is not supported" in e for e in v.errors))

    def test_override_guard_warns_when_the_word_moved(self):
        p = plan(seg("a", "w_0001", "w_0002"), word_overrides={"w_0002": {"text": "Claude AI", "was": "cloud"}})
        v = validate(p, self.TE, {"a.mp4": 3.0}, PLATFORM, 2.0, {"clean-punch"}, "te")
        self.assertTrue(v.ok)
        self.assertTrue(any("was 'cloud'" in x for x in v.warnings))


class CropTests(unittest.TestCase):
    def test_vertical_4k_full_frame_and_punch_in(self):
        full = crop_for(2160, 3840, 1.0, None)
        self.assertEqual((full.w, full.h, full.x, full.y), (2160, 3840, 0, 0))
        punch = crop_for(2160, 3840, 1.2, {"cx": 0.5, "cy": 0.35})
        self.assertEqual((punch.w, punch.h), (1800, 3200))
        self.assertTrue(0 <= punch.x <= 2160 - 1800 and 0 <= punch.y <= 3840 - 3200)

    def test_landscape_source_gets_a_916_window(self):
        c = crop_for(3840, 2160, 1.0, None)
        self.assertEqual(c.h, 2160)
        self.assertAlmostEqual(c.w / c.h, 1080 / 1920, places=2)


if __name__ == "__main__":
    unittest.main()
