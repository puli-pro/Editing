"""Creative atoms (recipes), the relation graph and blueprint placement (Creative Intelligence Schema v2)."""

import json
import tempfile
import unittest
from pathlib import Path

from reels.refs import recipes as rc
from reels.refs import relations as rel
from reels.refs import techniques as tq

REPO = Path(__file__).resolve().parents[1]


def tech(tid, **kw):
    base = {"id": tid, "category": "graphics", "name": tid, "summary": "s", "status": "built", "cost": 1,
            "character": {"energy": 2, "attention": "secondary", "register": ["informational"]},
            "signals": {"any": ["list_content"]}, "apply": {"insert_template": "checklist"}, "verify": ["v"],
            "evidence": [{"source": "ref:x", "kind": "observed", "confidence": 0.6}]}
    base.update(kw)
    return base


def make_ref(repo: Path, ref_id: str, links: str, measured: dict | None = None) -> None:
    (repo / "refs" / ref_id).mkdir(parents=True, exist_ok=True)
    (repo / "library" / "refs").mkdir(parents=True, exist_ok=True)
    (repo / "library" / "techniques").mkdir(parents=True, exist_ok=True)
    (repo / "refs" / ref_id / "measured.json").write_text(json.dumps(measured or {
        "note": "n", "duration_s": 20, "size": [1080, 1920], "pacing": {"shot_median_s": 2.0, "cuts_per_10s": 4.0},
        "visual": {"changes_per_10s": 3.0, "cutaway_share": 0.3, "change_times": [1.0, 5.0]},
        "palette": [{"hex": "#111111", "share": 0.5}], "loudness_lufs": -14.0, "tempo": {"bpm": None, "confidence": 0}}),
        encoding="utf-8")
    (repo / "library" / "refs" / f"{ref_id}.md").write_text(
        "---\nref_id: " + ref_id + "\njudged:\n  typography: {value: {class: serif, case: as-spoken}, confidence: 0.6, evidence: []}\n"
        "techniques:\n" + links + "---\n\n# r\n", encoding="utf-8")


class RecipeTests(unittest.TestCase):
    def test_atomize_keeps_the_reference_and_links_back(self):
        items = [tech("hook-a", category="hook"), tech("type-b", category="typography"), tech("pace-c", category="pacing")]
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d)
            make_ref(repo, "r1", '  - {id: hook-a, at: "0-1.5s", confidence: 0.8, evidence: ["1.0s"], reason: "stops the scroll",'
                                 ' with: [type-b], applies_when: [list_content], params: {words: 1}}\n'
                                 '  - {id: type-b, at: "1-3s", confidence: 0.6, evidence: ["2.0s"]}\n'
                                 '  - {id: pace-c, confidence: 0.7}\n')
            before = (repo / "refs" / "r1" / "measured.json").read_text(encoding="utf-8")
            out = rc.atomize("r1", items, repo)
            data = json.loads((repo / "library" / "recipes" / "r1.json").read_text(encoding="utf-8"))
            index = json.loads((repo / "library" / "references.json").read_text(encoding="utf-8"))
            after = (repo / "refs" / "r1" / "measured.json").read_text(encoding="utf-8")
            errors = rc.validate(data["recipes"], items, repo)
        self.assertEqual(out["recipes"], 3)
        self.assertEqual(before, after)                                     # the reference itself is untouched
        hook = next(r for r in data["recipes"] if r["technique_id"] == "hook-a")
        self.assertEqual(hook["id"], "rcp-r1-hook-a")
        self.assertEqual(hook["source_reference_id"], "r1")
        self.assertEqual(hook["timestamps"], [{"start": 0.0, "end": 1.5}])
        self.assertEqual(hook["parameters"]["words"], 1)
        self.assertEqual(hook["parameters"]["visual_changes_at"], [1.0])
        self.assertEqual(hook["with"], ["rcp-r1-type-b"])
        self.assertIn("emotion", hook["characteristics"])
        typ = next(r for r in data["recipes"] if r["technique_id"] == "type-b")
        self.assertEqual(typ["parameters"]["class"], "serif")             # judged typography becomes parameters
        pace = next(r for r in data["recipes"] if r["technique_id"] == "pace-c")
        self.assertEqual(pace["parameters"]["cuts_per_10s"], 4.0)          # measured pacing becomes parameters
        self.assertEqual(index["r1"]["recipe_ids"], [r["id"] for r in data["recipes"]])
        self.assertEqual(errors, [])

    def test_best_recipe_depends_on_the_video_not_the_reference(self):
        calm = {"id": "rcp-a-x", "technique_id": "x", "confidence": 0.7, "status": "observed",
                "characteristics": {"energy": 1, "register": ["cinematic"]}, "metrics": {}}
        loud = {"id": "rcp-b-x", "technique_id": "x", "confidence": 0.7, "status": "observed",
                "characteristics": {"energy": 3, "register": ["playful"]}, "metrics": {}}
        self.assertEqual(rc.best_for("x", [loud, calm], {"energy": 1, "registers": ["cinematic"]})[0]["id"], "rcp-a-x")
        self.assertEqual(rc.best_for("x", [loud, calm], {"energy": 3, "registers": ["playful"]})[0]["id"], "rcp-b-x")

    def test_validation_and_use_tracking(self):
        items = [tech("x")]
        bad = [{"id": "nope", "technique_id": "ghost", "status": "great", "confidence": 2,
                "timestamps": [{"start": 5, "end": 1}], "applies_when": ["bogus"], "with": ["rcp-none"]}]
        text = "\n".join(rc.validate(bad, items, REPO))
        for needle in ("missing category", "rcp-<ref>", "unknown technique", "status", "confidence", "ends before",
                       "not a profile signal", "unknown recipe"):
            self.assertIn(needle, text)
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d)
            (repo / "library" / "recipes").mkdir(parents=True)
            (repo / "library" / "recipes" / "r.json").write_text(json.dumps({"recipes": [
                {"id": "rcp-r-x", "technique_id": "x", "status": "observed", "metrics": {}}]}), encoding="utf-8")
            rc.record_use(["rcp-r-x"], ["x"], [], repo)
            r = json.loads((repo / "library" / "recipes" / "r.json").read_text(encoding="utf-8"))["recipes"][0]
        self.assertEqual(r["status"], "validated")
        self.assertEqual(r["metrics"]["used"], 1)

    def test_library_recipes_are_valid(self):
        errors = rc.validate(rc.load_all(REPO), tq.load(REPO), REPO)
        self.assertEqual(errors, [])
        self.assertGreaterEqual(len(rc.load_all(REPO)), 30)


