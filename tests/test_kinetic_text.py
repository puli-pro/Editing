"""Tests for the 20 kinetic text animations: HyperFrames template, 8 built builders, latin_only guard, and engine selection."""

import json
import re
import tempfile
import unittest
from pathlib import Path

from reels.asr.base import Word
from reels.look import theme_for
from reels.plan.devices import library as device_library
from reels.plan.devices import suggest as suggest_devices
from reels.plan.schema import Resolved
from reels.project import Project
from reels.refs import blueprint as bpm
from reels.refs import profile as prof
from reels.refs import techniques as tq
from reels.render.devices_html import BUILDERS, KINETIC_EFFECTS, make_resolver
from reels.render.insert import BRAND, fill

REPO = Path(__file__).resolve().parents[1]
TH = theme_for("#FF9F40", "warm")
TOKENS = {"THEME_ACCENT": TH["accent"], "DEEP": TH["deep"], "DEEP_2": TH["deep_2"], "ON_DEEP": TH["on_deep"],
          "PANEL": TH["panel"], "INK": TH["ink"], "PURPLE": TH["deep"], "PURPLE_LIGHT": TH["accent"]}
OFFSETS = {"w_0001": 0.4, "w_0002": 1.0, "w_0003": 1.6}


def render_kinetic(data: dict, total: float = 2.6) -> str:
    tdir = REPO / "hyperframes" / "templates" / "kinetic-text"
    meta = json.loads((tdir / "template.json").read_text(encoding="utf-8"))
    dev = BUILDERS["kinetic-text"](data, make_resolver(OFFSETS, total), total, TOKENS)
    values = {**BRAND, **TOKENS, **dev, "WIDTH": str(meta["size"][0]), "HEIGHT": str(meta["size"][1]),
              "DURATION": f"{total:g}"}
    return fill((tdir / "index.html").read_text(encoding="utf-8"), values)


class KineticTemplateTests(unittest.TestCase):
    def test_all_8_core_effects_fill_cleanly(self):
        samples = {
            "fade-up": {"effect": "fade-up", "text": "Keep it simple", "emph": "simple"},
            "blur-in": {"effect": "blur-in", "text": "Here is the secret", "emph": "secret"},
            "tracking-expand": {"effect": "tracking-expand", "text": "SYSTEM RULES"},
            "split-reveal": {"effect": "split-reveal", "text": "Before and after"},
            "marker-highlight": {"effect": "marker-highlight", "text": "Never skip this", "emph": "Never", "at": "w_0002"},
            "word-stagger": {"effect": "word-stagger", "words": [
                {"text": "One", "at": "w_0001"}, {"text": "simple", "at": "w_0002"}, {"text": "rule", "at": "w_0003"}],
                "emph": "simple"},
            "number-count-up": {"effect": "number-count-up", "to": 1550, "suffix": "+", "label": "Creators", "at": "w_0002"},
            "typewriter": {"effect": "typewriter", "text": "Open accessibility"},
        }
        self.assertEqual(set(samples), set(KINETIC_EFFECTS))
        for effect, data in samples.items():
            html = render_kinetic(data)
            self.assertEqual(re.findall(r"\{\{[A-Z_]+\}\}", html), [], effect)
            self.assertNotIn("{{", html, effect)
            self.assertIn(f"kt-{effect}", html, effect)

    def test_word_id_timing_lands_on_word_and_counter_sets_target(self):
        cnt = render_kinetic({"effect": "number-count-up", "text": "6+ years", "at": "w_0002"})
        self.assertIn("@keyframes kt-count { to { --n: 6; } }", cnt)
        self.assertIn("1.00s forwards", cnt)
        self.assertIn("years", cnt)

        stagger = render_kinetic({"effect": "word-stagger", "words": [
            {"text": "First", "at": "w_0001"}, {"text": "step", "at": "w_0003"}]})
        self.assertIn("0.40s forwards", stagger)
        self.assertIn("1.60s forwards", stagger)

    def test_latin_only_guard_blocks_telugu_on_char_split_effects(self):
        for effect in ("typewriter", "tracking-expand"):
            with self.assertRaises(ValueError):
                render_kinetic({"effect": effect, "text": "మీ ఫోన్ సెట్టింగ్స్"})
        for effect in ("fade-up", "blur-in", "split-reveal", "marker-highlight", "word-stagger", "number-count-up"):
            html = render_kinetic({"effect": effect, "text": "3 సెట్టింగ్స్"})
            self.assertIn(f"kt-{effect}", html)


