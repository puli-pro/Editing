"""Phase 16.7: visual_need on story ideas, the five tiers, external-source requests with opt-ins and a budget."""
import tempfile
import unittest
from pathlib import Path

from reels.plan import assets as A
from reels.plan import story as S
from reels.plan import visuals as V
from reels.plan.schema import Resolved

from tests.test_phase16 import narrate

SENTS = ["this is the hook line for you", "your phone sits quietly on the desk all night long", "another point about money", "follow for more"]


def run(needs, opts=None, assets=None, sents=SENTS):
    w = narrate(sents)
    segs = [Resolved("a", "a.mp4", w[0].start, w[-1].end, 1.0, None, [x.id for x in w], "", "", 0)]
    story = S.draft(w, segs)
    for n, extra in zip(story["nodes"], needs):
        n.update(extra)
        if extra and "uncertain" not in extra:
            n.pop("uncertain", None)          # Claude reviewed the ideas it set a visual need on
    return story, V.plan(w, segs, {}, (), story, assets, opts=opts)


class StoryVisualNeedTests(unittest.TestCase):
    def valid(self, node_extra):
        w = narrate(SENTS)
        segs = [Resolved("a", "a.mp4", w[0].start, w[-1].end, 1.0, None, [x.id for x in w], "", "", 0)]
        story = S.draft(w, segs)
        story["nodes"][1].update(node_extra)
        return S.validate(story, w, segs)

    def test_draft_gives_every_idea_a_visual_need(self):
        story, _ = run([{}])
        self.assertTrue(all(n["visual_need"] in S.VISUAL_NEEDS for n in story["nodes"]))

    def test_unknown_visual_need_is_rejected(self):
        self.assertTrue(any("visual_need" in e for e in self.valid({"visual_need": "stock_stuff"})))

    def test_broll_and_diagram_need_a_reason(self):
        self.assertTrue(any("visual_why" in e for e in self.valid({"visual_need": "real_world_broll"})))
        self.assertEqual(self.valid({"visual_need": "real_world_broll", "visual_why": "a phone on a desk, battery icon draining"}), [])


class RequestTests(unittest.TestCase):
    broll = {"visual_need": "real_world_broll", "visual_why": "a phone on a desk", "broll_query": "phone battery night"}

    def test_broll_nobody_has_becomes_a_request_not_a_download(self):
        _, doc = run([{}, self.broll])
        r = doc["requests"][0]
        self.assertEqual((r["tier"], r["kind"], r["status"]), (3, "stock_media", "needs your approval"))
        self.assertEqual(r["queries"][0], "phone battery night")     # the phrase Claude wrote, searched as said
        it = next(i for i in doc["items"] if i["node"] == "n02")
        self.assertEqual((it["choice"]["type"], it["tier"]), ("face", 5))

    def test_the_brief_can_give_standing_approval(self):
        _, doc = run([{}, self.broll], opts={"allow_web_media": True})
        self.assertTrue(doc["requests"][0]["status"].startswith("allowed by brief"))

    def test_avoid_stock_removes_the_request(self):
        _, doc = run([{}, self.broll], opts={"avoid": ["stock"]})
        self.assertEqual(doc["requests"], [])

    def test_telugu_idea_without_an_english_query_is_flagged(self):
        _, doc = run([{}, {"visual_need": "real_world_broll", "visual_why": "x"}], sents=["this is the hook line for you", "మీ గది చాలా చక్కగా ఉంది అనుకుంటున్నాను రాత్రి వేళ", "another point about money", "follow for more"])
        self.assertIn("English query", doc["requests"][0]["status"])

    def test_custom_diagram_is_tier_4_and_needs_its_own_opt_in(self):
        _, doc = run([{}, {"visual_need": "custom_diagram", "visual_why": "money flowing through three pipes"}])
        self.assertEqual(doc["requests"][0]["tier"], 4)
        self.assertEqual(doc["requests"][0]["status"], "needs your approval")
        _, doc2 = run([{}, {"visual_need": "custom_diagram", "visual_why": "x"}], opts={"allow_generated_inserts": True})
        self.assertTrue(doc2["requests"][0]["status"].startswith("allowed by brief"))

    def test_external_sources_are_capped_per_minute(self):
        needs = [{}, self.broll, {**self.broll, "broll_query": "money desk"}, {}]
        _, doc = run(needs, opts={"max_external_per_60s": 1}, sents=SENTS + ["extra idea about the sky", "one more idea about trees and grass"])
        kinds = [r["status"] for r in doc["requests"] if r["tier"] == 3]
        self.assertTrue(kinds)
        self.assertTrue(any("budget" in s for s in kinds) or len(kinds) <= max(1, round(1 * doc["total_s"] / 60)) + 1)

    def test_layout_shift_is_noted_for_the_compositor(self):
        _, doc = run([{}, {"visual_need": "layout_shift", "visual_why": "slide the speaker aside"}])
        self.assertEqual(doc["requests"][0]["status"], "Phase 17 compositor")

    def test_a_library_clip_beats_a_request(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p = Path(d.name) / "bat.mp4"
        p.write_bytes(b"x")
        asset = A.Asset("project:bat.mp4", p, "broll", ["phone", "battery", "night"], "own", "project", 30.0, (1080, 1920))
        _, doc = run([{}, self.broll], assets=[asset])
        it = next(i for i in doc["items"] if i["node"] == "n02")
        self.assertEqual((it["choice"]["type"], it["tier"]), ("asset", 2))
        self.assertEqual(doc["requests"], [])

    def test_must_include_warns_when_unused(self):
        _, doc = run([{}], opts={"must_include": ["project:logo.mp4"]})
        self.assertTrue(any("must_include" in w for w in doc["warnings"]))


if __name__ == "__main__":
    unittest.main()


class SilentClipTests(unittest.TestCase):
    def test_a_silent_clip_is_measured_not_rejected(self):
        import shutil
        import subprocess
        if not shutil.which("ffmpeg"):
            self.skipTest("ffmpeg missing")
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p = Path(d.name) / "silent.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=270x480:d=2:r=10", "-an", str(p)], check=True)
        dur, size = A._measure(p)
        self.assertEqual(size, (270, 480))
        self.assertAlmostEqual(dur, 2.0, delta=0.3)


