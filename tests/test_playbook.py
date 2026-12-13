"""Playbook (library/playbook): schema, format and spine suggestions; the flash-safety and opening-line checks."""

import unittest
from pathlib import Path

import numpy as np

from reels.qa import framecheck as fc
from reels.qa import story as S
from reels.refs import playbook as pb
from reels.refs import resources as rs
from reels.refs import techniques as tq

REPO = Path(__file__).resolve().parents[1]


def suggest(*signals):
    return pb.suggest(pb.load(REPO), {"slug": "t", "signals": {s: 1 for s in signals}})


class PlaybookTests(unittest.TestCase):
    def test_the_playbook_is_valid(self):
        book = pb.load(REPO)
        self.assertEqual(pb.validate(book, tq.load(REPO), REPO), [])
        self.assertGreaterEqual(len(book["formats"]), 10)
        self.assertGreaterEqual(len(book["structures"]), 9)
        self.assertGreaterEqual(len(book["hooks"]), 10)
        self.assertTrue((REPO / "library" / "playbook" / "decision_policy.md").exists())

    def test_validate_catches_bad_entries(self):
        book = pb.load(REPO)
        book["formats"] = [dict(book["formats"][0], preset="no-such-preset",
                                detect={"any": ["not_a_signal"]}, prefer=["no-such-technique"])]
        book["structures"] = [dict(book["structures"][0], beats=[{"role": "intro", "purpose": "x"}])]
        errors = "\n".join(pb.validate(book, tq.load(REPO), REPO))
        for bit in ("no-such-preset", "not_a_signal", "no-such-technique", "intro"):
            self.assertIn(bit, errors)

    def test_formats_follow_the_footage(self):
        self.assertEqual(suggest("tutorial_steps")["format"]["id"], "screen-tutorial")
        self.assertEqual(suggest("story", "story_payoff")["format"]["id"], "personal-story")
        self.assertEqual(suggest("list_content", "fast_speech")["format"]["id"], "high-energy-list")
        self.assertEqual(suggest()["format"]["id"], "clean-talking-head")

    def test_a_format_can_bring_a_different_preset(self):
        # Not one house style: an energetic list reaches for the caps preset, a story for the calm one.
        self.assertEqual(suggest("list_content", "fast_speech")["format"]["preset"], "high-energy")
        self.assertEqual(suggest("story", "story_payoff")["format"]["preset"], "calm-story")

    def test_three_distinct_spines_and_a_pacing_mode(self):
        for signals in [(), ("tutorial_steps",), ("story",), ("list_content", "fast_speech")]:
            s = suggest(*signals)
            ids = [x["id"] for x in s["spines"]]
            self.assertEqual(len(ids), 3, signals)
            self.assertEqual(len(set(ids)), 3, signals)
            self.assertTrue(s["pacing"], signals)
        self.assertIn("hook-proof-steps-payoff", [x["id"] for x in suggest("tutorial_steps")["spines"]])

    def test_markdown_names_the_choice_to_make(self):
        md = pb.markdown(suggest("story"))
        self.assertIn("Three story spines", md)
        self.assertIn("decision_policy.md", md)

    def test_spine_technique_is_built(self):
        t = next(t for t in tq.load(REPO) if t["id"] == "structure-three-spine-choice")
        self.assertEqual(t["status"], "built")

    def test_new_rules_cite_known_resources(self):
        rules = {r["id"] for r in rs.load_rules(REPO)}
        for rid in ("flash-safety", "one-emphasis-system-per-phrase", "one-primary-motion-per-beat",
                    "font-glyph-coverage", "render-manifest"):
            self.assertIn(rid, rules)
        self.assertEqual(rs.validate(rs.load(REPO), rs.load_rules(REPO), tq.load(REPO)), [])


def frames(values, size=32):
    """Grey frames (n, h, w) uint8 from a per-frame brightness list."""
    return np.stack([np.full((size, size), v, dtype=np.uint8) for v in values])


