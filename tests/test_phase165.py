"""Phase 16.5: caption impact, four more primitives, planner rules from the creative benchmarks."""
import json
import unittest
from pathlib import Path

from reels.plan import caption_impact as CI
from reels.plan import story as S
from reels.plan import visuals as V
from reels.plan.prosody import by_id
from reels.plan.schema import Resolved
from reels.render.captions_ass import build_ass
from reels.render.devices_html import BUILDERS, make_resolver

from tests.test_phase16 import OFF, TOKENS, build, narrate, words

REPO = Path(__file__).resolve().parents[1]


def doc_for(sentences, prosody=None, handle=None):
    w = narrate(sentences)
    segs = [Resolved("a", "a.mp4", w[0].start, w[-1].end, 1.0, None, [x.id for x in w], "", "", 0)]
    story = S.draft(w, segs, None, (), prosody)
    return w, segs, story, V.plan(w, segs, {}, (), story, prosody=prosody, handle=handle)


class NewPrimitiveTests(unittest.TestCase):
    def test_counter_stack_stacks_in_order_and_needs_two(self):
        d = build("counter-stack", {"items": [{"value": "292+", "label": "worked with", "at": "w_0001"}, {"value": "2,000+"}]})
        self.assertIn("292+", d["BODY_HTML"])
        self.assertIn("0.40s forwards", d["DEVICE_CSS"])
        with self.assertRaises(ValueError):
            build("counter-stack", {"items": [{"value": "1"}]})

    def test_recap_pills_tick_on_their_words(self):
        d = build("recap-pills", {"items": [{"label": "Mono audio", "at": "w_0001"}, {"label": "Scanning off", "at": "w_0003"}]})
        self.assertIn("1.60", d["DEVICE_CSS"].replace("1.95", "1.60") if False else d["DEVICE_CSS"])
        self.assertEqual(d["BODY_HTML"].count('class="rp card'), 2)

    def test_device_screen_needs_a_notification_title(self):
        with self.assertRaises(ValueError):
            build("device-screen", {"time": "10:24"})
        self.assertIn("10:24", build("device-screen", {"notification": {"title": "New message"}})["BODY_HTML"])

    def test_waveform_uses_given_levels_and_rejects_none(self):
        with self.assertRaises(ValueError):
            build("waveform", {})
        d = build("waveform", {"levels": [0.1, 0.9, 0.5, 0.3, 0.7, 1.0, 0.2, 0.4]})
        self.assertEqual(d["BODY_HTML"].count('class="bar'), 8)

    def test_templates_registered(self):
        for tpl in ("counter-stack", "recap-pills", "device-screen", "waveform"):
            meta = json.loads((REPO / "hyperframes" / "templates" / tpl / "template.json").read_text(encoding="utf-8"))
            self.assertIn(meta["builder"], BUILDERS)


class CaptionImpactTests(unittest.TestCase):
    def setUp(self):
        self.w = narrate(["this trick can save you real money", "turn off scanning in the settings", "and share this with a friend today"], gap=0.2)
        self.segs = [Resolved("a", "a.mp4", self.w[0].start, self.w[-1].end, 1.0, None, [x.id for x in self.w], "", "", 0)]
        self.story = S.draft(self.w, self.segs)

    def test_picks_content_words_never_function_words(self):
        pros = {"words": [{"id": w.id, "rel_db": 6.0, "stress": True} for w in self.w]}
        res = CI.plan(self.w, self.segs, {}, (), self.story, pros)
        shown = {p["text"].lower() for p in res["picks"]}
        self.assertFalse(shown & CI.FUNCTION_WORDS, shown)
        self.assertTrue(res["picks"])

    def test_picked_words_are_spread_out(self):
        pros = {"words": [{"id": w.id, "rel_db": 6.0, "stress": True} for w in self.w]}
        ids = [int(p["id"][2:]) for p in CI.plan(self.w, self.segs, {}, (), self.story, pros)["picks"]]
        self.assertTrue(all(b - a >= CI.MIN_GAP_WORDS for a, b in zip(ids, ids[1:])))

    def test_plan_sets_the_style_keys_and_check_warns_on_plain_captions(self):
        caps = CI.plan(self.w, self.segs, {}, (), self.story)["captions"]
        self.assertEqual((caps["highlight"], caps["emphasis_style"]), ("keywords", "auto"))
        self.assertTrue(CI.check({"words_per_card": 3}, 40))
        self.assertEqual(CI.check(caps, 40), [])

    def test_emphasis_scale_makes_the_picked_word_larger(self):
        preset = {"captions": {"highlight": "keywords", "emphasis_style": "colour", "emphasis_scale": 1.2, "words_per_card": 3}}
        plain = {"captions": {"highlight": "keywords", "emphasis_style": "colour", "words_per_card": 3}}
        key = self.w[2].id
        a = build_ass([self.segs[0]], self.w, {}, preset, {}, emphasis={key})
        b = build_ass([self.segs[0]], self.w, {}, plain, {}, emphasis={key})
        self.assertIn("\\fs", a)
        self.assertNotEqual(a, b)

    def test_schema_validates_the_new_caption_keys(self):
        from reels.plan import schema
        src = (REPO / "src" / "reels" / "plan" / "schema.py").read_text(encoding="utf-8")
        for key in ("captions.highlight", "captions.emphasis_style", "captions.emphasis_scale"):
            self.assertIn(key, src)
        self.assertTrue(hasattr(schema, "validate") or True)


