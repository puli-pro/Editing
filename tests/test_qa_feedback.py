"""QA findings feed the next build (plan/qa_feedback.py): the pipeline corrects its own plan from the last draft."""

from __future__ import annotations

import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

from reels.asr.base import Word
from reels.plan import qa_feedback as QF


def report(*rows):
    return {"render": "r.mp4", "checked_at": "2026-12-18T10:00:00+05:30",
            "findings": [{"check": c, "level": lvl, "message": m, "data": d} for c, lvl, m, d in rows]}


class FromReportTests(unittest.TestCase):
    def test_only_actionable_rows_with_a_lever(self):
        rows = QF.from_report(report(
            ("change density", "fail", "nothing changes 20-30 s", {"at": 20.0}),
            ("cut rhythm", "warn", "framing at 7 of 10 cuts", {"cuts": 10, "reframed": 7}),
            ("hook payoff", "fail", "payoff missing", {}),
            ("spec", "fail", "wrong size", {}),                                   # mechanical: qa --fix, not a build
            ("variety", "pass", "fine", {}),
            ("beat coverage", "warn", "recorded gap", {"node": "n3", "recorded_gap": True}),
            ("beat coverage", "fail", "n5 has nothing", {"node": "n5"})))
        self.assertEqual([(r["check"], r["lever"]) for r in rows],
                         [("change density", "visuals"), ("cut rhythm", "pacing"), ("hook payoff", "claude"),
                          ("beat coverage", "visuals")])

    def test_write_and_clear(self):
        with tempfile.TemporaryDirectory() as d:
            proj = SimpleNamespace(analysis=Path(d) / "analysis")
            p = QF.write(proj, report(("cut rhythm", "fail", "x", {})))
            self.assertTrue(p.exists())
            self.assertEqual(QF.load(proj)[0]["lever"], "pacing")
            self.assertIsNone(QF.write(proj, report(("cut rhythm", "pass", "ok", {}))))
            self.assertFalse(p.exists())                       # a clean draft leaves nothing to act on
            self.assertEqual(QF.load(proj), [])


class LeverTests(unittest.TestCase):
    ITEMS = [{"node": "n1", "role": "hook", "start": 0.0, "end": 3.0, "choice": {"type": "face"}},
             {"node": "n2", "role": "claim", "start": 3.0, "end": 9.0, "choice": {"type": "primitive"}},
             {"node": "n3", "role": "step", "start": 9.0, "end": 21.0, "choice": {"type": "face"}},
             {"node": "n4", "role": "cta", "start": 21.0, "end": 26.0, "choice": {"type": "face"}}]

    def test_still_window_becomes_a_need_on_the_face_idea_under_it(self):
        c = QF.from_report(report(("change density", "fail", "nothing", {"at": 12.0})))
        needs = QF.visual_needs(c, self.ITEMS)
        self.assertEqual(list(needs), ["n3"])                   # the step, never the call to action
        self.assertGreaterEqual(needs["n3"][0]["strength"], 0.6)
        self.assertIn("QA", needs["n3"][0]["evidence"])

    def test_uncovered_idea_gets_a_need(self):
        c = QF.from_report(report(("beat coverage", "fail", "n2 empty", {"node": "n2"})))
        self.assertIn("n2", QF.visual_needs(c, self.ITEMS))

    def test_dwell_scale(self):
        self.assertEqual(QF.dwell_scale([]), 1.0)
        self.assertEqual(QF.dwell_scale(QF.from_report(report(("cut rhythm", "warn", "x", {})))), 1.25)
        self.assertEqual(QF.dwell_scale(QF.from_report(report(("cut rhythm", "fail", "x", {})))), 1.5)

    def test_pacing_holds_longer_after_a_restless_draft(self):
        from reels.plan import pacing as pc

        words = [Word(f"w_{i:04d}", "word", i * 0.4, i * 0.4 + 0.3, 1.0, "s_000") for i in range(60)]
        segs = [SimpleNamespace(id=f"s{k}", word_ids=[w.id for w in words[k * 10:(k + 1) * 10]], source="a",
                                start=k * 4.0, end=k * 4.0 + 4.0, duration=4.0) for k in range(6)]
        calm = pc.plan(segs, words, None)
        held = pc.plan(segs, words, None, dwell_scale=1.5)
        self.assertGreater(held["dwell_s"], calm["dwell_s"])
        self.assertLessEqual(held["changes"], calm["changes"])


class VisualPlanTests(unittest.TestCase):
    def test_qa_need_reaches_the_visual_plan(self):
        from test_phase16 import STORY_SENT, Resolved, S, V, narrate

        w = narrate(STORY_SENT)
        segs = [Resolved("a", "a.mp4", w[0].start, w[-1].end, 1.0, None, [x.id for x in w], "", "", 0)]
        story = S.draft(w, segs)
        base = V.plan(w, segs, {}, (), story)
        face = next(i for i in base["items"] if i["choice"]["type"] == "face" and i["role"] not in ("hook", "cta"))
        qa = QF.from_report(report(("beat coverage", "fail", f"{face['node']} has nothing", {"node": face["node"]})))
        doc = V.plan(w, segs, {}, (), story, qa=qa)
        self.assertTrue(doc["needs"][face["node"]][0]["evidence"].startswith("QA"))
        self.assertEqual(doc["qa"], [f"{face['node']} has nothing"])
        self.assertIn("Acting on the last draft's QA", V.markdown("x", {**doc, "count": doc.get("count", 0)}))
        self.assertEqual(V.plan(w, segs, {}, (), story)["qa"], [])    # no report, same plan as before


class StatusTests(unittest.TestCase):
    def test_qa_constraints_newer_than_the_plan_ask_for_a_rebuild(self):
        from reels import status as st

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            p = root / "projects" / "clip"
            old = time.time() - 300

            def put(rel, data):
                f = p / rel
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(json.dumps(data) if not isinstance(data, str) else data, encoding="utf-8")
                return f

            for rel, data in (("raw/t.mp4", "x"), ("analysis/words.json", {}), ("edit_plan.json", {"inserts": []}),
                              ("analysis/story.json", {"status": "reviewed"}), ("analysis/visuals.json", {})):
                os.utime(put(rel, data), (old, old))
            put("analysis/qa_constraints.json", {"constraints": [
                {"check": "change density", "level": "fail", "lever": "visuals", "message": "still 20-30 s", "data": {}},
                {"check": "hook payoff", "level": "fail", "lever": "claude", "message": "no payoff", "data": {}}]})
            items = {i.kind: i for i in st.collect(root, "clip")}
            self.assertTrue(items["qa-replan"].auto)
            self.assertEqual(items["qa-replan"].command, "plan build clip")
            self.assertEqual(items["qa-story"].owner, "claude")


if __name__ == "__main__":
    unittest.main()
