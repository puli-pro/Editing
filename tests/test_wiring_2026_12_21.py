"""Wiring audit 2026-12-21: what the Dec 18-21 work left disconnected from a live `reels` run.

1. Word-anchored segment keyframes (Speech Design's punch, `plan/speech_cuts.py`) crashed every code path that worked
   out the framing without the word times: `plan build` died in `reels speech` on two-tutorials. Every caller of
   `plan_motion` now passes them.
2. The n09 bug: `reels visuals` gives a stage clip's segment a `lower_stage` window, and the layouts round then deleted
   it (it drops every auto layout it did not propose itself), so the clip had no window to play in.
"""
from __future__ import annotations

import ast
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "reels"


class WordAnchoredKeyframesTests(unittest.TestCase):
    def _seg(self):
        from reels.plan.schema import Resolved

        s = Resolved("a", "t.mp4", 0.0, 2.0, 1.0, None, [], "", "", 60)
        s.keyframes = {"zoom": [{"at": "start", "value": 1.0}, {"at": "w_0002", "value": 1.0},
                                {"at": {"word": "w_0002", "edge": "end"}, "value": 1.12}]}
        return s

    def test_a_word_key_needs_the_word_times(self):
        from reels.render.run import keyframe_motion

        with self.assertRaises(ValueError):
            keyframe_motion(self._seg(), 60, {})
        m = keyframe_motion(self._seg(), 60, {"w_0002": (0.8, 1.1)})
        self.assertIn("on", m["z"])

    def test_every_plan_motion_caller_passes_word_times(self):
        missing = []
        for path in SRC.rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) == "plan_motion":
                    if len(node.args) < 4 and not any(k.arg == "word_times" for k in node.keywords):
                        missing.append(f"{path.relative_to(SRC)}:{node.lineno}")
        self.assertEqual(missing, [], "plan_motion called without word times: a word-anchored keyframe would crash")


class StageLayoutTests(unittest.TestCase):
    PLAN = {
        "segments": [
            {"id": "a", "from_word": "w_0001", "to_word": "w_0050"},
            {"id": "bonus", "from_word": "w_0099", "to_word": "w_0119",
             "layout": {"mode": "lower_stage", "source": "auto"}},
            {"id": "c", "from_word": "w_0120", "to_word": "w_0150",
             "layout": {"mode": "lower_stage", "source": "auto"}},
        ],
        "inserts": [{"id": "n09-stage", "mode": "stage", "from_word": "w_0099", "to_word": "w_0109",
                     "source": "auto"}],
    }

    def test_stage_segments(self):
        from reels.plan.layouts import stage_segments

        self.assertEqual(stage_segments(self.PLAN), {"bonus"})

    def test_the_layouts_round_keeps_a_stage_window(self):
        from reels.plan.layouts import apply

        new, _ = apply(self.PLAN, {"segments": [], "held": []})
        by = {s["id"]: s for s in new["segments"]}
        self.assertEqual(by["bonus"]["layout"]["mode"], "lower_stage")      # the stage clip's window stays
        self.assertNotIn("layout", by["c"])                                 # an unrequested auto layout still goes

    def test_the_layouts_round_never_replaces_a_stage_window(self):
        from reels.plan.layouts import apply

        prop = {"segments": [{"id": "bonus", "layout": {"mode": "cutout_foreground", "source": "auto"}, "slots": [],
                              "reason": "x"}], "held": []}
        new, rep = apply(self.PLAN, prop)
        self.assertEqual({s["id"]: s for s in new["segments"]}["bonus"]["layout"]["mode"], "lower_stage")
        self.assertNotIn("bonus", rep["set"])


class TreatmentChoiceTests(unittest.TestCase):
    """3. `captions.style` (text_treatments.yaml) was only ever set by a preset or by hand: `reels style` now picks it."""

    def test_rules(self):
        from reels.plan.style import choose_treatment

        self.assertEqual(choose_treatment("screen-tutorial", None, [], "editorial")[0], "box")
        self.assertEqual(choose_treatment("personal-story", None, [], "editorial")[0], "shadow")
        self.assertEqual(choose_treatment("talking-head-explainer", "fast-punchy", [], "display")[0], "outline")
        self.assertEqual(choose_treatment("talking-head-explainer", None, ["dark_footage", "music_bed"], "editorial")[0],
                         "glow")
        self.assertIsNone(choose_treatment("talking-head-explainer", None, [], "editorial")[0])

    def test_every_rule_names_a_real_treatment(self):
        from reels.creative import check

        self.assertFalse([e for e in check() if "choose rule" in e])


