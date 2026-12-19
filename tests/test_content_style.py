"""Content-aware style, brief wiring, wider story roles, caption motion, glyph fallbacks and the stock fetcher."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from reels.asr.base import Word
from reels.paths import find_repo_root
from reels.plan import brief_check, fetch, story
from reels.plan import style as sty
from reels.project import load_yaml
from reels.refs import playbook as pbk
from reels.refs.profile import brief_signals, direction

REPO = find_repo_root()
PB = pbk.load(REPO)
PRESETS = {p.stem for p in (REPO / "presets").glob("*.yaml")}
DOCS = {p.stem: load_yaml(p) or {} for p in (REPO / "presets").glob("*.yaml")}
PHONE = {"a.mp4": {"width": 1080, "height": 1920, "rotation": 0}}


def W(i: int, text: str) -> Word:
    return Word(f"w_{i:04d}", text, i * 0.4, i * 0.4 + 0.3, 0.9, "s_001")


class StyleDecision(unittest.TestCase):
    def test_fast_list_gets_a_punchy_style(self):
        sig = {"list_content": "", "fast_speech": "", "energetic_voice": "", "latin_only": ""}
        d = sty.decide(sig, PB, PRESETS, prosody={"median_wps": 3.6}, probe=PHONE, preset_docs=DOCS)
        self.assertTrue(d["taste"])
        self.assertEqual(d["mode"], "fast-punchy")
        self.assertEqual(d["preset"], "high-energy")
        cap = d["style"]["captions"]
        self.assertEqual(cap["animation"], "punch")
        self.assertEqual(cap["font_latin"]["file"], "Montserrat-ExtraBold.ttf")
        self.assertLessEqual(cap["words_per_card"][-1], 2)
        self.assertEqual(sty.validate(d["style"], REPO), [])

    def test_calm_premium_tone_gets_a_quiet_style(self):
        sig = {"calm_speech": "", "calm_footage": "", "tone_premium": "", "tone_calm": "", "latin_only": ""}
        d = sty.decide(sig, PB, PRESETS, prosody={"median_wps": 1.8}, probe=PHONE, preset_docs=DOCS)
        self.assertEqual(d["mode"], "reflective-premium")
        cap = d["style"]["captions"]
        self.assertIn(cap["animation"], ("focus", "fade"))
        self.assertEqual(cap["font_latin"]["file"], "Inter-SemiBold.ttf")
        self.assertGreaterEqual(cap["words_per_card"][-1], 3)
        self.assertLessEqual(d["style"]["punch_in"]["zoom"][1], 1.1)

    def test_two_videos_get_two_styles(self):
        a = sty.decide({"list_content": "", "fast_speech": ""}, PB, PRESETS, probe=PHONE, preset_docs=DOCS)
        b = sty.decide({"story": "", "calm_speech": "", "many_pauses": ""}, PB, PRESETS, probe=PHONE, preset_docs=DOCS)
        self.assertNotEqual(a["style"]["captions"], b["style"]["captions"])

    def test_brief_preset_keeps_taste_and_still_fits(self):
        d = sty.decide({"music_bed": "", "low_resolution": ""}, PB, PRESETS, brief={"preset": "editorial"},
                       probe={"a.mp4": {"width": 720, "height": 1280}}, base=DOCS["editorial"], preset_docs=DOCS)
        self.assertFalse(d["taste"])
        self.assertEqual(d["preset"], "editorial")
        self.assertNotIn("captions", d["style"])
        self.assertEqual(d["style"]["punch_in"]["zoom"], [1.0, 1.1])        # 720 px source: soft past 10 %
        self.assertEqual(d["style"]["sfx"]["level_db"], -6)                 # under a music bed

    def test_telugu_script_never_forces_serif(self):
        d = sty.decide({"calm_speech": "", "tone_premium": "", "lang_telugu": ""}, PB, PRESETS,
                       caption_mode="te-mixed", probe=PHONE, preset_docs=DOCS)
        self.assertNotEqual(d["style"]["captions"]["emphasis_style"], "serif")

    def test_beginner_audience_reads_every_word(self):
        d = sty.decide({"tutorial_steps": "", "audience_beginner": ""}, PB, PRESETS, probe=PHONE, preset_docs=DOCS)
        self.assertEqual(d["style"]["captions"]["display"], "full")

    def test_effective_merges_over_the_preset(self):
        eff = sty.effective(DOCS["editorial"], {"style": {"captions": {"animation": "fade"}}})
        self.assertEqual(eff["captions"]["animation"], "fade")
        self.assertEqual(eff["captions"]["colour"], DOCS["editorial"]["captions"]["colour"])
        self.assertEqual(DOCS["editorial"]["captions"]["animation"], "pop")   # the preset itself is untouched

    def test_validate_rejects_unknown_keys_and_values(self):
        errs = sty.validate({"captions": {"animation": "wobble", "words_per_card": [1, 6]}, "colour": "#fff"}, REPO)
        self.assertEqual(len(errs), 3)

    def test_manual_style_is_never_touched(self):
        plan = {"preset": "editorial", "style_source": "manual", "style": {"captions": {"animation": "none"}}}
        new, notes = sty.apply(plan, {"taste": True, "preset": "high-energy", "style": {}})
        self.assertIs(new, plan)
        self.assertIn("manual", notes[0])

    def test_every_pacing_mode_has_a_valid_style(self):
        for m in PB["modes"]:
            self.assertIn("style", m, m["id"])
            self.assertEqual(sty.validate({k: v for k, v in m["style"].items() if k != "sfx"}, REPO), [], m["id"])


class BriefWiring(unittest.TestCase):
    def test_tone_audience_and_cta_become_signals(self):
        s = brief_signals({"tone": "Warm and honest", "audience": "students new to UPI", "call_to_action": "Save this",
                           "must_keep": ["zero fee"]})
        self.assertEqual(set(s), {"tone_calm", "audience_beginner", "has_cta", "has_must_keep"})
        self.assertEqual(brief_signals({"tone": "", "audience": ""}), {})

    def test_tone_nudges_energy_one_step(self):
        self.assertEqual(direction({"tone_energetic": ""})["energy"], 3)
        self.assertEqual(direction({"tone_calm": ""})["energy"], 1)
        self.assertIn("cinematic", direction({"tone_premium": ""})["registers"])

    def test_must_keep_line_cut_is_an_error(self):
        words = [W(i, t) for i, t in enumerate("so the transfer fee is zero for students today".split())]
        seg_all = SimpleNamespace(word_ids=[w.id for w in words])
        seg_cut = SimpleNamespace(word_ids=[w.id for w in words[:2]])
        brief = {"must_keep": ["the transfer fee is zero"]}
        self.assertEqual(brief_check.must_keep_check(brief, words, [seg_all]), ([], []))
        errs, _ = brief_check.must_keep_check(brief, words, [seg_cut])
        self.assertEqual(len(errs), 1)
        _, warns = brief_check.must_keep_check({"must_keep": ["never said"]}, words, [seg_all])
        self.assertEqual(len(warns), 1)

    def test_must_keep_survives_a_misheard_word(self):
        words = [W(i, t) for i, t in enumerate("the transfer phi is zero".split())]
        self.assertEqual(brief_check.locate("the transfer fee is zero", words), (0, 4))


class StoryRoles(unittest.TestCase):
    def test_wider_roles_read_as_core_roles(self):
        self.assertIn("payoff", story.ROLES)
        self.assertEqual(story.core_role("payoff"), "proof")
        self.assertEqual(story.core_role("step"), "step")

    def test_brief_cta_marks_the_idea(self):
        g = {"nodes": [{"id": "n01", "role": "hook", "claim": "three apps", "start": 0},
                       {"id": "n02", "role": "claim", "claim": "first one is great", "start": 3},
                       {"id": "n03", "role": "claim", "claim": "save this reel for later", "start": 9}]}
        out = story.apply_brief(g, {"call_to_action": "Save this reel", "tone": "warm"})
        self.assertEqual(out["nodes"][2]["role"], "cta")
        self.assertEqual(out["brief"], {"tone": "warm", "call_to_action": "Save this reel"})


class CaptionMotion(unittest.TestCase):
    def test_every_animation_is_drawable(self):
        from reels.render.captions_ass import CARD_IN

        self.assertEqual(set(CARD_IN), set(sty.CARD_ANIMATIONS))
        self.assertIn(r"\fad", CARD_IN["fade"])

    def test_rupee_falls_back_to_text(self):
        from reels.qa.glyphs import safe_text

        self.assertEqual(safe_text("₹500", {ord("R"), ord("s")}), "Rs 500")
        self.assertEqual(safe_text("₹500", {ord("₹")}), "₹500")


class PacingPunch(unittest.TestCase):
    def test_punch_respects_the_style_cap(self):
        from reels.plan import pacing as pc

        words = [W(i, "word") for i in range(30)]
        segs = [SimpleNamespace(id=f"s{k}", word_ids=[w.id for w in words[k * 10:(k + 1) * 10]], source="a",
                                start=k * 4.0, end=k * 4.0 + 4.0, duration=4.0) for k in range(3)]
        self.assertLessEqual(pc.plan(segs, words, None, punch_max=1.1)["punch"], 1.1)


class StockFetch(unittest.TestCase):
    def _project(self, allow: bool):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "analysis").mkdir()
        (tmp / "brief.yaml").write_text(f"visuals: {{allow_web_media: {str(allow).lower()}}}\n", encoding="utf-8")
        (tmp / "analysis" / "visuals.json").write_text(json.dumps({
            "items": [{"node": "n03", "start": 4.0, "end": 9.0}],
            "requests": [{"node": "n03", "tier": 3, "kind": "stock_media", "queries": ["battery", "phone"],
                          "status": "allowed by brief"}]}), encoding="utf-8")
        from reels.project import Project

        return Project("t", tmp)

    def test_refused_without_the_briefs_ok(self):
        self.assertIn("allow_web_media", fetch.fetch(self._project(False))["refused"])

    def test_fetches_the_best_ranked_clip_with_licence(self):
        # Objective 2: ranked, not first-come; the stage a clip plays in is wide, so a portrait clip loses most of it.
        p = self._project(True)
        api = {"videos": [
            {"id": 1, "duration": 3, "url": "https://pexels.example/1", "user": {"name": "A"},
             "video_files": [{"link": "https://x/1.mp4", "width": 1920, "height": 1080, "file_type": "video/mp4"}]},
            {"id": 2, "duration": 8, "url": "https://www.pexels.com/video/phone-battery-charging-2/", "user": {"name": "B"},
             "video_files": [{"link": "https://x/2.mp4", "width": 1920, "height": 1080, "file_type": "video/mp4"}]},
            {"id": 3, "duration": 8, "url": "https://www.pexels.com/video/phone-battery-low-3/", "user": {"name": "C"},
             "video_files": [{"link": "https://x/3.mp4", "width": 1080, "height": 1920, "file_type": "video/mp4"}]}]}

        def down(url, dest):
            dest.write_bytes(b"x")
            return 1
        old = os.environ.get("PEXELS_API_KEY")
        os.environ["PEXELS_API_KEY"] = "test"
        try:
            res = fetch.fetch(p, providers=("pexels",), get_json=lambda url, h: api, download=down, log=lambda *_: None)
        finally:
            if old is None:
                os.environ.pop("PEXELS_API_KEY")
            else:
                os.environ["PEXELS_API_KEY"] = old
        self.assertEqual(len(res["fetched"]), 1)
        side = json.loads((p.root / "assets" / "stock" / "pexels-2.json").read_text(encoding="utf-8"))
        self.assertEqual(side["kind"], "broll")
        self.assertIn("battery", side["tags"])
        self.assertIn("pexels-2.mp4", (p.root / "assets" / "LICENSES.csv").read_text(encoding="utf-8"))
        self.assertIn("battery", side["chosen_because"])
        self.assertEqual({x["id"] for x in side["passed_over"]}, {"pexels-1", "pexels-3"})   # too short / cropped away


if __name__ == "__main__":
    unittest.main()