class AssetOnceTests(unittest.TestCase):
    def test_one_library_clip_plays_once_per_reel(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p = Path(d.name) / "bat.mp4"
        p.write_bytes(b"x")
        asset = A.Asset("project:bat.mp4", p, "broll", ["phone", "battery", "night", "money", "desk"], "own", "project", 30.0, (1080, 1920))
        sents = ["this is the hook line for you", "phone battery night idea", "another phone battery night money idea", "follow for more"]
        _, doc = run([{}, {"visual_need": "real_world_broll", "visual_why": "x", "broll_query": "phone battery"}, {"visual_need": "real_world_broll", "visual_why": "x", "broll_query": "phone battery"}], assets=[asset], sents=sents)
        used = [i for i in doc["items"] if i["choice"].get("asset")]
        self.assertLessEqual(len(used), 1)


class ApplyShapeTests(unittest.TestCase):
    def test_ui_mockup_rows_and_taps_become_ui_steps_screens_and_steps(self):
        from reels.plan import visuals_apply as VA
        from reels.render import devices_html as D
        d = VA._template_data("ui-steps", {"rows": ["App", "Credit"], "taps": [{"row": "App", "at": "w_1"}, {"row": "Credit", "at": "w_2"}]})
        self.assertEqual(d["screens"][0]["rows"], ["App", "Credit"])
        self.assertEqual([s["row"] for s in d["steps"]], ["App", "Credit"])
        out = D.ui_steps(d, lambda w, dflt: dflt, 5.0, {})          # the builder accepts it
        self.assertTrue(out)


class AutoplaceTests(unittest.TestCase):
    def test_only_auto_inserts_are_moved(self):
        import json
        from reels.plan import visuals_apply as VA
        from reels.project import Project
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        (Path(d.name) / "edit_plan.json").write_text(json.dumps({"inserts": [
            {"id": "a", "source": "auto", "x": 0.5, "y": 0.6}, {"id": "m", "x": 0.5, "y": 0.6}]}), encoding="utf-8")
        done, left = VA.autoplace(Project("x", Path(d.name)), {"a": {"x": 0.5, "y": 0.2}, "m": {"x": 0.5, "y": 0.2}})
        plan = json.loads((Path(d.name) / "edit_plan.json").read_text(encoding="utf-8"))
        self.assertEqual((plan["inserts"][0]["y"], plan["inserts"][1]["y"]), (0.2, 0.6))
        self.assertEqual(left, ["m"])


class HeldBackTests(unittest.TestCase):
    def test_placeholders_are_held_not_rendered(self):
        from reels.plan import visuals_apply as VA
        doc = {"items": [{"node": "n16", "from_word": "w_1", "to_word": "w_2", "reason": "r",
                          "choice": {"type": "primitive", "name": "follow_pill", "template": "profile", "data": {"handle": "@?"}}}],
               "persistent": [], "captions": {}}
        out, rep = VA.apply({"inserts": []}, doc)
        self.assertEqual(out["inserts"], [])
        self.assertEqual(rep["held"][0][0], "n16-follow-pill")

    def test_telugu_verbs_are_not_row_labels(self):
        from reels.plan import autofill as AF
        toks = [("w_1", "simple", "simple"), ("w_2", "చేసుకోండి", "చేసుకోండి"), ("w_3", "mono", "mono")]
        d, _, _ = AF.complete("ui_mockup", {"rows": [], "taps": [{"row": "?", "at": "w_1"}, {"row": "?", "at": "w_2"}]}, toks)
        self.assertNotIn("చేసుకోండి", d["rows"])

    def test_autoplace_drops_what_would_shrink_to_nothing(self):
        import json
        from reels.plan import visuals_apply as VA
        from reels.project import Project
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        (Path(d.name) / "edit_plan.json").write_text(json.dumps({"inserts": [{"id": "a", "source": "auto", "scale": 0.8}]}), encoding="utf-8")
        done, _ = VA.autoplace(Project("x", Path(d.name)), {"a": {"x": 0.5, "y": 0.2, "scale": 0.32}})
        self.assertEqual(json.loads((Path(d.name) / "edit_plan.json").read_text(encoding="utf-8"))["inserts"], [])
        self.assertIn("dropped", done[0])