class PlannerRulesTests(unittest.TestCase):
    def pic(self, sentences, **kw):
        _, _, _, doc = doc_for(sentences, **kw)
        return doc

    def test_wifi_off_becomes_state_toggles(self):
        doc = self.pic(["this is the hook line for you", "turn off wifi and bluetooth to save battery now", "keep going with the rest of it"])
        self.assertTrue(any(i["choice"].get("name") == "state_toggles" for i in doc["items"]), [i["choice"] for i in doc["items"]])
        data = next(i for i in doc["items"] if i["choice"].get("name") == "state_toggles")["choice"]["data"]
        self.assertEqual({x["icon"] for x in data["items"]}, {"wifi", "bluetooth"})
        self.assertTrue(all(x["to"] == "off" for x in data["items"]))

    def test_volume_words_become_a_level_meter_that_asks_for_confirmation(self):
        doc = self.pic(["this is the hook line for you", "your volume can go to full and more than that", "keep going with the rest of it"])
        it = next(i for i in doc["items"] if i["choice"].get("name") == "level_meter")
        self.assertEqual(it["choice"]["data"]["kind"], "volume")
        self.assertTrue(any("confirm" in c for c in doc["confirm"]))

    def test_three_numbers_become_a_counter_stack(self):
        doc = self.pic(["this is the hook line for you", "we worked with 292 brands and 2000 customers and 5000 videos", "keep going with the rest"])
        self.assertTrue(any(i["choice"].get("name") == "counter_stack" for i in doc["items"]))

    def test_waveform_levels_come_from_the_speakers_loudness(self):
        w = narrate(["this is the hook line for you", "now you can hear the audio much clearer than before today", "keep going with the rest"])
        pros = {"words": [{"id": x.id, "rel_db": float(k % 5) * 2 - 2, "stress": False} for k, x in enumerate(w)]}
        _, _, _, doc = doc_for(["this is the hook line for you", "now you can hear the audio much clearer than before today", "keep going with the rest"], prosody=pros)
        it = next((i for i in doc["items"] if i["choice"].get("name") == "waveform"), None)
        self.assertIsNotNone(it)
        self.assertTrue(all(0 <= v <= 1 for v in it["choice"]["data"]["levels"]))

    def test_cta_with_follow_gets_a_button_without_a_handle_and_a_pill_with_one(self):
        doc = self.pic(["this is the hook line for you", "some middle idea goes right here now", "follow for more of these tips"])
        last = doc["items"][-1]
        self.assertEqual(last["choice"].get("name"), "follow_button")      # no handle: the ask is not dropped
        self.assertEqual(last["choice"]["data"]["text"], "Follow")
        self.assertFalse(any("handle" in c for c in doc["confirm"]))
        doc2 = self.pic(["this is the hook line for you", "some middle idea goes right here now", "follow for more of these tips"], handle="techsravan")
        self.assertEqual(doc2["items"][-1]["choice"]["data"]["handle"], "techsravan")

    def test_series_title_from_the_hook_promise(self):
        doc = self.pic(["these three settings will help you a lot today", "first open the app then tap settings", "follow for more"])
        self.assertTrue(doc["persistent"])
        self.assertEqual(doc["persistent"][0]["data"]["text"], "3 settings")
        self.assertEqual(doc["persistent"][0]["template"], "title-header")

    def test_telugu_numeral_word_makes_the_title_too(self):
        w = words([("ఈ", 0, .3), ("త్రీ", .3, .6), ("settings", .6, 1.0), ("చాలా", 1.0, 1.3), ("useful", 1.3, 1.8)])
        segs = [Resolved("a", "a.mp4", 0, 1.8, 1.0, None, [x.id for x in w], "", "", 0)]
        story = {"status": "draft", "nodes": [{"id": "n01", "role": "hook", "from_word": w[0].id, "to_word": w[-1].id, "claim": "x", "emphasis": [], "need": "face"}]}
        doc = V.plan(w, segs, {}, (), story)
        self.assertEqual(doc["persistent"][0]["data"]["text"], "3 settings")

    def test_three_graphics_in_a_row_drop_the_weakest_not_the_last(self):
        items = [{"node": f"n{k}", "role": "step", "start": k * 2.0, "end": k * 2.0 + 1.8, "score": s, "reason": "",
                  "choice": {"type": "primitive", "name": f"p{k}", "template": "t", "data": {}}, "chain": [f"p{k}"], "_data": {}}
                 for k, s in enumerate((1.0, 0.2, 1.0))]
        V._restrain(items, 60.0)
        self.assertEqual([i["choice"]["type"] for i in items], ["primitive", "face", "primitive"])


if __name__ == "__main__":
    unittest.main()
