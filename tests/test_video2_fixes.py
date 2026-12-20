"""Regressions found by running the whole pipeline on a second real clip (Video_2, a payment-app tutorial).

Each test pins one generalisation gap the first clip (a Settings tutorial) could not show."""

import unittest

from reels.asr.base import Word
from reels.plan.schema import Resolved


class LoanwordTests(unittest.TestCase):
    def test_finance_and_app_words_are_recovered(self):
        from reels.render.loanwords import to_english

        cases = {"స్టోర్": "store", "కార్డు": "card", "బ్యాంకు": "bank", "ఎమర్జెన్సీ": "emergency",
                 "ట్రాన్స్ఫర్": "transfer", "క్రెడిట్": "credit", "యాప్": "app", "డీటైల్స్": "details",
                 "సిట్యుయేషన్స్": "situations", "వ్యాలెట్లు": "wallet లు"}
        for te, en in cases.items():
            self.assertEqual(to_english(te), en, te)

    def test_native_words_stay_telugu(self):
        from reels.render.loanwords import to_english

        # తెలుసు ("know") became "tools" under the first epenthetic-u rule; యాభై is "fifty"; the old guards hold.
        for te in ("తెలుసు", "మీకు", "అది", "అంతర్", "క్లిగ్", "యాభై", "యాత్ర", "చాలు", "వాళ్లు", "మనకు"):
            self.assertIsNone(to_english(te), te)

    def test_consonant_ending_never_maps_to_a_vowel_ending(self):
        from reels.render.loanwords import to_english

        self.assertNotEqual(to_english("స్టోర్"), "story")


def _seg(texts):
    words = [Word(f"w_{k + 1:04d}", t, k * 0.5, k * 0.5 + 0.4, 1, "s", "s") for k, t in enumerate(texts)]
    return words, [Resolved("a", "s", 0.0, len(texts) * 0.5, 1.0, None, [w.id for w in words], "", "", 1)]


class DeviceTests(unittest.TestCase):
    def test_app_tutorial_is_a_tutorial(self):
        from reels.plan.devices import library, suggest

        words, seg = _seg(["download", "the", "app", "from", "store", "then", "select", "the", "option",
                           "enter", "the", "amount", "and", "details"])
        self.assertIn("ui_demo", {d["device"] for d in suggest(words, seg, library(), {}, (), {})})

    def test_count_up_needs_a_real_metric(self):
        from reels.plan.devices import library, metric_at, suggest

        self.assertEqual(metric_at(["get", "50", "off"], 1), 50)
        self.assertEqual(metric_at(["zero", "percent", "fee"], 0), 0)
        self.assertIsNone(metric_at(["these", "3", "settings"], 1))
        self.assertIsNone(metric_at(["three", "times"], 0))
        words, seg = _seg(["these", "3", "settings", "help", "you", "three", "times"])
        self.assertNotIn("kinetic_number_countup", {d["device"] for d in suggest(words, seg, library(), {}, (), {})})

    def test_ordinal_before_a_unit_is_not_a_chapter(self):
        from reels.plan.devices import library, suggest

        words, seg = _seg(["first", "two", "seconds", "matter", "seconds", "count", "next", "one"])
        self.assertNotIn("chapter_card", {d["device"] for d in suggest(words, seg, library(), {}, (), {})})

    def test_plan_caption_mode_wins_for_the_script_guard(self):
        from reels.plan.devices import library, suggest

        words, seg = _seg(["type", "the", "prompt", "and", "search"])
        brief = {"speech_language": "te-en"}
        te = {d["device"] for d in suggest(words, seg, library(), {}, (), brief, {"captions": {"mode": "te-mixed"}})}
        latin = {d["device"] for d in suggest(words, seg, library(), {}, (), brief)}       # default: Tenglish
        self.assertNotIn("kinetic_typewriter", te)
        self.assertIn("kinetic_typewriter", latin)