class RelationTests(unittest.TestCase):
    def test_build_types_and_bases(self):
        items = [tech("a", pairs_with=["b"], slot="s"), tech("b"), tech("c", conflicts=["a"], slot="s"),
                 tech("d", requires=["a"])]
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d)
            (repo / "library" / "techniques").mkdir(parents=True)
            (repo / "library" / "techniques" / "combinations.json").write_text(json.dumps({
                "a|b": {"observed": [{"source": "ref:r1", "relation": "used together", "at": "1s", "reason": "r"}],
                        "rated_good": 3, "rated_bad": 0}}), encoding="utf-8")
            edges = rel.build(items, [], repo)
        kinds = {(e["type"], e["basis"]) for e in edges}
        for want in [("complements", "curated"), ("complements", "observed"), ("complements", "validated"),
                     ("conflicts", "curated"), ("alternative", "curated"), ("requires", "curated")]:
            self.assertIn(want, kinds)
        self.assertEqual(rel.validate(edges, items, []), [])
        info = rel.between("a", "b", edges, items)
        self.assertEqual(info["basis"], "validated")                      # strongest evidence named first
        self.assertGreater(info["compatibility"], 0.5)
        self.assertIsNotNone(rel.between("a", "c", edges, items)["blocked_by"])

    def test_prediction_is_labelled_and_reads_character(self):
        loud = tech("loud", category="motion", character={"energy": 3, "attention": "secondary", "register": ["playful"]})
        calm = tech("calm", category="motion", character={"energy": 1, "attention": "ambient", "register": ["cinematic"]})
        p = rel.predict(loud, calm)
        self.assertEqual(p["basis"], "predicted")
        self.assertLessEqual(p["confidence"], 0.3)
        self.assertLess(p["dimensions"]["pacing"], 0)
        self.assertLess(p["dimensions"]["transition"], 0)
        self.assertLess(p["dimensions"]["visual"], 0)
        self.assertLess(p["score"], 0)
        self.assertIsNone(p["dimensions"]["sound"])

    def test_library_graph_is_valid(self):
        items, recipes = tq.load(REPO), rc.load_all(REPO)
        edges = rel.build(items, recipes, REPO)
        self.assertEqual(rel.validate(edges, items, recipes), [])
        self.assertTrue(any(e["level"] == "recipe" for e in edges))


class BlueprintTests(unittest.TestCase):
    def test_windows_come_from_devices_and_moments(self):
        from reels.refs.blueprint import windows_for

        devices = [{"device": "chapter_card", "template": "chapter-card", "from_word": "w_1", "to_word": "w_3", "text": "first"},
                   {"device": "follow_profile", "template": "follow-profile", "from_word": None, "to_word": None}]
        moments = [{"type": "reveal", "from_word": "w_9", "to_word": "w_11", "text": "here's the thing"}]
        card = {"apply": {"insert_template": "chapter-card"}}
        snap = {"apply": {"moment": "reveal"}}
        self.assertEqual(windows_for(card, devices, moments)[0]["from_word"], "w_1")
        self.assertEqual(windows_for(snap, devices, moments)[0]["from"], "moments:reveal")
        self.assertEqual(windows_for({"apply": {"insert_template": "follow-profile"}}, devices, moments), [])


if __name__ == "__main__":
    unittest.main()