class FlashSafetyTests(unittest.TestCase):
    def test_full_frame_strobe_fails(self):
        f = fc.check_flash_safety(frames([0, 255] * 30), fps=30)
        self.assertEqual(f.level, "fail")

    def test_one_flash_passes(self):
        f = fc.check_flash_safety(frames([20] * 10 + [255] * 2 + [20] * 18), fps=30)
        self.assertEqual(f.level, "pass")

    def test_slow_fade_is_not_a_flash(self):
        f = fc.check_flash_safety(frames(np.linspace(0, 255, 60).astype(np.uint8)), fps=30)
        self.assertEqual(fc.flash_rate(frames(np.linspace(0, 255, 60).astype(np.uint8)), 30)[0], 0)
        self.assertEqual(f.level, "pass")

    def test_small_corner_flash_passes(self):
        g = frames([20] * 60)
        g[1::2, :6, :6] = 255                      # a small graphic blinking in one corner
        self.assertEqual(fc.check_flash_safety(g, fps=30).level, "pass")

    def test_half_frame_strobe_fails(self):
        g = frames([20] * 60)
        g[1::2, :, :16] = 255
        self.assertEqual(fc.check_flash_safety(g, fps=30).level, "fail")

    def test_bright_to_bright_is_not_a_flash(self):
        # Both states above the dark limit: a change in white, not a general flash.
        self.assertEqual(fc.check_flash_safety(frames([235, 255] * 30), fps=30).level, "pass")


def hook(claim, **kw):
    return {"nodes": [dict({"id": "n01", "role": "hook", "claim": claim}, **kw)]}


class OpeningLineTests(unittest.TestCase):
    def test_weak_openers_warn(self):
        for claim in ("In this video I will show you three tricks", "Ee video lo meeku cheptanu", "12/05", "500"):
            self.assertEqual(S.check_opening_line(hook(claim))[0].level, "warn", claim)

    def test_a_specific_line_passes(self):
        f = S.check_opening_line(hook("I cut my grocery bill in half with one change to how I shop"))[0]
        self.assertEqual(f.level, "pass")

    def test_a_long_hook_warns_by_word_ids(self):
        f = S.check_opening_line(hook("long", from_word="w_0001", to_word="w_0030"))[0]
        self.assertEqual(f.level, "warn")
        self.assertEqual(f.data["words"], 30)

    def test_no_hook_no_finding(self):
        self.assertEqual(S.check_opening_line({"nodes": [{"id": "n01", "role": "claim", "claim": "x"}]}), [])


class FormatSteeringTests(unittest.TestCase):
    """The playbook's format is an input to the Compatibility Engine, not only advice."""

    ENERGETIC_LIST = {"list_content": 1, "fast_speech": 1, "energetic_voice": 1}

    def captions(self, signals, fmt="auto"):
        r = tq.select(tq.load(REPO), {"signals": signals, "duration_s": 40}, repo=REPO, fmt=fmt)
        return r, [c["id"] for c in r["chosen"] if c["category"] == "caption"]

    def test_an_energetic_list_gets_caps_captions(self):
        r, caps = self.captions(self.ENERGETIC_LIST)
        self.assertEqual(r["format"]["id"], "high-energy-list")
        self.assertIn("caption-caps-chunks", caps)
        self.assertNotIn("caption-small-sentence-case", caps)      # the format's pick won the slot
        self.assertTrue(next(c for c in r["chosen"] if c["id"] == "caption-caps-chunks")["format_pick"])

    def test_without_a_format_the_core_default_stays(self):
        _, caps = self.captions(self.ENERGETIC_LIST, fmt=None)
        self.assertIn("caption-small-sentence-case", caps)

    def test_a_format_leaves_out_what_it_avoids(self):
        steer = pb.steer(pb.format_by_id(pb.load(REPO), "high-energy-list"))
        steer["avoid"] = ["caption-pop-in"]
        r, caps = self.captions(self.ENERGETIC_LIST, fmt=steer)
        self.assertNotIn("caption-pop-in", caps)
        left = next(x for x in r["left_out"] if x["id"] == "caption-pop-in")
        self.assertEqual(left["stage"], "format")

    def test_the_planner_can_fix_the_format(self):
        import json
        import tempfile
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as d:
            project = SimpleNamespace(analysis=Path(d))
            prof = {"signals": self.ENERGETIC_LIST}
            self.assertEqual(pb.format_for(prof, project, REPO)["id"], "high-energy-list")
            (Path(d) / "format.json").write_text(json.dumps({"format": "premium-editorial"}))
            self.assertEqual(pb.format_for(prof, project, REPO)["id"], "premium-editorial")
            (Path(d) / "format.json").write_text(json.dumps({"format": "none"}))
            self.assertIsNone(pb.format_for(prof, project, REPO))


class FrameSnapTests(unittest.TestCase):
    def test_snap_and_half_open_window(self):
        from reels.plan.schema import frame_snap, frame_window

        self.assertAlmostEqual(frame_snap(2.6), 2.6)
        self.assertAlmostEqual(frame_snap(2.6 - 1e-6), 2.6)              # a hair early still lands on its frame
        self.assertAlmostEqual(frame_snap(2.62), 2.6)
        a, b, expr = frame_window(2.6, 5.1)
        self.assertEqual(expr, "gte(t,2.5833)*lt(t,5.0833)")
        a, b, _ = frame_window(1.0, 1.0)
        self.assertAlmostEqual(b - a, 1 / 30)                             # never an empty window


