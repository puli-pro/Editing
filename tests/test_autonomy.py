"""The autonomy layer: run journal, observer (`reels status`), autopilot (`reels next` / `watch`) and insights.

docs/autonomy-architecture-2026-12-18.md. Everything runs on temporary folders; nothing is rendered or ingested.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from reels import autopilot, insights, journal
from reels import status as st


def _touch(p: Path, text: str = "", age: float = 0.0) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    if age:
        t = time.time() - age
        os.utime(p, (t, t))
    return p


def _write_json(p: Path, data, age: float = 0.0) -> Path:
    return _touch(p, json.dumps(data), age)


class Repo:
    """A throwaway repo with projects/<slug>/ folders."""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "projects").mkdir()
        _touch(self.root / ".platform.json", "{}")

    def project(self, slug: str) -> Path:
        p = self.root / "projects" / slug
        (p / "raw").mkdir(parents=True, exist_ok=True)
        return p

    def close(self):
        self.tmp.cleanup()


def kinds(items) -> list[str]:
    return [i.kind for i in items]


class StatusTests(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()
        self.addCleanup(self.repo.close)

    def test_new_takes_are_an_automatic_ingest(self):
        p = self.repo.project("clip")
        _touch(p / "raw" / "take1.mp4", "x")
        items = st.collect(self.repo.root, "clip")
        self.assertEqual(kinds(items), ["ingest"])
        self.assertTrue(items[0].auto and items[0].owner == "code")
        self.assertEqual(items[0].command, "ingest clip")

    def test_a_take_newer_than_the_transcript_asks_for_ingest_again(self):
        p = self.repo.project("clip")
        _write_json(p / "analysis" / "words.json", {"words": []}, age=100)
        _touch(p / "raw" / "take1.mp4", "x")
        self.assertIn("ingest", kinds(st.collect(self.repo.root, "clip")))

    def test_measured_without_plan_is_claudes(self):
        p = self.repo.project("clip")
        _touch(p / "raw" / "take1.mp4", "x", age=100)
        _write_json(p / "analysis" / "words.json", {"words": []})
        items = st.collect(self.repo.root, "clip")
        self.assertEqual([(i.kind, i.owner) for i in items], [("plan", "claude")])

    def _planned(self, story_status="reviewed", visuals_age=None):
        p = self.repo.project("clip")
        _touch(p / "raw" / "take1.mp4", "x", age=500)
        _write_json(p / "analysis" / "words.json", {"words": []}, age=400)
        _write_json(p / "edit_plan.json", {"segments": [], "inserts": []}, age=300)
        _write_json(p / "analysis" / "story.json", {"status": story_status, "nodes": []}, age=200)
        if visuals_age is not None:
            _write_json(p / "analysis" / "visuals.json", {"requests": []}, age=visuals_age)
        return p

    def test_draft_story_is_reviewed_before_pictures(self):
        self._planned(story_status="draft")
        ks = kinds(st.collect(self.repo.root, "clip"))
        self.assertIn("story-review", ks)
        self.assertNotIn("plan-build", ks)

    def test_reviewed_story_newer_than_visual_plan_rebuilds_automatically(self):
        self._planned(visuals_age=250)
        item = next(i for i in st.collect(self.repo.root, "clip") if i.kind == "plan-build")
        self.assertTrue(item.auto)
        self.assertIn("story.json", item.why)

    def test_an_approved_plan_is_never_rebuilt_unasked(self):
        p = self._planned(visuals_age=250)
        sha = hashlib.sha256((p / "edit_plan.json").read_bytes()).hexdigest()
        _write_json(p / "approved.json", {"plan_sha256": sha})
        item = next(i for i in st.collect(self.repo.root, "clip") if i.kind == "plan-build")
        self.assertFalse(item.auto)
        self.assertEqual(item.owner, "claude")

    def test_plan_changed_after_approval_asks_the_creator(self):
        p = self._planned(visuals_age=10)
        _write_json(p / "approved.json", {"plan_sha256": "0" * 64})
        item = next(i for i in st.collect(self.repo.root, "clip") if i.kind == "re-approve")
        self.assertEqual((item.owner, item.priority), ("creator", st.P_BLOCKER))
        self.assertEqual(item.command, "")                 # never a command the autopilot could run

    def test_status_uses_the_final_renders_own_gate(self):
        # Same plan hash, but an input the final reads changed: the render would refuse, so status must not say
        # "render the final" (issue 1, 2026-12-18).
        p = self._planned(visuals_age=10)
        sha = hashlib.sha256((p / "edit_plan.json").read_bytes()).hexdigest()
        _write_json(p / "approved.json", {"plan_sha256": sha, "inputs_version": 2,
                                          "inputs": {"brief.yaml": "an older brief"}})
        ks = kinds(st.collect(self.repo.root, "clip"))
        self.assertIn("re-approve", ks)
        self.assertNotIn("final", ks)

    def test_visual_overrides_newer_than_the_plan_rebuild(self):
        p = self._planned(visuals_age=100)
        _write_json(p / "visual_overrides.json", {"n02": {"face": True}})
        item = next(i for i in st.collect(self.repo.root, "clip") if i.kind == "plan-build")
        self.assertIn("visual_overrides.json", item.why)

    def test_glossary_newer_than_the_plan_rebuilds(self):
        self._planned(visuals_age=100)
        _touch(self.repo.root / "learnings" / "glossary.yaml", "terms: []\n")
        item = next(i for i in st.collect(self.repo.root, "clip") if i.kind == "plan-build")
        self.assertIn("glossary.yaml", item.why)

    def test_a_stock_key_added_after_the_build_rebuilds(self):
        p = self._planned(visuals_age=100)
        _touch(p / "brief.yaml", "visuals:\n  allow_web_media: true\n", age=400)
        _write_json(p / "analysis" / "visuals.json",
                    {"requests": [{"kind": "stock_media", "tier": 3, "queries": ["phone battery low"]}]}, age=100)
        _touch(self.repo.root / ".env", "")
        saved = os.environ.get("PIXABAY_API_KEY")
        os.environ["PIXABAY_API_KEY"] = "set-for-test"
        try:
            item = next(i for i in st.collect(self.repo.root, "clip") if i.kind == "plan-build")
            self.assertIn("stock key", item.why)
            self.assertTrue(item.auto)
        finally:
            if saved is None:
                os.environ.pop("PIXABAY_API_KEY", None)
            else:
                os.environ["PIXABAY_API_KEY"] = saved

    def test_a_delivered_reel_is_not_replanned(self):
        p = self._planned(visuals_age=250)
        _touch(p / "renders" / "final" / "clip.mp4", "v")
        sha = hashlib.sha256((p / "edit_plan.json").read_bytes()).hexdigest()
        _write_json(p / "approved.json", {"plan_sha256": sha})
        self.assertNotIn("plan-build", kinds(st.collect(self.repo.root, "clip")))


    def test_renders_are_only_ever_asked_for(self):
        self._planned(visuals_age=10)
        items = st.collect(self.repo.root, "clip")
        first = next(i for i in items if i.kind == "first-draft")
        self.assertEqual(first.owner, "creator")
        self.assertFalse(first.auto)
        self.assertFalse(any(autopilot.runnable(i) for i in items if "render" in i.command or "insert" in i.command))

    def test_missing_graphic_is_listed_not_drawn(self):
        p = self._planned(visuals_age=10)
        _write_json(p / "edit_plan.json", {"inserts": [{"id": "n02", "file": "inserts/n02.mov"}]}, age=300)
        item = next(i for i in st.collect(self.repo.root, "clip") if i.kind == "inserts")
        self.assertFalse(item.auto)
        self.assertIn("n02", item.why)

    def test_unchecked_render_runs_qa_without_fix(self):
        p = self._planned(visuals_age=10)
        _touch(p / "renders" / "draft" / "clip-20261218-000000.mp4", "v")
        item = next(i for i in st.collect(self.repo.root, "clip") if i.kind == "qa")
        self.assertTrue(autopilot.runnable(item))
        self.assertNotIn("--fix", item.command)

    def test_qa_blockers_reach_the_creator(self):
        p = self._planned(visuals_age=10)
        _touch(p / "renders" / "draft" / "clip-1.mp4", "v", age=50)
        _write_json(p / "qa" / "qa_report.json", {"release": {"status": "needs_review", "warnings": [
            {"check": "captions", "item": "captions-verbatim", "severity": "blocker", "message": "1.8 s has no caption"}]}})
        item = next(i for i in st.collect(self.repo.root, "clip") if i.kind == "qa-captions-verbatim")
        self.assertEqual(item.owner, "creator")

    def test_stock_key_blocker_only_when_brief_allows_and_no_key(self):
        p = self._planned(visuals_age=10)
        _touch(p / "brief.yaml", "visuals:\n  allow_web_media: true\n", age=400)
        _write_json(p / "analysis" / "visuals.json", {"requests": [{"tier": 3, "queries": ["phone battery low"]}]})
        saved = {k: os.environ.pop(k, None) for k in st.STOCK_KEYS}
        try:
            self.assertIn("stock-key", kinds(st.collect(self.repo.root, "clip")))
            os.environ["PEXELS_API_KEY"] = "set-for-test"
            self.assertNotIn("stock-key", kinds(st.collect(self.repo.root, "clip")))
        finally:
            os.environ.pop("PEXELS_API_KEY", None)
            for k, v in saved.items():
                if v is not None:
                    os.environ[k] = v

    def test_final_without_learning_is_learning_debt(self):
        p = self._planned(visuals_age=10)
        _touch(p / "renders" / "final" / "clip.mp4", "v")
        sha = hashlib.sha256((p / "edit_plan.json").read_bytes()).hexdigest()
        _write_json(p / "approved.json", {"plan_sha256": sha}, age=100)
        ks = kinds(st.collect(self.repo.root, "clip"))
        self.assertIn("learn", ks)
        self.assertIn("rate", ks)
        _write_json(self.repo.root / "learnings" / "corrections" / "clip.json", {})
        _touch(self.repo.root / "learnings" / "ratings.jsonl", json.dumps({"slug": "clip"}) + "\n")
        ks = kinds(st.collect(self.repo.root, "clip"))
        self.assertNotIn("learn", ks)
        self.assertNotIn("rate", ks)

    def test_creator_blockers_come_first(self):
        self.repo.project("empty")
        p = self.repo.project("clip")
        _touch(p / "raw" / "t.mp4", "x")
        items = st.collect(self.repo.root)
        self.assertEqual(items[0].kind, "no-takes")
        self.assertEqual(items[0].priority, st.P_BLOCKER)

    def test_format_is_short_and_names_the_owner(self):
        p = self.repo.project("clip")
        _touch(p / "raw" / "t.mp4", "x")
        text = st.format_items(st.collect(self.repo.root, "clip"))
        self.assertIn("[  auto] clip:", text)
        self.assertIn("reels ingest clip", text)
        self.assertEqual(st.format_items([]), "Nothing needs attention.")


class ApprovalCoverageTests(unittest.TestCase):
    """Issue 2 (2026-12-18): the approval covers the measurements and every file the plan names."""

    def setUp(self):
        from reels.project import Project

        self.repo = Repo()
        self.addCleanup(self.repo.close)
        root = self.repo.project("clip")
        _write_json(root / "analysis" / "words.json", {"words": []})
        for name in ("look.json", "faces.json", "hands.json"):
            _write_json(root / "analysis" / name, {"v": 1})
        _touch(root / "assets" / "stock" / "clip-1.mp4", "v")
        self.project = Project("clip", root)

    def test_measurements_and_named_files_are_inputs(self):
        from reels.plan.fingerprints import render_inputs

        plan = {"segments": [{"layout": {"stage": {"clip": "assets/stock/clip-1.mp4"}}}], "inserts": []}
        got = render_inputs(self.project, plan)
        for label in ("analysis look.json", "analysis faces.json", "analysis hands.json", "file assets/stock/clip-1.mp4"):
            self.assertIn(label, got)
        before = got["analysis look.json"]
        _write_json(self.project.analysis / "look.json", {"v": 2})       # `reels look` again after approval
        self.assertNotEqual(render_inputs(self.project, plan)["analysis look.json"], before)

    def test_new_labels_warn_on_an_old_approval_and_refuse_on_a_new_one(self):
        from reels.plan.fingerprints import compare_inputs

        then = {"brief.yaml": "a"}
        now = {"brief.yaml": "a", "analysis look.json": "x", "graphic n09": "y"}
        changed, uncovered = compare_inputs(then, now, None)
        self.assertEqual((changed, uncovered), (["graphic n09"], ["analysis look.json"]))
        changed, uncovered = compare_inputs({**then, "analysis look.json": "old"}, now, 2)
        self.assertIn("analysis look.json", changed)

    def test_old_approval_still_renders_with_a_warning(self):
        from reels.plan.approval import check_approved

        plan = self.project.plan_path
        _write_json(plan, {"segments": []})
        sha = hashlib.sha256(plan.read_bytes()).hexdigest()
        _write_json(self.project.approved_path, {"plan_sha256": sha, "inputs": {"brief.yaml": None}})
        got = check_approved(plan, self.project.approved_path, None,
                             inputs={"brief.yaml": None, "analysis look.json": "x"})
        self.assertEqual(got["uncovered"], ["analysis look.json"])


class JournalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        os.environ.pop("REELS_JOURNAL", None)

    def test_direct_calls_from_tests_are_not_recorded(self):
        self.assertFalse(journal.enabled(argv_given=True))
        self.assertTrue(journal.enabled(argv_given=False))

    def test_env_switch_turns_it_off(self):
        os.environ["REELS_JOURNAL"] = "0"
        try:
            self.assertFalse(journal.enabled(argv_given=False))
        finally:
            os.environ.pop("REELS_JOURNAL")

    def test_a_run_and_its_children_are_recorded_with_parent(self):
        with journal.record(self.root, ["plan", "build", "clip"], "clip", argv_given=False) as top:
            with journal.record(self.root, ["visuals", "clip", "--apply"], "clip", argv_given=True) as child:
                child["exit"] = 0
            top["exit"] = 0
        rows = journal.read(self.root)
        self.assertEqual([r["command"] for r in rows], ["visuals", "plan build"])
        self.assertEqual(rows[0]["parent"], rows[1]["id"])
        self.assertTrue(all(r["ok"] for r in rows))
        self.assertIn("python", rows[1]["env"])

    def test_a_failure_keeps_the_error_it_printed(self):
        real = sys.stderr
        sys.stderr = io.StringIO()
        try:
            with journal.record(self.root, ["render", "clip", "--draft"], "clip", argv_given=False) as run:
                print("error: No space left on device", file=sys.stderr)
                run["exit"] = 1
        finally:
            sys.stderr = real
        row = journal.read(self.root)[-1]
        self.assertFalse(row["ok"])
        self.assertIn("No space left", row["error"])
        self.assertEqual(row["error_kind"], "infrastructure")

    def test_an_exception_is_recorded_and_raised(self):
        with self.assertRaises(ValueError):
            with journal.record(self.root, ["visuals", "clip"], "clip", argv_given=False):
                raise ValueError("bad word id w_9999")
        row = journal.read(self.root)[-1]
        self.assertEqual(row["error_kind"], "pipeline")
        self.assertIn("w_9999", row["error"])

    def test_classify(self):
        self.assertEqual(journal.classify("CUDA out of memory"), "infrastructure")
        self.assertEqual(journal.classify("[WinError 32] The process cannot access the file"), "infrastructure")
        self.assertEqual(journal.classify("plan invalid: unknown word id"), "pipeline")

    def test_command_name(self):
        self.assertEqual(journal.command_name(["plan", "build", "clip"]), "plan build")
        self.assertEqual(journal.command_name(["render", "clip", "--draft"]), "render")
        self.assertEqual(journal.command_name(["techniques", "select", "clip"]), "techniques select")

    def test_cli_main_with_argv_writes_nothing(self):
        from reels.cli import main
        from reels.paths import find_repo_root

        real = journal.path(find_repo_root())
        before = real.read_bytes() if real.exists() else b""
        with redirect_stdout(io.StringIO()):
            main(["status", "--limit", "1"])
        self.assertEqual(real.read_bytes() if real.exists() else b"", before)


class AutopilotTests(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()
        self.addCleanup(self.repo.close)
        for s in ("a", "b"):
            _touch(self.repo.project(s) / "raw" / "t.mp4", "x")

    def test_only_safe_commands_run(self):
        mk = lambda cmd, auto=True, owner="code": st.Item("x", "k", owner, 2, "t", command=cmd, auto=auto)
        self.assertTrue(autopilot.runnable(mk("ingest x")))
        self.assertTrue(autopilot.runnable(mk("plan build x")))
        self.assertTrue(autopilot.runnable(mk("qa x --no-drift")))
        for bad in ("qa x --fix", "render x --draft", "render x --final", "insert x n01", "approve x", "learn x"):
            self.assertFalse(autopilot.runnable(mk(bad)), bad)
        self.assertFalse(autopilot.runnable(mk("ingest x", owner="claude")))
        self.assertFalse(autopilot.runnable(mk("ingest x", auto=False)))

    def test_runs_until_nothing_safe_is_left(self):
        ran = []

        def fake(argv):
            ran.append(argv)
            slug = argv[1]
            _write_json(self.repo.root / "projects" / slug / "analysis" / "words.json", {"words": []})
            return 0

        res = autopilot.run_until_gate(self.repo.root, None, fake, log=lambda *_: None)
        self.assertEqual(ran, [["ingest", "a", "--no-prompt"], ["ingest", "b", "--no-prompt"]])
        self.assertEqual(res["stopped"], "nothing safe left to run")
        self.assertEqual({i.kind for i in res["waiting"]}, {"plan"})       # Claude's turn now

    def test_a_failure_stops_the_run(self):
        res = autopilot.run_until_gate(self.repo.root, None, lambda argv: 3, log=lambda *_: None)
        self.assertEqual(len(res["ran"]), 1)
        self.assertIn("failed", res["stopped"])

    def test_a_step_that_changes_nothing_is_not_looped(self):
        calls = []
        res = autopilot.run_until_gate(self.repo.root, "a", lambda argv: calls.append(argv) or 0, log=lambda *_: None)
        self.assertEqual(len(calls), 2)
        self.assertIn("ran twice", res["stopped"])

    def test_dry_run_runs_nothing(self):
        res = autopilot.run_until_gate(self.repo.root, "a", lambda argv: self.fail("ran"), dry_run=True,
                                       log=lambda *_: None)
        self.assertEqual(res["ran"][0]["command"], "ingest a")

    def test_one_autopilot_at_a_time(self):
        with autopilot.lock(self.repo.root):
            with self.assertRaises(autopilot.Busy):
                with autopilot.lock(self.repo.root):
                    pass
        with autopilot.lock(self.repo.root):                   # released after use
            pass

    def test_watch_once(self):
        logs = []

        def fake(argv):
            _write_json(self.repo.root / "projects" / argv[1] / "analysis" / "words.json", {"words": []})
            return 0

        self.assertEqual(autopilot.watch(self.repo.root, fake, log=logs.append), 0)
        self.assertTrue(any("ran 2 step(s)" in line for line in logs))


class InsightsTests(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()
        self.addCleanup(self.repo.close)

    def test_a_gap_in_two_videos_becomes_a_build_task(self):
        for s in ("a", "b"):
            _write_json(self.repo.project(s) / "analysis" / "visuals.json", {"gaps": [{"need": "energy_peak"}]})
        _write_json(self.repo.project("c") / "analysis" / "visuals.json", {"gaps": [{"need": "map"}]})
        items = insights.attention(self.repo.root)
        self.assertEqual([i.kind for i in items], ["gap-energy_peak"])

    def test_a_qa_warning_in_two_videos_is_a_pipeline_weakness(self):
        for s in ("a", "b"):
            _write_json(self.repo.project(s) / "qa" / "qa_report.json",
                        {"findings": [{"check": "retention", "level": "warn"}, {"check": "spec", "level": "pass"}]})
        self.assertEqual([i.kind for i in insights.attention(self.repo.root)], ["qa-pattern-retention"])

    def test_failure_streaks_split_machine_from_pipeline(self):
        rows = [{"command": "render", "slug": "a", "ok": False, "error": "CUDA out of memory", "error_kind": "infrastructure"}] * 2 \
            + [{"command": "visuals", "slug": "b", "ok": False, "error": "bad id", "error_kind": "pipeline"}] * 2 \
            + [{"command": "qa", "slug": "a", "ok": False, "error": "x"}, {"command": "qa", "slug": "a", "ok": True}]
        got = {(s["command"], s["kind"]) for s in insights.failure_streaks(rows)}
        self.assertEqual(got, {("render", "infrastructure"), ("visuals", "pipeline")})

    def test_slow_steps_against_their_own_median(self):
        rows = [{"command": "render", "ok": True, "seconds": s} for s in (40, 42, 45, 41, 200)]
        self.assertEqual(insights.slow_steps(rows), [{"command": "render", "last": 200.0, "median": 41.5}])
        self.assertEqual(insights.slow_steps(rows[:3]), [])            # too few runs to judge

    def test_report_is_written(self):
        out, found = insights.write(self.repo.root)
        self.assertTrue(out.exists())
        self.assertIn("# Insights across every video", out.read_text(encoding="utf-8"))
        self.assertEqual(found["learning"]["ratings"], 0)


if __name__ == "__main__":
    unittest.main()
