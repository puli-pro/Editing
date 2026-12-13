"""Architecture review steps 1, 2 and 4: nothing changes silently, one build settles, one selector."""
import json
import tempfile
import unittest
from pathlib import Path

from reels.plan import approval, build, fingerprints as F
from reels.plan.engine import Engine
from reels.project import Project


def project(plan: dict) -> Project:
    root = Path(tempfile.mkdtemp())
    (root / "analysis").mkdir()
    (root / "inserts").mkdir()
    (root / "analysis" / "words.json").write_text('{"words": []}', encoding="utf-8")
    (root / "brief.yaml").write_text("preset: editorial\n", encoding="utf-8")
    (root / "edit_plan.json").write_text(json.dumps(plan), encoding="utf-8")
    return Project("p", root)


INSERT = {"id": "a", "template": "title-header", "file": "inserts/a.mov", "from_word": "w_0001", "to_word": "w_0002",
          "data": {"text": "3 settings"}, "x": 0.5}


class FingerprintTests(unittest.TestCase):
    def test_an_approval_does_not_survive_a_change_to_anything_the_render_reads(self):
        plan = {"inserts": [INSERT]}
        p = project(plan)
        (p.root / "inserts" / "a.mov").write_bytes(b"one")
        record = p.root / "record.json"        # not approved.json: only `reels approve` writes that
        record.write_text(json.dumps({"plan_sha256": approval.plan_hash(p.plan_path),
                                      "inputs": F.render_inputs(p, plan)}), encoding="utf-8")
        approval.check_approved(p.plan_path, record, inputs=F.render_inputs(p, plan))
        for path, label in ((p.words_path, "transcript"), (p.root / "brief.yaml", "brief"),
                            (p.root / "inserts" / "a.mov", "graphic a")):
            before = path.read_bytes()
            path.write_bytes(before + b" ")
            with self.assertRaisesRegex(approval.ApprovalError, label):
                approval.check_approved(p.plan_path, record, inputs=F.render_inputs(p, plan))
            path.write_bytes(before)

    def test_a_graphic_is_out_of_date_when_what_it_shows_changed_not_when_it_moved(self):
        p = project({"inserts": [INSERT]})
        (p.root / "inserts" / "a.mov").write_bytes(b"one")
        F.stamp_insert(p.root, INSERT)
        self.assertEqual(F.stale_inserts(p.root, {"inserts": [{**INSERT, "x": 0.2}]}), [])
        self.assertEqual(F.stale_inserts(p.root, {"inserts": [{**INSERT, "data": {"text": "4 settings"}}]}), ["a"])


class BuildTests(unittest.TestCase):
    def run_build(self, change):
        p = project({"n": 0})
        (p.analysis / "prosody.json").write_text("{}", encoding="utf-8")
        (p.analysis / "story.json").write_text("{}", encoding="utf-8")
        calls = []

        def run(argv):
            calls.append(argv[0])
            if argv[0] == "pacing":
                plan = json.loads(p.plan_path.read_text(encoding="utf-8"))      # planners keep the fields they do not own
                p.plan_path.write_text(json.dumps({**plan, "n": change(plan["n"])}), encoding="utf-8")
            return 0

        return build.build(p, run, log=lambda *_: None), calls, p

    def test_it_runs_until_a_round_changes_nothing_so_a_second_build_is_identical(self):
        out, calls, p = self.run_build(lambda n: min(n + 1, 2))
        self.assertEqual((out["converged"], calls[0]), (True, "asr-fix"))
        first = p.plan_path.read_bytes()
        build.build(p, lambda argv: 0, log=lambda *_: None)
        self.assertEqual(p.plan_path.read_bytes(), first)

    def test_planners_that_swing_are_reported(self):
        out, _, _ = self.run_build(lambda n: 1 - n)
        self.assertFalse(out["converged"])


class EngineTests(unittest.TestCase):
    ITEMS = [{"id": "g-meter", "apply": {"insert_template": "prop-meter"}},
             {"id": "t-flash", "apply": {"transition": "flash"}},
             {"id": "kt-marker", "apply": {"insert_template": "kinetic-text", "insert_effect": "marker-highlight"}},
             {"id": "kt-fade", "apply": {"insert_template": "kinetic-text", "insert_effect": "fade-up"}}]

    def engine(self, *chosen):
        by = {t["id"]: t for t in self.ITEMS}
        return Engine({"chosen": [{"id": c, "score": 1.0, "apply": by[c]["apply"]} for c in chosen],
                       "left_out": [{"id": "g-meter", "why": "needs spoken_levels"}]}, self.ITEMS)

    def test_only_what_the_library_covers_can_be_rejected(self):
        e = self.engine("kt-marker")
        self.assertEqual(e.judge("insert_template", "prop-meter")[0], "rejected")
        self.assertIn("spoken_levels", e.judge("insert_template", "prop-meter")[2])
        self.assertEqual(e.judge("insert_template", "flow-diagram")[0], "unjudged")
        self.assertTrue(e.allows("insert_template", "flow-diagram"))
        self.assertEqual(e.effect_for("fade-up"), "marker-highlight")
        self.assertEqual(e.transition("flash"), "ease")


if __name__ == "__main__":
    unittest.main()