class LockupTravelTests(unittest.TestCase):
    """4. Motion paths and `follow: face` were only reachable by hand: Speech Design now writes them on its lockups."""

    G = {"travel": {"follow_places": ["beside_face", "above_head", "around_head"], "path_gap_s": 8.0,
                    "paths": [{"when": {"arc": ["peak"]}, "move": "arc-in", "why": "x"}]}}

    def _c(self, t0, place, arc="peak", kinetic=None):
        d = {"place": place, "arc": arc, "why": "w", **({"kinetic": kinetic} if kinetic else {})}
        return {"dec": d, "entries": [{"id": f"e{t0}"}], "t0": t0, "p": {"job": "claim"}}

    def test_face_anchored_lockups_follow_the_head(self):
        from reels.plan.speech_design import travel

        cs = [self._c(1, "above_head"), self._c(2, "behind")]
        travel(cs, self.G, "mid")
        self.assertEqual(cs[0]["entries"][0]["follow"], "face")
        self.assertNotIn("follow", cs[1]["entries"][0])                     # behind the head never moves

    def test_paths_are_spaced_and_skip_kinetic_heroes(self):
        from reels.plan.speech_design import travel

        cs = [self._c(1, "chest"), self._c(4, "chest"), self._c(12, "chest", kinetic="count"), self._c(14, "chest")]
        travel(cs, self.G, "mid")
        self.assertEqual([c["entries"][0].get("move") for c in cs], ["arc-in", None, None, "arc-in"])

    def test_the_grammar_moves_are_insert_moves(self):
        from reels.project import load_yaml
        from reels.render import keyframes as kf

        g = load_yaml(SRC.parents[1] / "library" / "playbook" / "speech_grammar.yaml")
        for r in g["travel"]["paths"]:
            self.assertEqual(kf.moves()[r["move"]].get("for"), "insert", r["move"])


class UncaptionedSegmentTests(unittest.TestCase):
    """5. `captions: false` (a chant heard, not read) was lost by the per-format map the render and the Phrase Map use."""

    def test_every_format_hides_an_uncaptioned_segment(self):
        from reels.plan.schema import overrides_for

        plan = {"segments": [{"id": "a", "from_word": "w_0001", "to_word": "w_0002"},
                             {"id": "chant", "from_word": "w_0003", "to_word": "w_0004", "captions": False}],
                "word_overrides": {"w_0001": {"text": "Gang", "was": "x"}, "w_0004": {"text": "Bona", "was": "y"}}}
        for mode in ("tenglish", "te-mixed", "te-script", "english"):
            ov = overrides_for(plan, mode)
            self.assertEqual(ov["w_0003"], "", mode)
            self.assertEqual(ov["w_0004"], "Bona", mode)          # an explicit override still wins
            self.assertEqual(ov["w_0001"], "Gang", mode)


class FramedShapeTests(unittest.TestCase):
    """6. The film-clip `framed` layout was only reachable by hand: `reels layouts` now proposes it from the probe."""

    def _s(self, sid, src):
        from types import SimpleNamespace

        return SimpleNamespace(id=sid, source=src)

    def test_shape(self):
        from reels.plan.layouts import shape

        probes = {"sq.mp4": {"width": 720, "height": 720}, "tall.mp4": {"width": 2160, "height": 3840},
                  "wide4k.mp4": {"width": 3840, "height": 2160}}
        segs = [self._s("a", "sq.mp4"), self._s("b", "tall.mp4"), self._s("c", "wide4k.mp4")]
        self.assertEqual([p["id"] for p in shape(segs, probes, [])], ["a"])          # soft square: framed
        self.assertEqual([p["id"] for p in shape(segs, probes, ["edited_source"])], ["a", "c"])   # a film scene too
        # square card fits [270, 1320] at 1050x1050: centre = (270 + 1050 / 2) / 1920 = 0.4141
        sq_lay = shape(segs, probes, [])[0]["layout"]
        self.assertEqual(sq_lay["mode"], "framed")
        self.assertEqual(sq_lay["source"], "auto")
        self.assertAlmostEqual(sq_lay["speaker"]["y"], (270 + 1050 / 2) / 1920, places=3)
        # wide 16:9 card expands edge-to-edge (1080x608) and centres inside [270, 1320]
        wide_lay = shape([self._s("c", "wide4k.mp4")], probes, ["edited_source"])[0]["layout"]
        self.assertAlmostEqual(wide_lay["speaker"]["y"], (490 + 608 / 2) / 1920, places=3)