class GlyphTests(unittest.TestCase):
    def test_bundled_fonts_cover_latin_and_telugu(self):
        from reels.qa import glyphs

        cov = glyphs.coverage(REPO / "fonts")
        self.assertEqual(glyphs.missing("Hello నమస్కారం 123", cov), [])
        self.assertEqual(glyphs.missing("₹500 😀", cov), ["₹", "😀"])

    def test_check_reads_the_caption_file(self):
        import tempfile

        from reels.qa import glyphs

        with tempfile.TemporaryDirectory() as d:
            ass = Path(d) / "c.ass"
            ass.write_text("[Events]\nDialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,{\\b1}SAVE \\N₹500\n", encoding="utf-8")
            f = glyphs.check_glyph_coverage(ass, REPO / "fonts")[0]
            self.assertEqual(f.level, "fail")
            self.assertIn("U+20B9", f.message)
            ass.write_text("[Events]\nDialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,{\\b1}SAVE 500\n", encoding="utf-8")
            self.assertEqual(glyphs.check_glyph_coverage(ass, REPO / "fonts")[0].level, "pass")


class ReleaseTests(unittest.TestCase):
    def test_release_call(self):
        cl = pb.load(REPO)["checklist"]
        r = pb.release([{"check": "flash safety", "level": "fail", "message": "x"}], cl)
        self.assertEqual(r["status"], "blocked")
        self.assertEqual(r["blockers"][0]["severity"], "blocker")
        self.assertEqual(r["blockers"][0]["item"], "flash-safety")
        r = pb.release([{"check": "opening line", "level": "warn", "message": "y"}], cl)
        self.assertEqual(r["status"], "needs_review")
        self.assertTrue(r["human"])                                       # claims and licences stay human checks

    def test_every_checklist_finding_is_a_real_check(self):
        import re

        names = set()
        for f in (REPO / "src" / "reels" / "qa").glob("*.py"):
            names |= set(re.findall(r'Finding\(\s*"([^"]+)"', f.read_text(encoding="utf-8")))
        unknown = {n for c in pb.load(REPO)["checklist"] for n in c.get("findings") or [] if n not in names}
        self.assertEqual(unknown, {"cover crop"} & unknown, unknown)      # cover crop is logged by `reels cover`


class PurposeAndSoundTests(unittest.TestCase):
    def test_purpose_is_validated_and_filled_for_auto_inserts(self):
        from reels.plan import inserts as ins

        self.assertEqual(ins.purpose_for("turn"), "reveal")
        self.assertEqual(ins.purpose_for("claim", "contrast"), "compare")
        self.assertIn("explain", ins.EFFECT_PURPOSES)

    def test_the_reveal_keeps_the_loudest_sound(self):
        from reels.plan.inserts import Insert
        from reels.plan.sound import REVEAL_HEADROOM_DB, beat_cues

        a = Insert("a", "f", 1, 3, .5, .5, 1, "r", purpose="reveal")
        b = Insert("b", "f", 5, 8, .5, .5, 1, "r")
        cues, notes = beat_cues([a, b], ["pop", "whoosh.short"], -10, {}, [])
        g = {c.id: c.gain_db for c in cues}
        self.assertLessEqual(g["beat-b-in"], g["beat-a-in"] - REVEAL_HEADROOM_DB)
        self.assertTrue(any("reveal" in n for n in notes))


class ManifestAndCoverTests(unittest.TestCase):
    def test_render_manifest_records_versions_and_fallbacks(self):
        from reels.render.run import render_manifest

        m = render_manifest(REPO, {"preset": "editorial", "platform": "reels"}, {"grade": "auto"},
                            {"loudness": {"integrated_lufs": -14}},
                            {"duration": 3.0, "behind": [{"id": "b1", "fallback_reason": "no matte"}],
                             "captions_ass": "c.ass"})
        self.assertEqual(m["renderer"]["hyperframes"], "0.10.34")
        self.assertEqual(m["profiles"]["preset"], "editorial")
        self.assertEqual(m["fallbacks_used"], [{"what": "behind text b1", "why": "no matte"}])
        self.assertIn("NotoSansTelugu-Bold.ttf", m["fonts"])

    def test_cover_grid_crop(self):
        from reels.render.cover import grid_problems

        self.assertEqual(grid_problems(300, 260), [])
        self.assertTrue(grid_problems(150, 200))                         # above the 3:4 crop
        self.assertTrue(grid_problems(300, 200, (300, 100, 700, 600)))   # the face cut at the top


if __name__ == "__main__":
    unittest.main()
