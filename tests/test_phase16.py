"""Phase 16: new primitives, asset library, visual plan, pre-compose validator."""
import csv
import json
import tempfile
import unittest
from pathlib import Path

from reels.asr.base import Word
from reels.plan import assets as A
from reels.plan import story as S
from reels.plan import visuals as V
from reels.plan.schema import Resolved
from reels.render import beats_html
from reels.render.devices_html import BUILDERS, make_resolver
from reels.render.primitives_html import PRIMITIVE_BUILDERS, SIZES

TOKENS = {"THEME_ACCENT": "#FFC24A", "DEEP": "#B07A00", "WALL_LUMA": "0.3"}
OFF = {"w_0001": 0.4, "w_0002": 1.0, "w_0003": 1.6}
REPO = Path(__file__).resolve().parents[1]


def build(name, data, total=3.0):
    return BUILDERS[name](data, make_resolver(OFF, total), total, TOKENS)


class PrimitiveTests(unittest.TestCase):
    def test_every_new_primitive_has_template_and_registration(self):
        for name in PRIMITIVE_BUILDERS:
            self.assertIn(name, BUILDERS)
            meta = json.loads((REPO / "hyperframes" / "templates" / name / "template.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["builder"], name)
            self.assertEqual(meta["size"], SIZES[name])
            self.assertTrue((REPO / "hyperframes" / "templates" / name / "index.html").exists())
        for key, tpl in {"notification": "notification", "annotation": "annotation", "timeline": "timeline", "chart_story": "chart-story",
                         "before_after_wipe": "before-after", "definition_card": "definition-card"}.items():
            self.assertEqual(beats_html.PRIMITIVES[key], tpl)

    def test_word_timed_moves(self):
        css = build("timeline", {"items": [{"label": "A", "at": "w_0001"}, {"label": "B", "at": "w_0002"},
                                            {"label": "C", "at": "w_0003"}]})["DEVICE_CSS"]
        self.assertIn("1.00s", css)
        self.assertIn("1.60s", css)

    def test_inputs_are_validated(self):
        bad = [("annotation", {"shape": "star"}), ("timeline", {"items": [{"label": "x"}]}),
               ("chart-story", {"items": [{"label": "a", "value": "x"}, {"label": "b", "value": 2}]}),
               ("chart-story", {"items": [{"label": "a", "value": 0}, {"label": "b", "value": 0}]}),
               ("chart-story", {"items": [{"label": "a", "value": 1}, {"label": "b", "value": 2}], "kind": "pie"}),
               ("notification", {"title": "x"}), ("notification", {"title": "x", "body": "y" * 90}),
               ("before-after", {"before": {"text": "x"}}), ("definition-card", {"term": "x"}),
               ("definition-card", {"term": "x", "meaning": "y" * 120})]
        for name, data in bad:
            with self.assertRaises(ValueError, msg=name):
                build(name, data)

    def test_line_chart_and_telugu_text(self):
        d = build("chart-story", {"kind": "line", "items": [{"label": "జన", "value": 3}, {"label": "ఫిబ్", "value": 9},
                                                              {"label": "మార్చి", "value": 20}]})
        self.assertIn("Noto Sans Telugu", d["BODY_HTML"])
        self.assertIn("path", d["BODY_HTML"])
        self.assertIn("Noto Sans Telugu", build("definition-card", {"term": "ఫీజు", "meaning": "రుసుము"})["BODY_HTML"])

    def test_notification_is_timed_and_themed(self):
        d = build("notification", {"title": "Rs 50 credited", "body": "Cashback added", "app": "Wallet", "icon": "rupee", "at": "w_0002"})
        self.assertIn("1.00s", d["DEVICE_CSS"])
        self.assertIn("Wallet", d["BODY_HTML"])
        self.assertIn("#FFC24A", d["DEVICE_CSS"])                      # the accent comes from the footage's theme tokens

    def test_html_is_escaped(self):
        self.assertNotIn("<script>", build("annotation", {"label": "<script>x</script>"})["BODY_HTML"])


class AssetTests(unittest.TestCase):
    def lib(self, files, shared=True):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        root = Path(d.name)
        for name, meta in files.items():
            (root / name).write_bytes(b"x")
            if meta is not None:
                (root / name).with_suffix(".json").write_text(json.dumps(meta), encoding="utf-8")
        return root

    def load(self, root, dur=10.0, scope="shared"):
        return A._scan(root, scope, A._licensed_files(root) if scope == "shared" else None, lambda f: (dur, (1080, 1920)))

    def test_problems_are_named(self):
        root = self.lib({"a.mp4": None, "b.mp4": {"kind": "gif", "tags": [], "licence": ""}})
        a, b = self.load(root)
        self.assertTrue(any("sidecar" in p for p in a.problems))
        self.assertTrue(any("kind" in p for p in b.problems) and any("tags" in p for p in b.problems)
                        and any("licence" in p for p in b.problems))

    def test_shared_needs_a_licence_row_and_not_own(self):
        root = self.lib({"c.mp4": {"kind": "broll", "tags": ["city"], "licence": "CC0-1.0"},
                         "d.mp4": {"kind": "broll", "tags": ["city"], "licence": "own"}})
        c, d = self.load(root)
        self.assertTrue(any("LICENSES" in p for p in c.problems))
        with (root / "LICENSES.csv").open("w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([["file", "source_url", "licence"], ["c.mp4", "x", "CC0-1.0"]])
        c, d = self.load(root)
        self.assertEqual(c.problems, [])
        self.assertTrue(any("real licence" in p for p in d.problems))

    def test_project_assets_may_be_own(self):
        root = self.lib({"rec.mp4": {"kind": "screen_recording", "tags": ["settings"], "licence": "own"}})
        (a,) = self.load(root, scope="project")
        self.assertEqual(a.problems, [])

    def test_match_by_tags_and_duration(self):
        root = self.lib({"s.mp4": {"kind": "screen_recording", "tags": ["settings", "wifi"], "licence": "own"},
                         "t.mp4": {"kind": "screen_recording", "tags": ["settings"], "licence": "own"}})
        (a, b) = self.load(root, dur=5.0, scope="project")
        self.assertEqual([h[0].id for h in A.match([a, b], {"settings", "wifi"})][0], a.id)
        self.assertEqual(A.match([a], {"settings"}, need_s=8.0), [])          # too short for the idea
        self.assertEqual(A.match([a], {"unrelated"}), [])
        self.assertEqual(A.match([a], {"settings"}, kinds=("broll",)), [])

    def test_the_repo_library_is_clean(self):
        self.assertEqual([p for a in A.load() for p in a.problems], [])


def words(spec):
    return [Word(f"w_{i + 1:04d}", t, a, b, 0.9, "s_001", "a.mp4") for i, (t, a, b) in enumerate(spec)]


def narrate(sentences, step=0.5, gap=0.5):
    out, t = [], 0.0
    for sent in sentences:
        for tok in sent.split():
            out.append((tok, round(t, 2), round(t + step - 0.05, 2)))
            t += step
        t += gap
    return words(out)


SENT = ["this trick saves you money", "first open the app then tap settings and select wifi",
        "you pay zero fee instead of the old fee", "the fee dropped from 40 percent to 10 percent",
        "now enter the code and press submit", "then click download in the store app", "share this with a friend"]


class VisualPlanTests(unittest.TestCase):
    def setUp(self):
        self.w = narrate(SENT)
        self.segs = [Resolved("a", "a.mp4", self.w[0].start, self.w[-1].end, 1.0, None, [x.id for x in self.w], "", "", 0)]
        self.story = S.draft(self.w, self.segs)

    def plan(self, assets=None):
        return V.plan(self.w, self.segs, {}, (), self.story, assets)

    def test_hook_and_cta_stay_on_the_face(self):
        doc = self.plan()
        self.assertEqual(doc["items"][0]["choice"]["type"], "face")
        self.assertIn(doc["items"][-1]["choice"].get("name", "face"), ("face", "follow_pill", "follow_button"))   # a follow ask is pressed on its word

    def test_every_idea_is_covered_in_order(self):
        doc = self.plan()
        self.assertEqual([i["node"] for i in doc["items"]], [n["id"] for n in self.story["nodes"]])

    def test_no_primitive_twice_in_a_row_and_run_is_capped(self):
        doc = self.plan()
        names = [i["choice"].get("name") for i in doc["items"]]
        for a, b in zip(names, names[1:]):
            if a and a == b:
                self.assertEqual(len(doc["items"][names.index(b)]["chain"]), 1)    # only when nothing else fits
        run = 0
        for i in doc["items"]:
            run = run + 1 if i["choice"]["type"] != "face" and "graphic_start_s" not in i else 0
            self.assertLessEqual(run, 3)

    def test_asset_beats_primitive_and_needs_lower_stage(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p = Path(d.name) / "rec.mp4"
        p.write_bytes(b"x")
        asset = A.Asset("project:rec.mp4", p, "screen_recording", ["settings", "wifi", "app"], "own", "project", 30.0, (1080, 1920))
        doc = self.plan([asset])
        assets = [i for i in doc["items"] if i["choice"]["type"] == "asset"]
        self.assertTrue(assets)
        self.assertTrue(all(i["layout_mode"] == "lower_stage" for i in assets))
        res = V.check(doc, [asset])
        self.assertEqual(res["errors"], [])

    def test_check_catches_planted_slideshow(self):
        items = [{"node": f"n{k}", "role": "step", "intent": "process", "start": k * 6.0, "end": k * 6.0 + 6.0,
                  "choice": {"type": "primitive", "name": "ui_mockup", "template": "ui-steps", "data": {"taps": [{"at": "w_1"}]}},
                  "chain": ["ui_mockup"], "layout_mode": "full_bleed", "zoom": "1.00"} for k in range(5)]
        doc = {"items": items, "coverage": V.coverage(items)}
        res = V.check(doc)
        self.assertEqual(res["level"], "high")
        self.assertTrue(any("twice in a row" in w for w in res["warnings"]))
        self.assertTrue(any("same family" in w for w in res["warnings"]))

    def test_check_flags_bad_assets_and_full_bleed(self):
        items = [{"node": "n1", "role": "step", "intent": "process", "start": 0.0, "end": 8.0,
                  "choice": {"type": "asset", "asset": "project:gone.mp4", "kind": "broll"}, "chain": [], "layout_mode": "full_bleed"}]
        res = V.check({"items": items, "coverage": V.coverage(items)}, [])
        self.assertTrue(any("not in the library" in e for e in res["errors"]))
        self.assertTrue(any("full-bleed" in e for e in res["errors"]))
        short = A.Asset("project:s.mp4", Path("s.mp4"), "broll", ["x"], "own", "project", 3.0, (1, 1))
        items[0]["choice"]["asset"] = short.id
        res = V.check({"items": items, "coverage": V.coverage(items)}, [short])
        self.assertTrue(any("but the idea lasts" in e for e in res["errors"]))

    def test_focal_pileup_is_flagged(self):
        items = [{"node": "n1", "role": "step", "intent": "process", "start": 5.0, "end": 9.0,
                  "choice": {"type": "primitive", "name": "flow_diagram", "template": "flow-diagram", "data": {}}, "chain": ["flow_diagram"],
                  "layout_mode": "full_bleed", "zoom": "1.00"}]
        ins = [{"id": "k1", "template": "kinetic-text", "from_word": "w_0001"}]
        res = V.check({"items": items, "coverage": V.coverage(items)}, None, ins, {"w_0001": (5.2, 5.6)})
        self.assertTrue(any("pile-up" in w for w in res["warnings"]))
        res = V.check({"items": items, "coverage": V.coverage(items)}, None, ins, {"w_0001": (8.0, 8.4)})
        self.assertFalse(any("pile-up" in w for w in res["warnings"]))

    def test_key_phrase_needs_latin_and_two_words(self):
        toks = [("w_1", "never", "never"), ("w_2", "pay", "pay"), ("w_3", "extra", "extra"), ("w_4", "fees", "fees")]
        k = V._key_phrase(toks, {"emphasis": ["w_4"]})
        self.assertEqual((k["text"], k["emph"], k["at"]), ("Never pay extra fees", "fees", "w_1"))
        self.assertIsNone(V._key_phrase([("w_1", "ఫీజు", "ఫీజు"), ("w_2", "fees", "fees")], {"emphasis": ["w_2"]}))
        self.assertIsNone(V._key_phrase(toks, {"emphasis": []}))

    def test_key_phrase_preserves_proper_nouns_and_list_tails(self):
        toks = [("w_1", "google", "Google,"), ("w_2", "youtube", "YouTube,"), ("w_3", "whatsapp", "WhatsApp,"),
                ("w_4", "facebook", "Facebook,"), ("w_5", "twitter", "Twitter")]
        k = V._key_phrase(toks, {"emphasis": ["w_2", "w_4"]})
        self.assertEqual(k["text"], "Google YouTube WhatsApp Facebook Twitter")
        self.assertEqual(k["effect"], "word-stagger")
        self.assertEqual([w["at"] for w in k["words"]], ["w_1", "w_2", "w_3", "w_4", "w_5"])

    def test_notice_words_plan_a_notification(self):
        toks = [("w_1", "otp", "otp"), ("w_2", "received", "received")]
        d, conf = V.data_for("notification", [], toks, ["otp", "received"])
        self.assertEqual(d["at"], "w_1")
        self.assertTrue(conf)
        self.assertIsNone(V.data_for("notification", [], toks, ["hello"])[0])

    def test_telugu_agreement_is_not_open(self):
        from reels.plan.beats import cue_of
        self.assertEqual(cue_of("ఒప్పందం"), "agreement")      # found on demo-telugu: a treaty read as a UI demo
        self.assertEqual(cue_of("ఒప్పం"), "open")              # the ASR's spelling of "open" still works

    def test_checklist_wording_is_flagged_for_rewrite(self):
        cands = [{"primitive": "step_checklist", "score": 1, "confirm": [], "data": {"items": [{"text": "x", "at": "w_1"}]}}]
        d, conf = V.data_for("step_checklist", cands, [("w_1", "x", "x")], ["first"])
        self.assertTrue(any("rewrite" in c for c in conf))

    def test_reading_time_is_planned_and_checked(self):
        it = {"node": "n1", "role": "claim", "intent": "emphasis", "start": 0.0, "end": 1.2, "min_hold_s": 1.55,
              "choice": {"type": "primitive", "name": "kinetic_text", "template": "kinetic-text", "data": {}}, "chain": ["kinetic_text"],
              "layout_mode": "full_bleed", "zoom": "1.00"}
        res = V.check({"items": [it], "coverage": V.coverage([it])})
        self.assertTrue(any("needs 1.55 s to read" in w for w in res["warnings"]))
        it["end"] = 3.0
        self.assertFalse(any("to read" in w for w in V.check({"items": [it], "coverage": V.coverage([it])})["warnings"]))

    def test_one_tap_is_not_a_screen_demo(self):
        self.assertEqual(V.MIN_TAPS, 2)

    def test_data_is_built_for_new_primitives(self):
        cands = [{"primitive": "stat_split_card", "score": 2, "confirm": [],
                  "data": {"sides": [{"value": "40%", "label": "old", "at": "w_1"}, {"value": "10%", "label": "new", "at": "w_2"}]}}]
        d, conf = V.data_for("chart_story", cands, [("w_1", "x", "x")], [])
        self.assertEqual([i["value"] for i in d["items"]], ["40", "10"])
        self.assertTrue(conf)
        self.assertIsNone(V.data_for("timeline", [], [("w_1", "x", "x")], ["x"])[0])


STORY_SENT = ["we were living on the station for several months", "the winner was the smoked turkey this year",
              "everyone gathered around the table together", "nobody wanted to leave the evening early",
              "somebody carved the turkey perfectly", "thanks for inviting us into your home"]


class ExitCriteriaTests(unittest.TestCase):
    """Phase 16 exit: different families for a tutorial and a story; no primitive twice in a row; slideshow caught."""

    def doc(self, sentences, stress_last=False):
        w = narrate(sentences)
        segs = [Resolved("a", "a.mp4", w[0].start, w[-1].end, 1.0, None, [x.id for x in w], "", "", 0)]
        pros = None
        if stress_last:
            ends = {x.id for x, nxt in zip(w, w[1:] + [None]) if nxt is None or nxt.start - x.end > 0.4}
            pros = {"words": [{"id": x.id, "stress": x.id in ends, "rel_db": 6.0} for x in w]}
        story = S.draft(w, segs, prosody=pros)
        return V.plan(w, segs, {}, (), story), w, segs

    def test_tutorial_and_story_get_different_families(self):
        tut, _, _ = self.doc(SENT)
        nar, _, _ = self.doc(STORY_SENT, stress_last=True)
        ft, fn = set(tut["coverage"]["family_names"]), set(nar["coverage"]["family_names"])
        self.assertTrue(ft & {"ui_mockup", "code_or_search_pill", "flow_diagram", "comparison_strike", "stat_split_card"})
        self.assertFalse(fn & {"ui_mockup", "code_or_search_pill", "flow_diagram"})
        self.assertNotEqual(ft, fn)

    def test_no_primitive_twice_in_a_row_ever(self):
        for sents in (SENT, STORY_SENT, SENT * 2):
            doc, _, _ = self.doc(sents, stress_last=True)
            names = [V._name(i) for i in doc["items"]]
            self.assertFalse(any(a and a == b for a, b in zip(names, names[1:])), names)
            self.assertFalse(any("twice in a row" in w for w in V.check(doc)["warnings"]))

    def test_repeat_without_alternative_goes_back_to_the_face(self):
        mk = lambda k: {"node": f"n{k}", "role": "step", "intent": "lookup", "start": k * 4.0, "end": k * 4.0 + 4.0, "score": 1.0 + k,
                        "choice": {"type": "primitive", "name": "code_or_search_pill", "template": "search-pill", "data": {}},
                        "chain": ["code_or_search_pill"], "layout_mode": "full_bleed", "_data": {}, "_conf": {}}
        items = [mk(1), mk(2)]
        V._restrain(items, 30.0)
        self.assertEqual([i["choice"]["type"] for i in items], ["primitive", "face"])
        self.assertIn("repeat", items[1]["reason"])

    def test_planted_slideshow_is_caught_from_a_real_plan(self):
        doc, _, _ = self.doc(SENT * 2)
        for it in doc["items"]:                      # plant it: one family, long holds, nothing else
            it["choice"] = {"type": "primitive", "name": "ui_mockup", "template": "ui-steps", "data": {}}
            it["end"] = it["start"] + 8.0
        doc["coverage"] = V.coverage(doc["items"])
        res = V.check(doc)
        self.assertEqual(res["level"], "high")

    def test_count_up_from_one_number(self):
        toks = [("w_1", "save", "save"), ("w_2", "50", "50"), ("w_3", "rupees", "rupees"), ("w_4", "today", "today")]
        d, conf = V.data_for("count_up", [], toks, [])
        self.assertEqual((d["effect"], d["to"], d["at"], d["label"]), ("number-count-up", 50, "w_2", "rupees today"))
        self.assertEqual(conf, [])
        d, conf = V.data_for("count_up", [], [("w_1", "40%", "x")], [])
        self.assertEqual((d["to"], d["suffix"]), (40, "%"))
        self.assertTrue(conf)                                              # no label: ask what it measures
        self.assertIsNone(V.data_for("count_up", [], [("w_1", "10", ""), ("w_2", "20", "")], [])[0])   # two numbers: split card
        built = BUILDERS["kinetic-text"](d, make_resolver({"w_1": 0.4}, 3.0), 3.0, TOKENS)
        self.assertIn("kt-count", built["DEVICE_CSS"])

    def test_a_spoken_alert_plans_a_notification(self):
        doc, _, _ = self.doc(["this trick saves you money", "you will get an otp alert on your phone shortly", "share this with a friend"])
        self.assertIn("notification", doc["coverage"]["family_names"])

    def test_one_number_clip_plans_a_count_up(self):
        doc, _, _ = self.doc(["this trick saves you money", "you get 50 off today", "share this with a friend"])
        self.assertIn("count_up", doc["coverage"]["family_names"])

    def test_edge_cases(self):
        empty = V.plan([], [], {}, (), {"nodes": []})
        self.assertEqual((empty["count"], empty["items"]), (0, []))
        self.assertEqual(V.check(empty)["errors"], [])
        one, _, _ = self.doc(["hello there"])
        self.assertEqual(one["items"][0]["choice"]["type"], "face")
        self.assertEqual(V.check(one)["level"], "low")
        self.assertEqual(V._ats({"a": [{"at": "w_1"}, {"b": {"at": "w_2"}}]}), ["w_1", "w_2"])


class FocalFromPlanTests(unittest.TestCase):
    def seg(self, k, dur, zoom, transition="ease"):
        return Resolved(f"s{k}", "a.mp4", 0.0, dur, zoom, None, [], "", "", int(dur * 30), None, False, transition)

    def doc(self, start):
        it = {"node": "n1", "role": "step", "intent": "process", "start": start, "end": start + 4.0,
              "choice": {"type": "primitive", "name": "flow_diagram", "template": "flow-diagram", "data": {"at": "w_1", "b": {"at": "w_2"}}},
              "chain": ["flow_diagram"], "layout_mode": "full_bleed", "zoom": "1.00"}
        return {"items": [it], "coverage": V.coverage([it])}

    def test_real_punch_in_collides_with_a_graphic(self):
        segs = [self.seg(0, 5.0, 1.0), self.seg(1, 5.0, 1.2)]            # a clean punch-in at 5.0 s
        res = V.check(self.doc(5.1), None, None, {}, segs, [])
        self.assertTrue(any("punch and graphic" in w or "graphic and punch" in w for w in res["warnings"]))
        res = V.check(self.doc(7.0), None, None, {}, segs, [])
        self.assertFalse(any("pile-up" in w for w in res["warnings"]))

    def test_slow_push_and_flash_are_not_punches(self):
        segs = [self.seg(0, 5.0, 1.0), self.seg(1, 5.0, 1.10), self.seg(2, 5.0, 1.3, "flash")]
        kinds = [e["kind"] for e in V.focal_events([], None, None, segs, [])]
        self.assertEqual(kinds, [])

    def test_caption_pop_collides_with_a_graphic(self):
        res = V.check(self.doc(5.0), None, None, {"w_9": (5.2, 5.5)}, None, ["w_9"])
        self.assertTrue(any("caption_pop" in w for w in res["warnings"]))
        res = V.check(self.doc(5.0), None, None, {"w_9": (5.2, 5.5)}, None, ["w_missing"])
        self.assertFalse(any("pile-up" in w for w in res["warnings"]))


class PlannerAvoidsFocalConflictsTests(unittest.TestCase):
    """The planner works around the plan's punch-ins, caption pops and kinetic titles instead of reporting them later."""

    def setUp(self):
        self.w = narrate(["this trick saves you money", "first open the app then tap settings and select wifi", "share this with a friend"])
        self.segs = [Resolved("a", "a.mp4", self.w[0].start, self.w[-1].end, 1.0, None, [x.id for x in self.w], "", "", 0)]
        self.story = S.draft(self.w, self.segs)
        from reels.plan.inserts import output_times
        self.times = output_times(self.segs, self.w)

    def graphic(self, **kw):
        doc = V.plan(self.w, self.segs, {}, (), self.story, **kw)
        return doc, next(i for i in doc["items"] if i["choice"]["type"] != "face")

    def punch_at(self, t):
        """A plan whose second segment punches in at output time t (zoom 1.2)."""
        a, b = self.segs[0], self.segs[0]
        n = max(1, int(t * 2))
        ids = [x.id for x in self.w]
        s1 = Resolved("p1", "a.mp4", 0.0, t, 1.0, None, ids[:n], "", "", int(t * 30))
        s2 = Resolved("p2", "a.mp4", t, t + 20, 1.2, None, ids[n:], "", "", 600)
        return [s1, s2]

    def test_clean_plan_is_untouched(self):
        doc, g = self.graphic()
        self.assertNotIn("graphic_from_word", g)
        self.assertNotIn("entry moved", g["reason"])

    def test_entry_moves_off_a_punch_in(self):
        _, base = self.graphic()
        t_punch = base["start"] + base.get("graphic_start_s", 0.0) + 0.1
        segs = self.punch_at(t_punch)
        doc = V.plan(self.w, segs, {}, (), self.story)
        g = next(i for i in doc["items"] if i["node"] == base["node"])
        self.assertIn("entry moved", g["reason"])
        self.assertTrue(g["graphic_from_word"])
        t_new = g["start"] + g["graphic_start_s"]
        self.assertGreaterEqual(abs(t_new - t_punch), V.FOCAL_WINDOW_S)
        res = V.check(doc, None, None, self.times, segs, [])
        self.assertFalse([w for w in res["warnings"] if "pile-up" in w])

    def test_kinetic_title_is_avoided_but_a_caption_pop_gives_way(self):
        _, base = self.graphic()
        t0 = base["start"] + base.get("graphic_start_s", 0.0)
        wid = next(w.id for w in self.w if abs(self.times[w.id][0] - t0) < 0.1)
        doc, g = self.graphic(emphasis=[wid])
        self.assertNotIn("caption pop", g["reason"])         # the picture keeps its entry
        kept, dropped = V.yield_emphasis(doc, [wid], self.times)
        self.assertEqual((kept, dropped), ([], [wid]))      # the caption colour stands down instead
        doc, g = self.graphic(plan_inserts=[{"id": "k", "template": "kinetic-text", "from_word": wid}])
        self.assertIn("kinetic", g["reason"])

    def test_caption_pops_never_send_an_idea_back_to_the_face(self):
        _, base = self.graphic()
        # a pop on every word of the idea: before, the picture was dropped (two-tutorials lost its Play Store pill)
        ids = [w.id for w in self.w if base["from_word"] <= w.id <= base["to_word"]]
        doc = V.plan(self.w, self.segs, {}, (), self.story, emphasis=ids)
        node = next(i for i in doc["items"] if i["node"] == base["node"])
        self.assertNotEqual(node["choice"]["type"], "face")

    def test_no_room_after_a_kinetic_title_sends_the_idea_back_to_the_face(self):
        _, base = self.graphic()
        ids = [w.id for w in self.w if base["from_word"] <= w.id <= base["to_word"]]
        kin = [{"id": f"k{n}", "template": "kinetic-text", "from_word": wid} for n, wid in enumerate(ids)]
        doc = V.plan(self.w, self.segs, {}, (), self.story, plan_inserts=kin)
        node = next(i for i in doc["items"] if i["node"] == base["node"])
        self.assertEqual(node["choice"]["type"], "face")
        self.assertIn("already holds the eye", node["reason"])
        self.assertNotIn("graphic carries", node["zoom"])

    def test_moved_graphic_never_references_earlier_words(self):
        data = {"nodes": [{"at": "w_0001"}, {"at": "w_0005"}, {"at": "w_0009"}], "deep": {"at": "w_0002"}}
        out = V._clamp_ats(data, "w_0004")
        self.assertEqual([n["at"] for n in out["nodes"]], ["w_0004", "w_0005", "w_0009"])
        self.assertEqual(out["deep"]["at"], "w_0004")
        self.assertEqual(data["nodes"][0]["at"], "w_0001")                  # the input is not mutated

    def test_check_in_graphics_start_on_a_word(self):
        w = narrate(SENT * 2)
        segs = [Resolved("a", "a.mp4", w[0].start, w[-1].end, 1.0, None, [x.id for x in w], "", "", 0)]
        doc = V.plan(w, segs, {}, (), S.draft(w, segs))
        for i in doc["items"]:
            if i.get("graphic_start_s") and i["choice"]["type"] != "face":
                self.assertTrue(i.get("graphic_from_word"))


class RealMediaAssetTests(unittest.TestCase):
    def test_measured_duration_and_unreadable_file(self):
        import subprocess
        from reels.ff import tool
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            mp4 = root / "rec.mp4"
            subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=160x90:d=2:r=10", "-f", "lavfi", "-i", "anullsrc=d=2", "-shortest", "-pix_fmt", "yuv420p", str(mp4)], check=True)
            mp4.with_suffix(".json").write_text(json.dumps({"kind": "screen_recording", "tags": ["settings"], "licence": "own"}), encoding="utf-8")
            (root / "broken.mp4").write_bytes(b"not a video")
            (root / "broken.json").write_text(json.dumps({"kind": "broll", "tags": ["x"], "licence": "own"}), encoding="utf-8")
            a, b = A._scan(root, "project", None, A._measure)
            bad, good = (a, b) if a.path.name == "broken.mp4" else (b, a)
            self.assertAlmostEqual(good.duration_s, 2.0, places=0)
            self.assertEqual(good.size, (160, 90))
            self.assertEqual(good.problems, [])
            self.assertTrue(any("ffprobe" in p for p in bad.problems))


class LockLineEndingTests(unittest.TestCase):
    def test_crlf_checkout_is_not_a_changed_asset(self):
        from reels.lockfile import _read_stable, _sha
        with tempfile.TemporaryDirectory() as d:
            a, b, c = Path(d) / "a.json", Path(d) / "b.json", Path(d) / "c.wav"
            a.write_bytes(b'{"x":\n1}\n')
            b.write_bytes(b'{"x":\r\n1}\r\n')
            c.write_bytes(b"RIFF\r\n")
            self.assertEqual(_sha(a), _sha(b))
            self.assertEqual(len(_read_stable(a)), len(_read_stable(b)))
            self.assertEqual(_read_stable(c), b"RIFF\r\n")                 # binary files are never touched


if __name__ == "__main__":
    unittest.main()