class FootageSeamTests(unittest.TestCase):
    """7. QA's grade-seam row blamed the grade for a light change the film itself makes at a picture-only cut."""

    def test_a_light_change_in_the_source_is_the_footage(self):
        import subprocess
        import tempfile

        from reels.ff import tool
        from reels.qa.framecheck import footage_seams

        with tempfile.TemporaryDirectory() as d:
            raw = Path(d) / "raw"
            raw.mkdir()
            subprocess.run([tool("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "color=c=0x202020:s=64x64:r=30:d=1",
                            "-f", "lavfi", "-i", "color=c=0xC0C0C0:s=64x64:r=30:d=1", "-filter_complex",
                            "[0:v][1:v]concat=n=2:v=1[v]", "-map", "[v]", "-pix_fmt", "yuv420p", str(raw / "t.mp4")],
                           check=True)
            info = {"segments": [{"id": "a", "source": "t.mp4", "start": 0.0, "end": 1.0},
                                 {"id": "b", "source": "t.mp4", "start": 1.0, "end": 2.0},
                                 {"id": "c", "source": "t.mp4", "start": 1.5, "end": 2.0}]}
            seams = [{"cut": "a->b", "frame": 30, "step": 150.0, "baseline": 1.0},
                     {"cut": "b->c", "frame": 45, "step": 30.0, "baseline": 1.0}]
            self.assertEqual([s["cut"] for s in footage_seams(seams, info, raw)], ["a->b"])


class AuthoredFootageTests(unittest.TestCase):
    """8. A film scene's night was lifted and its camera move steadied: finished footage keeps its light and camera."""

    def test_finished_footage_defaults(self):
        from reels.enhance import config as cf

        plain, film = cf.settings(), cf.settings(signals={"finished_footage"})
        self.assertEqual(plain["color"]["correct"], "auto")
        self.assertEqual(film["color"]["correct"], "off")
        self.assertEqual(film["stabilize"]["mode"], "off")
        self.assertEqual(film["audio"], plain["audio"])                 # the sound chain still applies

    def test_the_brief_still_wins(self):
        from reels.enhance import config as cf

        got = cf.settings(brief={"enhance": {"stabilize": {"mode": "on"}}}, signals={"edited_source"})
        self.assertEqual(got["stabilize"]["mode"], "on")


class CropFieldTests(unittest.TestCase):
    """9. The framed card's crop passed `fit` by position; the enhancement stage then added `shake` in front of it, so a
    framed clip was stretched to 9:16 instead of fitted, and crashed once steadying was off."""

    def test_no_crop_passes_its_optional_fields_by_position(self):
        bad = []
        for path in SRC.rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "Crop" and len(node.args) > 6:
                    bad.append(f"{path.relative_to(SRC)}:{node.lineno}")
        self.assertEqual(bad, [])

    def test_a_fitted_crop_has_no_shake(self):
        from reels.render.graph import Crop, crop_filter

        c = Crop(720, 720, 0, 0, fit=True)
        self.assertEqual((c.shake, c.fit), ((), True))
        self.assertTrue(crop_filter(c).startswith("crop=720:720"))


class LightChangeTests(unittest.TestCase):
    """10. The change-density and retention rows ignored a light change the footage makes itself."""

    def test_a_light_change_counts_as_a_visual_change(self):
        from reels.qa.checks import annotate_light, visual_changes

        info = {"segments": [{"id": "a", "source": "t.mp4", "start": 10.0, "end": 20.0, "zoom": 1.0, "crop": {}}]}
        doc = {"takes": {"t.mp4": {"video": {"scenes": [{"start": 0.0, "kind": "start"}, {"start": 14.6, "kind": "light"},
                                                        {"start": 25.0, "kind": "light"}]}}}}
        annotate_light(info, doc)
        self.assertEqual(info["segments"][0]["light_changes"], [4.6])
        self.assertIn(4.6, visual_changes(info))


if __name__ == "__main__":
    unittest.main()