class DeviceAndProfileScriptTests(unittest.TestCase):
    def test_devices_suggest_respects_latin_only(self):
        words = [
            Word("w_0001", "type", 0.2, 0.5, 1, "s", "s"),
            Word("w_0002", "prompt", 0.6, 0.9, 1, "s", "s"),
            Word("w_0003", "here", 1.0, 1.3, 1, "s", "s"),
            Word("w_0004", "15", 1.5, 1.7, 1, "s", "s"),          # a real metric (counting to 3 no longer earns one)
            Word("w_0005", "years", 1.8, 2.2, 1, "s", "s"),
        ]
        seg = [Resolved("a", "s", 0.0, 2.5, 1.0, None, [w.id for w in words], "", "", 1)]
        en = {d["device"] for d in suggest_devices(words, seg, device_library(), {}, (), {"speech_language": "en"})}
        te = {d["device"] for d in suggest_devices(words, seg, device_library(), {}, (),
                                                   {"speech_language": "te-en", "caption_mode": "te-mixed"})}
        teng = {d["device"] for d in suggest_devices(words, seg, device_library(), {}, (),
                                                     {"speech_language": "tenglish"})}
        self.assertIn("kinetic_typewriter", en)
        self.assertIn("kinetic_number_countup", en)
        self.assertNotIn("kinetic_typewriter", te)
        self.assertIn("kinetic_number_countup", te)
        self.assertIn("kinetic_typewriter", teng)

    def test_profile_compute_emits_latin_only_only_for_latin_modes(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "p"
            for sub in ("raw", "analysis", "renders/draft", "renders/final", "qa"):
                (root / sub).mkdir(parents=True)
            (root / "analysis" / "probe.json").write_text(json.dumps({
                "a.mp4": {"width": 1080, "height": 1920, "duration": 5.0, "fps": 30}
            }), encoding="utf-8")
            (root / "analysis" / "words.json").write_text(json.dumps({"words": [
                {"id": "w_0001", "text": "hello", "start": 0.1, "end": 0.5, "conf": 0.9, "segment": "s", "source": "a.mp4"}
            ]}), encoding="utf-8")
            (root / "edit_plan.json").write_text(json.dumps({
                "schema_version": 1, "platform": "reels", "preset": "editorial",
                "segments": [{"id": "s1", "source": "a.mp4", "from_word": "w_0001", "to_word": "w_0001", "reason": "r"}],
            }), encoding="utf-8")
            (root / "brief.yaml").write_text("speech_language: en\n", encoding="utf-8")
            p = Project(root=root, slug="p")
            self.assertIn("latin_only", prof.compute(p)["signals"])

            (root / "brief.yaml").write_text("speech_language: te-en\ncaption_mode: te-mixed\n", encoding="utf-8")
            self.assertNotIn("latin_only", prof.compute(p)["signals"])

            (root / "brief.yaml").write_text("speech_language: tenglish\n", encoding="utf-8")
            self.assertIn("latin_only", prof.compute(p)["signals"])


class IntelligenceIntegrationTests(unittest.TestCase):
    def test_all_24_text_animations_registered_with_shared_slot(self):
        # 20 from Phase 13, 4 candidates consolidated from the research notes (2026-12-13)
        items = [t for t in tq.load(REPO) if t["id"].startswith("text-anim-")]
        self.assertEqual(len(items), 24)
        self.assertEqual(sum(1 for t in items if t["status"] == "built"), 8)
        self.assertEqual(sum(1 for t in items if t["status"] == "candidate"), 16)
        self.assertEqual({t.get("slot") for t in items}, {"text.animation"})

    def test_select_picks_matching_built_animation_and_respects_latin_only(self):
        items = tq.load(REPO)
        telugu_tut = {
            "duration_s": 40,
            "signals": {s: "x" for s in ("tutorial_steps", "list_content", "lang_telugu", "mixed_language", "medium_reel")},
            "direction": {"energy": 2, "registers": ["informational"]},
        }
        chosen_te = [c["id"] for c in tq.select(items, telugu_tut)["chosen"] if c["id"].startswith("text-anim-")]
        self.assertEqual(len(chosen_te), 1)
        self.assertNotIn(chosen_te[0], ("text-anim-typewriter", "text-anim-tracking-expand"))

        # With --include-candidates, latin-only character candidates are still blocked on Telugu
        cand_te = {c["id"] for c in tq.select(items, telugu_tut, include_candidates=True)["chosen"]}
        self.assertFalse(cand_te & {"text-anim-scramble-decode", "text-anim-letter-flip",
                                     "text-anim-sine-wave", "text-anim-decode-marker"})

        calm_story = {
            "duration_s": 35,
            "signals": {s: "x" for s in ("story", "calm_speech", "calm_footage", "lang_english", "latin_only")},
            "direction": {"energy": 1, "registers": ["editorial"]},
        }
        chosen_calm = [c["id"] for c in tq.select(items, calm_story)["chosen"] if c["id"].startswith("text-anim-")]
        self.assertEqual(len(chosen_calm), 1)
        self.assertIn(chosen_calm[0], ("text-anim-fade-up", "text-anim-blur-in"))

    def test_realised_and_blueprint_distinguish_kinetic_effects(self):
        items = tq.load(REPO)
        by = {t["id"]: t for t in items}
        plan = {"inserts": [{"id": "k1", "template": "kinetic-text", "data": {"effect": "fade-up", "text": "Hi"}}]}
        self.assertTrue(tq.realised(by["text-anim-fade-up"], plan, {}))
        self.assertFalse(tq.realised(by["text-anim-typewriter"], plan, {}))
        self.assertFalse(tq.realised(by["text-anim-blur-in"], plan, {}))

        devices = [
            {"device": "kinetic_typewriter", "template": "kinetic-text", "effect": "typewriter",
             "from_word": "w_1", "to_word": "w_2", "text": "type prompt"},
            {"device": "kinetic_number_countup", "template": "kinetic-text", "effect": "number-count-up",
             "from_word": "w_5", "to_word": "w_6", "text": "3 years"},
        ]
        win = bpm.windows_for(by["text-anim-number-count-up"], devices, [])
        self.assertEqual(len(win), 1)
        self.assertEqual(win[0]["from"], "devices:kinetic_number_countup")


if __name__ == "__main__":
    unittest.main()
