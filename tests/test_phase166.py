"""Phase 16.6: creative auto-discovery: needs from content, capability registry, autofill, gaps, overrides, apply."""
import unittest

from reels.plan import autofill as AF
from reels.plan import capabilities as C
from reels.plan import needs as N
from reels.plan import sources as SRC
from reels.plan import visuals as V
from reels.plan import visuals_apply as VA
from reels.plan.schema import Resolved
from reels.render import beats_html as B

from tests.test_phase16 import narrate


def setup(sentences, nodes_roles=None, prosody=None, picks=None, step=0.5, gap=0.5):
    w = narrate(sentences, step=step, gap=gap)
    segs = [Resolved("a", "a.mp4", w[0].start, w[-1].end, 1.0, None, [x.id for x in w], "", "", 0)]
    from reels.plan import story as S
    story = S.draft(w, segs, None, (), prosody)
    if nodes_roles:
        for n, r in zip(story["nodes"], nodes_roles):
            n["role"] = r
    return w, segs, story, V.plan(w, segs, {}, (), story, prosody=prosody, picks=picks)


class RegistryTests(unittest.TestCase):
    def test_registry_matches_the_drawn_primitives(self):
        self.assertEqual(C.check_registry(B.PRIMITIVES), [])

    def test_a_need_maps_only_to_listed_capabilities(self):
        self.assertIn("count_up", C.serving("quantity"))
        self.assertEqual(C.serving("no_such_need"), [])
        self.assertTrue(C.serves("waveform", "sound"))


class NeedsTests(unittest.TestCase):
    def doc(self, sentence_count=3):
        # A long face-only idea: nothing in it matches any vocabulary, yet the viewer's attention needs a reset.
        long_idea = " ".join(["alpha beta gamma delta"] * 5)
        return setup(["hook line here for you now", long_idea, "closing line goes here"], step=0.5, gap=1.0)

    def test_long_face_stretch_needs_a_reset_without_any_cue_word(self):
        w, segs, story, doc = self.doc()
        kinds = {n["kind"] for n in doc["needs"]["n02"]}
        self.assertIn("attention_reset", kinds)

    def test_numbers_and_state_words_are_needs_too(self):
        _, _, _, doc = setup(["hook line here for you now", "turn off wifi and save 40 percent battery today", "end"])
        kinds = {n["kind"] for n in doc["needs"]["n02"]}
        self.assertTrue({"quantity", "state_change"} <= kinds, kinds)


class AutofillTests(unittest.TestCase):
    toks = [("w_1", "first", "first"), ("w_2", "apply", "apply"), ("w_3", "online", "online"), ("w_4", "then", "then"),
            ("w_5", "verify", "verify"), ("w_6", "documents", "documents")]

    def test_timeline_labels_come_from_the_words_after_each_step(self):
        d, notes, open_q = AF.complete("timeline", {"items": [{"label": "?", "when": "First", "at": "w_1"}, {"label": "?", "when": "Then", "at": "w_4"}]}, self.toks)
        self.assertEqual([i["label"] for i in d["items"]], ["Apply online", "Verify documents"])
        self.assertEqual(open_q, [])
        self.assertEqual(len(notes), 2)

    def test_what_the_words_cannot_answer_stays_a_question(self):
        d, notes, open_q = AF.complete("timeline", {"items": [{"label": "?", "when": "Then", "at": "w_6"}]}, self.toks)
        self.assertTrue(open_q)

    def test_notification_text_comes_from_the_speech(self):
        d, notes, _ = AF.complete("notification", {"title": "?", "body": "?", "app": "?", "at": "w_2"}, self.toks)
        self.assertTrue(d["body"].startswith("Online"))
        self.assertEqual(d["app"], "")

    def test_ui_rows_come_from_the_tapped_words(self):
        d, notes, open_q = AF.complete("ui_mockup", {"rows": ["?"], "taps": [{"row": "?", "at": "w_2"}, {"row": "?", "at": "w_5"}]}, self.toks)
        self.assertEqual(open_q, [])
        self.assertEqual(len(d["rows"]), 2)


