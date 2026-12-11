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
        for key, tpl in {"annotation": "annotation", "timeline": "timeline", "chart_story": "chart-story",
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
        self.assertEqual(doc["items"][-1]["choice"]["type"], "face")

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

    def test_one_tap_is_not_a_screen_demo(self):
        self.assertEqual(V.MIN_TAPS, 2)

    def test_data_is_built_for_new_primitives(self):
        cands = [{"primitive": "stat_split_card", "score": 2, "confirm": [],
                  "data": {"sides": [{"value": "40%", "label": "old", "at": "w_1"}, {"value": "10%", "label": "new", "at": "w_2"}]}}]
        d, conf = V.data_for("chart_story", cands, [("w_1", "x", "x")], [])
        self.assertEqual([i["value"] for i in d["items"]], ["40", "10"])
        self.assertTrue(conf)
        self.assertIsNone(V.data_for("timeline", [], [("w_1", "x", "x")], ["x"])[0])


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