class CaptionAndCardTests(unittest.TestCase):
    def test_punch_size_follows_the_room_under_the_chin(self):
        from reels.render.captions_ass import build_ass

        seg = [Resolved("a", "s", 0.0, 4.0, 1.0, None, ["w_0001"], "", "", 120)]
        words = [Word("w_0001", "Reveal", 1.0, 1.5, 1, "s", "s")]
        full = build_ass(seg, words, {}, {"captions": {"highlight": "keywords"}}, {}, styles=[(0.9, 2.0, "punch")])
        tight = build_ass(seg, words, {}, {"captions": {"highlight": "keywords"}}, {}, styles=[(0.9, 2.0, "punch", 1.1)])
        self.assertIn(r"\fscx145", full)
        self.assertIn(r"\fscx110", tight)
        self.assertNotIn(r"\fscx145", tight)

    def test_docked_demo_card_may_run_longer(self):
        from reels.plan.inserts import CARD_DOCK_MAX_S, CARD_MAX_S

        self.assertGreaterEqual(CARD_DOCK_MAX_S, 9.0)
        self.assertLess(CARD_MAX_S, CARD_DOCK_MAX_S)

    def test_rows_get_meaningful_icons(self):
        from reels.render.devices_html import row_icon

        self.assertEqual(row_icon("Pay on Credit"), "card")
        self.assertEqual(row_icon("Bank details"), "bank")
        self.assertEqual(row_icon("Tuition fee"), "rupee")
        self.assertEqual(row_icon("Rent"), "home")


class EngineTests(unittest.TestCase):
    def test_slow_push_counts_when_set_on_segments(self):
        from pathlib import Path

        from reels.refs import techniques as tq

        by = {t["id"]: t for t in tq.load(Path(__file__).resolve().parents[1])}
        plan = {"segments": [{"id": "a", "push": 1.04}]}
        self.assertTrue(tq.realised(by["motion-slow-push"], plan, {}))
        self.assertFalse(tq.realised(by["motion-slow-push"], {"segments": [{"id": "a"}]}, {}))

    def test_invisible_craft_has_no_predicted_clash(self):
        from pathlib import Path

        from reels.refs import relations as rel
        from reels.refs import techniques as tq

        by = {t["id"]: t for t in tq.load(Path(__file__).resolve().parents[1])}
        p = rel.predict(by["pacing-length-30-45-tips"], by["motion-slow-push"])
        self.assertEqual(p["score"], 0.0)
        self.assertLessEqual(p["confidence"], 0.1)

    def test_kinetic_text_never_falls_back_to_follow(self):
        from reels.render.devices_html import BUILDERS, make_resolver

        with self.assertRaises(ValueError):
            BUILDERS["kinetic-text"]({"effect": "fade-up"}, make_resolver({}, 2.0), 2.0, {})
        src = (Path_insert := __import__("pathlib").Path(__file__).resolve().parents[1] / "src/reels/render/insert.py")
        self.assertIn("text_given", src.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()


class CoverTests(unittest.TestCase):
    def test_mouth_check_sees_teeth_that_jaw_open_misses(self):
        import numpy as np

        from reels.render.cover import mouth_open_share

        face = {"cx": 0.5, "cy": 0.4, "w": 0.3, "h": 0.2}
        closed = np.full((960, 540, 3), 150, np.uint8)               # skin tone everywhere
        teeth = closed.copy()
        teeth[int(960 * 0.44):int(960 * 0.48), int(540 * 0.45):int(540 * 0.55)] = 235   # a band of white teeth
        self.assertLess(mouth_open_share(closed, face), 0.05)
        self.assertGreater(mouth_open_share(teeth, face), mouth_open_share(closed, face) + 0.1)

    def test_cover_uses_the_measured_theme(self):
        from pathlib import Path

        src = (Path(__file__).resolve().parents[1] / "src/reels/render/cover.py").read_text(encoding="utf-8")
        self.assertIn("theme_tokens(project", src)


class LearnBaselineTests(unittest.TestCase):
    def test_learning_starts_at_the_first_rendered_plan(self):
        import json
        import tempfile
        import time
        from pathlib import Path

        from reels.learn.corrections import extract
        from reels.learn.history import first_seen, snapshot

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "analysis").mkdir()
            (root / "analysis" / "words.json").write_text(json.dumps({"words": []}), encoding="utf-8")
            plan = root / "edit_plan.json"

            def write(segs):
                plan.write_text(json.dumps({"segments": [{"id": s, "from_word": "w_0001", "to_word": "w_0002",
                                                          "reason": "r"} for s in segs]}), encoding="utf-8")
                time.sleep(1.05)

            write(["all"]); snapshot(root, "validate")                 # Claude's provisional scaffold
            self.assertIsNone(first_seen(root))
            write(["hook", "body"]); snapshot(root, "validate")
            snapshot(root, "draft render")                             # same plan rendered: marked, not duplicated
            self.assertEqual(first_seen(root), 1)
            self.assertEqual(extract(root)["changes"], [])            # nothing the creator changed yet
            write(["hook"]); snapshot(root, "validate")                # the creator's note: cut "body"
            kinds = {c["kind"] for c in extract(root)["changes"]}
        self.assertIn("segment_cut", kinds)