class DiscoveryTests(unittest.TestCase):
    def test_a_stressed_face_idea_gets_a_key_phrase_without_naming_a_template(self):
        sents = ["hook line here for you now", "this simple trick changes everything about editing", "more words here and there now",
                 "another idea about nothing much at all", "closing line goes here"]
        w = narrate(sents, step=0.6, gap=1.4)
        pros = {"words": [{"id": x.id, "rel_db": 7.0 if x.text in ("changes", "everything") else 0.0, "stress": x.text in ("changes", "everything")} for x in w]}
        _, _, _, doc = setup(sents, nodes_roles=["hook", "step", "claim", "claim", "cta"], prosody=pros, step=0.6, gap=1.4)
        it = next(i for i in doc["items"] if i["node"] == "n02")
        self.assertEqual(it["choice"].get("name"), "kinetic_text", it["reason"])
        self.assertEqual(it["discovered"]["need"], "energy_peak")

    def test_a_crowded_neighbourhood_records_a_gap_instead_of_adding_a_picture(self):
        items = [{"node": "n1", "role": "step", "start": 0, "end": 3, "choice": {"type": "primitive", "name": "timeline"}},
                 {"node": "n2", "role": "step", "start": 3, "end": 6, "choice": {"type": "face"}},
                 {"node": "n3", "role": "step", "start": 6, "end": 9, "choice": {"type": "primitive", "name": "ui_mockup"}}]
        toks = {"n2": [("w_1", "simple", "simple"), ("w_2", "trick", "trick")]}
        needs = {"n2": [{"kind": "energy_peak", "strength": 0.8, "evidence": "x"}]}
        gaps = []
        V._discover(items, needs, toks, {}, {"w_1": {"stress": True, "rel_db": 5}}, set(), gaps, [], [], room=3)
        self.assertEqual(items[1]["choice"]["type"], "face")
        self.assertTrue(gaps and gaps[0]["need"] == "energy_peak")

    def test_gap_ladder_lists_the_web_as_a_request_never_a_download(self):
        lad = SRC.ladder({"need": "illustration", "spec": None}, ["kitchen", "turkey", "cooking", "the"], [])
        self.assertEqual(lad["web"]["status"], "needs_approval")
        self.assertIn("kitchen", lad["web"]["queries"])
        self.assertEqual(lad["generate"]["status"], "proposal")


class OverrideTests(unittest.TestCase):
    sents = ["hook line here for you now", "turn off wifi and bluetooth to save battery now", "end line goes right here"]

    def test_use_face_overrides_an_automatic_picture(self):
        _, _, _, auto = setup(self.sents)
        node = next(i["node"] for i in auto["items"] if i["choice"].get("name") == "state_toggles")
        _, _, _, doc = setup(self.sents, picks={node: {"use": "face"}})
        it = next(i for i in doc["items"] if i["node"] == node)
        self.assertEqual(it["choice"]["type"], "face")
        self.assertTrue(it["manual"])

    def test_use_a_named_primitive_with_your_own_data(self):
        _, _, _, doc = setup(self.sents, picks={"n02": {"use": "definition_card", "data": {"term": "Wi-Fi", "meaning": "wireless internet"}}})
        it = next(i for i in doc["items"] if i["node"] == "n02")
        self.assertEqual((it["choice"]["name"], it["choice"]["data"]["term"]), ("definition_card", "Wi-Fi"))

    def test_avoid_removes_a_picture_family(self):
        _, _, _, doc = setup(self.sents, picks={"avoid": ["state_toggles"]})
        self.assertFalse(any(i["choice"].get("name") == "state_toggles" for i in doc["items"]))


class ApplyTests(unittest.TestCase):
    doc = {"items": [{"node": "n02", "from_word": "w_0010", "to_word": "w_0020", "reason": "r", "choice": {"type": "primitive", "name": "waveform",
                      "template": "waveform", "data": {"levels": [0.1] * 8}}},
                     {"node": "n03", "from_word": "w_0030", "to_word": "w_0040", "reason": "r", "choice": {"type": "face"}}],
           "persistent": [], "captions": {"captions": {"emphasis": ["w_0011"], "highlight": "keywords"}}}

    def test_manual_inserts_survive_and_win_overlaps(self):
        plan = {"inserts": [{"id": "mine", "template": "kinetic-text", "from_word": "w_0012", "to_word": "w_0018"}]}
        out, rep = VA.apply(plan, self.doc)
        self.assertEqual([i["id"] for i in out["inserts"]], ["mine"])
        self.assertEqual(rep["skipped"], [("n02-waveform", "mine")])

    def test_auto_entries_are_replaced_on_rerun_and_marked(self):
        out, _ = VA.apply({"inserts": []}, self.doc)
        self.assertEqual(out["inserts"][0]["source"], "auto")
        out2, rep = VA.apply(out, self.doc)
        self.assertEqual(len(out2["inserts"]), 1)
        self.assertEqual(rep["added"], ["n02-waveform"])

    def test_hand_written_caption_emphasis_is_kept(self):
        out, rep = VA.apply({"captions": {"emphasis": ["w_0001"]}, "inserts": []}, self.doc)
        self.assertEqual(out["captions"]["emphasis"], ["w_0001"])
        self.assertIn("kept", rep["captions"])


if __name__ == "__main__":
    unittest.main()
