"""Quality audit 2026-12-15: what draft 7 of two-tutorials showed and the pipeline now does about it."""
import unittest
from types import SimpleNamespace as N

from reels.plan import compose as C
from reels.plan import sound as SD
from reels.plan.inserts import actions_of
from reels.plan.wordplay import meant_words

ROLES = {"text", "click", "key", "tick", "click.confirm", "snap", "pop", "land.light", "whoosh.short"}


class ActionTests(unittest.TestCase):
    times = {"w_1": (1.0, 1.2), "w_2": (2.0, 2.3), "w_3": (3.0, 3.2), "w_9": (9.0, 9.2)}

    def test_a_ui_demo_names_each_action_by_what_it_does(self):
        entry = {"template": "ui-steps", "data": {"steps": [
            {"do": "tap", "row": "Pay on Credit", "at": "w_1"},
            {"do": "tap", "row": "Wi-Fi Scanning", "at": "w_2"},
            {"do": "type", "row": "Amount", "at": "w_3"}]}}
        self.assertEqual(actions_of(entry, self.times, 0.5, 4.0), ((1.0, "tap"), (2.0, "toggle"), (3.0, "type")))

    def test_actions_outside_the_graphic_are_dropped(self):
        entry = {"template": "ui-steps", "data": {"steps": [{"do": "tap", "row": "A", "at": "w_9"}]}}
        self.assertEqual(actions_of(entry, self.times, 0.5, 4.0), ())

    def test_a_code_is_typed_on_its_word(self):
        entry = {"template": "search-pill", "data": {"kind": "code", "at": "w_2"}}
        self.assertEqual(actions_of(entry, self.times, 1.5, 4.0), ((2.0, "type"),))

    def test_the_follow_press_lands_on_the_ask_word(self):
        entry = {"template": "follow-cta", "data": {"text": "Follow", "at": "w_3"}}
        self.assertEqual(actions_of(entry, self.times, 1.4, 4.0), ((3.0, "press"),))
        no_word = {"template": "follow-cta", "data": {}}
        self.assertEqual(actions_of(no_word, self.times, 1.0, 3.0), ((1.9, "press"),))


class ActionSoundTests(unittest.TestCase):
    def ins(self, iid, start, end, actions, template="ui-steps"):
        return N(id=iid, start=start, end=end, template=template, mode="card", actions=actions)

    def test_each_action_sounds_as_itself(self):
        cues, _ = SD.beat_cues([self.ins("u", 1.0, 5.0, ((2.0, "tap"), (3.0, "toggle"), (4.0, "type")))],
                               ROLES, -18.0, {}, [])
        acts = {c.time: c.role for c in cues if c.id.startswith("act-")}
        self.assertEqual(acts, {2.0: "text", 3.0: "snap", 4.0: "key"})

    def test_a_short_cta_still_sounds_its_press(self):
        cues, notes = SD.beat_cues([self.ins("f", 1.0, 1.6, ((1.3, "press"),), template="follow-cta")],
                                   ROLES, -18.0, {}, [])
        self.assertEqual([c.role for c in cues], ["click.confirm"])
        self.assertTrue(any("no sound" in n for n in notes), "the entry stays silent under the minimum length")

    def test_word_moments_land_softly(self):
        self.assertEqual(SD.family("word-swap", "overlay"), "words")


class MeaningFilterTests(unittest.TestCase):
    def test_meant_words_come_from_the_meaning(self):
        m = meant_words({"why": "the fee is waived", "entities": ["Housing"], "key_items": ["HSF100"],
                         "ui_steps": [{"label": "Pay on Credit"}]})
        self.assertIn("housing", m)
        self.assertIn("credit", m)
        self.assertNotIn("situation", m)

    def test_no_meaning_means_no_filter(self):
        self.assertIsNone(meant_words(None))
        self.assertIsNone(meant_words({}))


class ReadableCompositionTests(unittest.TestCase):
    def test_the_floor_is_measured_against_the_design_size(self):
        # A 1000 px graphic at 0.54 of the frame shows at 58% of its design: refused. A 600 px one at 0.54 shows at 97%.
        self.assertLess(0.54 * 1080 / 1000, C.MIN_DESIGN_SIZE)
        self.assertGreater(0.54 * 1080 / 600, C.MIN_DESIGN_SIZE)


class EyeLineTests(unittest.TestCase):
    def test_a_new_recording_is_a_scene_change_not_a_jump(self):
        from reels.qa.story import check_eye_jump

        segs = [{"start": 0, "end": 2, "source": "a.mp4", "crop": {"eye_y": 0.35}},
                {"start": 0, "end": 2, "source": "b.mp4", "crop": {"eye_y": 0.43}}]
        self.assertEqual(check_eye_jump({"segments": segs})[0].level, "pass")
        segs[1]["source"] = "a.mp4"
        self.assertEqual(check_eye_jump({"segments": segs})[0].level, "warn")


class FlowDiagramTests(unittest.TestCase):
    def test_nodes_keep_air_at_the_canvas_edges(self):
        import re

        from reels.render.beats_html import flow_diagram

        for n in (2, 3, 4):
            out = flow_diagram({"nodes": [{"label": f"N{k}"} for k in range(n)]}, lambda w, d: d, 3.0, {})
            xs = [int(x) for x in re.findall(r'class="node card n\d+" style="left:(\d+)px', out["BODY_HTML"])]
            w = {2: 340, 3: 270, 4: 206}[n]
            self.assertGreaterEqual(min(xs), 20)
            self.assertLessEqual(max(xs) + w, 980)


class RetentionTests(unittest.TestCase):
    def test_an_action_inside_a_graphic_is_a_visual_change(self):
        from reels.qa.checks import visual_changes

        info = {"segments": [{"source": "a", "start": 0, "end": 8, "zoom": 1.0, "crop": {}}],
                "inserts": [{"start": 1.0, "end": 7.5, "actions": [[4.0, "type"], [9.0, "tap"]]}]}
        self.assertEqual(visual_changes(info), [0.0, 1.0, 4.0, 7.5, 8.0])


class DockTests(unittest.TestCase):
    def test_docked_captions_sit_above_the_ui_panel(self):
        # Draft 8: the panel grew upward to 470 px and the docked caption at 430 sat on its title bar.
        from reels.plan.inserts import template_dock_y
        from reels.render.devices_html import PANEL_TOP

        self.assertLessEqual(template_dock_y("ui-steps") + 100, PANEL_TOP)


if __name__ == "__main__":
    unittest.main()
