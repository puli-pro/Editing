"""One caption format per video (Tenglish by default) and the extensible creative library. No media written."""

from __future__ import annotations

import unittest

from reels.asr.base import Word
from reels.plan.schema import caption_mode, validate
from reels.render.captions_ass import build_ass

PLATFORM = {"length_seconds": {"target": [1, 60], "max": 180},
            "safe_zone": {"x": [65, 1015], "y": [270, 1250]}}


def w(n, text, start, end):
    return Word(f"w_{n:04d}", text, start, end, 0.9, "s_001", source="a.mp4")


def plan(**extra):
    return {"schema_version": 1, "platform": "reels", "preset": "clean-punch",
            "segments": [{"id": "a", "from_word": "w_0001", "to_word": "w_0003", "reason": "test"}], **extra}


class CaptionFormatDefaultTests(unittest.TestCase):
    def test_tenglish_is_the_default_for_any_telugu_speech(self):
        for lang in ("te", "te-en", "tenglish", "te-IN"):
            self.assertEqual(caption_mode({}, lang), "tenglish", lang)
        self.assertEqual(caption_mode({}, "en"), "english")
        self.assertEqual(caption_mode({}, None), "english")

    def test_the_other_formats_are_one_setting_away(self):
        self.assertEqual(caption_mode({}, "te-en", "telugu"), "te-script")
        self.assertEqual(caption_mode({}, "te-en", "mix"), "te-mixed")
        self.assertEqual(caption_mode({"captions": {"mode": "te-script"}}, "te-en", "mix"), "te-script")

    def test_the_creators_examples_in_one_format_each(self):
        words = [w(1, "నేను", 0.1, 0.4), w(2, "మీటింగ్‌కి", 0.45, 0.9), w(3, "వెళ్తున్నా", 0.95, 1.4)]
        v = validate(plan(), words, {"a.mp4": 3.0}, PLATFORM, 2.0, {"clean-punch"}, "te-en")
        preset = {"captions": {"words_per_card": 3, "case": "none"}}

        def text(mode):
            ass = build_ass(v.segments, words, {}, preset, PLATFORM, mode=mode)
            line = [ln for ln in ass.splitlines() if ln.startswith("Dialogue:")][-1]
            import re
            return re.sub(r"\{[^}]*\}", "", line.split(",,", 2)[-1].split(",", 4)[-1]).strip()

        self.assertEqual(text("tenglish").lower(), "nenu meeting ki velthunna")
        mixed = text("te-mixed")
        self.assertIn("meeting", mixed.lower())
        self.assertIn("నేను", mixed)
        self.assertNotIn("meeting", text("te-script").lower())

    def test_a_render_writes_only_its_own_format(self):
        import inspect

        from reels.render import run

        src = inspect.getsource(run.caption_sidecars)
        self.assertIn("modes = [caption_mode(", src)
        self.assertNotIn("formats_for(", src)


class TransitionLibraryTests(unittest.TestCase):
    def test_library_is_valid_and_holds_builtins_and_recipes(self):
        from reels.render import transitions as tr

        self.assertEqual(tr.validate_library(), [])
        self.assertGreaterEqual(len(tr.TYPED), 17)
        self.assertTrue(all(tr.CATALOG[t].builtin for t in ("flash", "whip-left", "glitch", "iris", "shake")))
        self.assertTrue(any(not t.builtin and t.recipe for t in tr.CATALOG.values()))

    def test_every_primitive_builds(self):
        from reels.render.transitions import PRIMITIVES, Transition, recipe_chain

        opts = {"blur": {"sigma": [9, 5, 2]}, "dblur": {"angle": 90, "radius": [40, 20, 5]},
                "rgbshift": {"values": [9, 4, 1]}, "fade": {"colour": "white"}}
        for kind in PRIMITIVES:
            t = Transition("x", "X", "motion", 1, 3, 3, "test", "t", recipe={"head": [{kind: opts.get(kind, {})}],
                                                                              "tail": [{kind: opts.get(kind, {})}]})
            head = recipe_chain(t, "head", 3, 0, 3, "#FFD400")
            tail = recipe_chain(t, "tail", 3, 27, 30, "#FFD400")
            if kind != "saturation":
                self.assertTrue(head and tail, kind)
            if head and kind != "fade":
                self.assertIn("enable=", head, kind)              # every effect is gated to its own frames

    def test_rotation_is_covered_by_its_zoom(self):
        from reels.render.transitions import head_chain

        chain = head_chain("spin")
        self.assertIn("rotate=", chain)
        self.assertIn("0.2377", chain)                  # cos 8 + sin 8 x 16/9 - 1: no black corner

    def test_a_library_transition_joins_the_planner_menu_and_has_a_sound(self):
        from reels.plan.sfx import transition_sound
        from reels.plan.transitions import MENU

        self.assertIn("spin", MENU["section"]["high"])
        self.assertIn("dream", MENU["time"]["low"])
        self.assertEqual(transition_sound("spin"), "whoosh.short")
        self.assertEqual(transition_sound("whip-left"), "whoosh.short")
        self.assertIsNone(transition_sound("blur"))


class MotionLibraryTests(unittest.TestCase):
    WORDS = [w(1, "Save", 0.2, 0.5), w(2, "money", 0.55, 1.0), w(3, "today.", 1.05, 1.5)]

    def test_every_library_motion_draws(self):
        from reels.render.captions_ass import caption_motions

        v = validate(plan(), self.WORDS, {"a.mp4": 3.0}, PLATFORM, 2.0, {"clean-punch"}, "en")
        for m in caption_motions():
            ass = build_ass(v.segments, self.WORDS, {}, {"captions": {"words_per_card": 3, "motion": m}}, PLATFORM)
            self.assertIn("Dialogue:", ass, m)

    def test_a_data_only_motion_uses_its_template(self):
        v = validate(plan(), self.WORDS, {"a.mp4": 3.0}, PLATFORM, 2.0, {"clean-punch"}, "en")
        ass = build_ass(v.segments, self.WORDS, {}, {"captions": {"words_per_card": 3, "motion": "rise"}}, PLATFORM)
        self.assertIn("\\fscy55\\t(", ass)
        self.assertNotIn("$off", ass)

    def test_style_picks_the_motion_from_library_rules(self):
        from reels.plan.style import choose_motion

        self.assertEqual(choose_motion(True, None, {})[0], "build")
        self.assertEqual(choose_motion(False, "suspense-reveal", {})[0], "build")
        self.assertEqual(choose_motion(False, None, {"tone_playful": 1})[0], "dynamic")

    def test_plan_validation_accepts_library_motions(self):
        v = validate(plan(captions={"motion": "burst"}), self.WORDS, {"a.mp4": 3.0}, PLATFORM, 2.0, {"clean-punch"}, "en")
        self.assertFalse([e for e in v.errors if "motion" in e])
        v = validate(plan(captions={"motion": "nope"}), self.WORDS, {"a.mp4": 3.0}, PLATFORM, 2.0, {"clean-punch"}, "en")
        self.assertTrue([e for e in v.errors if "motion" in e])


class CreativeCheckTests(unittest.TestCase):
    def test_the_whole_library_is_usable(self):
        from reels.creative import check

        self.assertEqual(check(), [])

    def test_every_bundled_font_has_its_licence(self):
        from reels.creative import font_rows

        for f in font_rows():
            if f["present"]:
                self.assertTrue(f["licence"] and f["licence_text"], f["file"])


if __name__ == "__main__":
    unittest.main()
