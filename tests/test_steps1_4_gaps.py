"""The gaps the review of steps 1, 2 and 4 found (2026-12-13): each one closed and pinned here."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from reels.plan import asr_fix, build, fingerprints as F
from reels.project import Project

INSERT = {"id": "a", "template": "title-header", "file": "inserts/a.mov", "from_word": "w_0001", "to_word": "w_0002",
          "data": {"text": "3 settings", "at": "w_0002"}}


def project(plan: dict | None = None, brief: str = "preset: editorial\n") -> Project:
    root = Path(tempfile.mkdtemp())
    (root / "analysis").mkdir()
    (root / "inserts").mkdir()
    (root / "analysis" / "words.json").write_text('{"words": []}', encoding="utf-8")
    (root / "brief.yaml").write_text(brief, encoding="utf-8")
    (root / "edit_plan.json").write_text(json.dumps(plan or {}), encoding="utf-8")
    return Project("p", root)


class GraphicStampTests(unittest.TestCase):
    def setUp(self):
        self.p = project({"inserts": [INSERT]})
        (self.p.root / "inserts" / "a.mov").write_bytes(b"one")
        self.ctx = F.insert_context(self.p.root, INSERT, 2.0, {"w_0002": 0.4})

    def test_a_graphic_drawn_before_stamps_is_reported_not_passed_silently(self):
        stale, unstamped = F.check_inserts(self.p.root, {"inserts": [INSERT]}, {"a": self.ctx})
        self.assertEqual((stale, unstamped), ([], ["a"]))

    def test_what_draws_a_graphic_besides_its_entry_makes_it_stale(self):
        F.stamp_insert(self.p.root, INSERT, self.ctx)
        plan = {"inserts": [INSERT]}
        self.assertEqual(F.check_inserts(self.p.root, plan, {"a": self.ctx}), ([], []))
        # a cut inside its word window: the same words, a shorter graphic
        shorter = F.insert_context(self.p.root, INSERT, 1.6, {"w_0002": 0.4})
        self.assertIn("word window", F.check_inserts(self.p.root, plan, {"a": shorter})[0][0][1])
        # the timed word now plays later
        later = F.insert_context(self.p.root, INSERT, 2.0, {"w_0002": 0.7})
        self.assertIn("words play", F.check_inserts(self.p.root, plan, {"a": later})[0][0][1])
        # `reels look` measured a new theme
        (self.p.analysis / "look.json").write_text('{"accent": "#FF6A00"}', encoding="utf-8")
        relooked = F.insert_context(self.p.root, INSERT, 2.0, {"w_0002": 0.4})
        self.assertIn("look", F.check_inserts(self.p.root, plan, {"a": relooked})[0][0][1])

    def test_an_older_stamp_without_context_is_still_judged_on_its_entry(self):
        F.stamp_insert(self.p.root, INSERT)
        self.assertEqual(F.check_inserts(self.p.root, {"inserts": [INSERT]}, {"a": self.ctx}), ([], []))
        changed = {"inserts": [{**INSERT, "data": {"text": "4 settings", "at": "w_0002"}}]}
        self.assertEqual(F.check_inserts(self.p.root, changed, {"a": self.ctx})[0], [("a", "its plan entry")])


class TranscriptTests(unittest.TestCase):
    def test_a_plan_written_against_another_transcript_is_refused(self):
        p = project()
        now = F.transcript_hash(p)
        self.assertEqual(F.transcript_check(p, {"transcript": now}), ([], []))
        errors, _ = F.transcript_check(p, {"transcript": "0" * 64})
        self.assertTrue(errors and now in errors[0])
        errors, warnings = F.transcript_check(p, {})
        self.assertEqual(errors, [])
        self.assertIn("transcript", warnings[0])

    def test_build_records_the_transcript_and_fixes_spelling_before_the_story_draft(self):
        p = project({"segments": []})
        calls = []
        out = build.build(p, lambda argv: calls.append(argv[0]) or 0, log=lambda *_: None)
        self.assertTrue(out["converged"])
        self.assertLess(calls.index("asr-fix"), calls.index("story"))
        self.assertLess(calls.index("asr-fix"), calls.index("prosody"))
        self.assertEqual(json.loads(p.plan_path.read_text(encoding="utf-8"))["transcript"], F.transcript_hash(p))

    def test_render_inputs_cover_the_music_bed(self):
        p = project()
        self.assertIn("music music/bed.wav", F.render_inputs(p, {"music": {"file": "music/bed.wav"}}))


class MisheardOnScreenTests(unittest.TestCase):
    def test_a_heard_spelling_is_found_in_a_graphics_text(self):
        fixes = [{"id": "w_0007", "was": "డిస్కోన్", "text": "discount", "level": "ask"},
                 {"id": "w_0009", "was": "app", "text": "up", "level": "auto"}]
        ins = [{"id": "g", "template": "stat-split", "data": {"label": "Zero డిస్కోన్ fee", "at": "w_0007"}},
               {"id": "h", "template": "search-pill", "data": {"text": "apply now"}},
               {"id": "stage", "template": None, "data": {"text": "app"}}]
        hits = asr_fix.on_screen(ins, fixes)
        self.assertEqual([(h["insert"], h["word"]) for h in hits], [("g", "w_0007")])

    def test_a_word_fixed_after_its_graphic_was_planned_is_still_caught(self):
        p = project(brief="speech_language: en\n")
        words = [SimpleNamespace(id="w_0001", text="cloud"), SimpleNamespace(id="w_0002", text="code")]
        plan = {"word_overrides": {"w_0001": {"text": "Claude", "was": "cloud"},
                                   "w_0002": {"text": "Code", "was": "code"}},
                "inserts": [{"id": "t", "template": "title-header", "data": {"text": "cloud code tips"}}]}
        segs = [SimpleNamespace(word_ids=["w_0001", "w_0002"])]
        hits = asr_fix.unconfirmed_on_screen(p, plan, segs, words)
        self.assertEqual([(h["insert"], h["word"], h["level"]) for h in hits], [("t", "w_0001", "fixed")])
        self.assertIn("Claude", hits[0]["message"])


class EngineCoverageTests(unittest.TestCase):
    def test_every_picture_and_moment_the_planners_place_is_one_the_engine_can_refuse(self):
        from reels.paths import find_repo_root
        from reels.project import load_yaml
        from reels.refs import techniques as tq

        repo = find_repo_root()
        items = tq.load()
        bound = {(t.get("apply") or {}).get("insert_template") for t in items}
        caps = load_yaml(repo / "library" / "capabilities.yaml") or {}
        drawn = {c["template"] for c in caps.values() if isinstance(c, dict) and c.get("template")}
        self.assertEqual(sorted(drawn - bound), [])
        moments = set((load_yaml(repo / "library" / "moments.yaml") or {}).keys())
        self.assertEqual(sorted(moments - {(t.get("apply") or {}).get("moment") for t in items}), [])
        self.assertEqual(tq.validate(items)[0], [])

    def test_an_on_demand_technique_the_plan_does_not_use_is_not_a_warning(self):
        from reels.refs import techniques as tq

        items = tq.load()
        recipe = {"chosen": [{"id": "graphics-flow-diagram", "name": "flow"}, {"id": "graphics-ui-demo", "name": "ui"}]}
        lines = tq.check(items, {"segments": [], "inserts": []}, {}, {"signals": {}}, recipe)["lines"]
        text = " ".join(l for _, l in lines)
        self.assertNotIn("graphics-flow-diagram", text)
        self.assertIn("graphics-ui-demo", text)


class PacingPunchTests(unittest.TestCase):
    def test_without_punch_ins_new_ideas_hold_but_the_hold_limit_still_moves_the_frame(self):
        from reels.plan import pacing as P
        from tests.test_phase17 import PacingTests as PT

        w, segs, story, pros = PT().build(PT.S6, roles=["hook", "claim", "step", "step", "step", "cta"], step=1.0, gap=0.1)
        on = P.plan(segs, w, story, pros, max_hold=6.0)
        off = P.plan(segs, w, story, pros, max_hold=6.0, punches=False)
        self.assertTrue([o for o in on["segments"] if o["kind"] in ("topic", "jump") and o["changed"]])
        self.assertFalse([o for o in off["segments"] if o["kind"] in ("topic", "jump") and o["changed"]])
        rests = [o for o in off["segments"] if o["kind"] == "rest"]
        self.assertTrue(rests, "the hold limit must still move the framing")
        for o in off["segments"]:                               # every reason says what really happens
            if o["kind"] in ("topic", "jump"):
                self.assertIn("holds", o["reason"])
            if o["kind"] == "rest":
                self.assertIn(f"{o['zoom']:g}", o["reason"])


if __name__ == "__main__":
    unittest.main()
