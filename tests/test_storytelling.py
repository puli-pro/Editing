"""Visual storytelling upgrade (creator feedback, 2026-12-10): caption band, display modes, natural zoom, surfaces,
beat primitives, the Visual Beat Script and ASR near-miss fixes. No video is rendered here."""

import json
import re
import unittest
from pathlib import Path

from reels.asr.base import Word
from reels.plan.asr_fix import near_miss, propose
from reels.plan.beats import read_window, script, spoken_letters, target_beats
from reels.plan.schema import Resolved, zoom_warnings
from reels.render.captions_ass import build_ass, caption_zone
from reels.render.devices_html import BUILDERS, SURFACES, make_resolver, pick_surface, surface_css

REPO = Path(__file__).resolve().parents[1]


def seg(sid, ids, zoom=1.0, push=None):
    s = Resolved(sid, "a.mp4", 0.0, 1.0, zoom, None, ids, "", "", 180)
    if push:
        s.push = push
    return s


class CaptionBandTests(unittest.TestCase):
    def test_platform_band_puts_captions_below_the_chest(self):
        plat = {"safe_zone": {"x": [65, 1015], "y": [270, 1250]}, "caption_band": {"y": [1340, 1470]}}
        z = caption_zone(plat)
        self.assertEqual(z["y"][1], 1470)
        self.assertEqual(z["band_top"], 1340)
        self.assertTrue(0.72 <= (z["band_top"] + z["y"][1]) / 2 / 1920 <= 0.78)

    def test_shipped_platforms_carry_a_caption_band(self):
        import yaml
        for name in ("reels", "shorts"):
            plat = yaml.safe_load((REPO / "platforms" / f"{name}.yaml").read_text(encoding="utf-8"))
            self.assertIn("caption_band", plat, name)

    def test_no_band_falls_back_to_the_safe_zone_floor(self):
        self.assertEqual(caption_zone({"safe_zone": {"x": [65, 1015], "y": [270, 1250]}})["y"][1], 1250)

    def test_next_card_lead_never_overlaps_the_previous_card(self):
        ws = [Word("w_0001", "process", 0.5, 0.9, 1, "s", "s"), Word("w_0002", "complete", 0.95, 1.4, 1, "s", "s"),
              Word("w_0003", "money", 1.42, 1.8, 1, "s", "s"), Word("w_0004", "transfer", 1.85, 2.3, 1, "s", "s")]
        ass = build_ass([Resolved("a", "s", 0.0, 3.0, 1.0, None, [w.id for w in ws], "", "", 180)], ws, {},
                        {"captions": {"words_per_card": 2}}, {})
        ev = [l.split(",")[1:3] for l in ass.splitlines() if l.startswith("Dialogue")]
        t = lambda s: sum(float(x) * m for x, m in zip(s.split(":"), (3600, 60, 1)))
        for (s0, e0), (s1, _) in zip(ev, ev[1:]):
            self.assertLessEqual(t(e0), t(s1) + 1e-6)


class DisplayModeTests(unittest.TestCase):
    WS = [Word("w_0001", "open", 0.5, 0.8, 1, "s", "s"), Word("w_0002", "settings", 0.85, 1.4, 1, "s", "s"),
          Word("w_0003", "and", 3.0, 3.2, 1, "s", "s"), Word("w_0004", "then", 3.25, 3.5, 1, "s", "s")]
    PRE = {"captions": {"highlight": "keywords", "words_per_card": 2}}

    def events(self, display):
        segs = [Resolved("a", "s", 0.0, 6.0, 1.0, None, [w.id for w in self.WS], "", "", 180)]
        return [l for l in build_ass(segs, self.WS, {}, self.PRE, {}, display=display).splitlines()
                if l.startswith("Dialogue")]

    def test_key_phrases_shows_only_the_key_word(self):
        self.assertEqual(len(self.events("full")), 2)
        kp = self.events("key_phrases")
        self.assertEqual(len(kp), 1)
        self.assertIn("settings", kp[0].lower())
        self.assertNotIn("open", kp[0].lower())

    def test_hybrid_clears_captions_under_any_graphic(self):
        from types import SimpleNamespace

        from reels.render.run import _quiet_windows
        chip = SimpleNamespace(start=1.0, end=3.0, mode="overlay", band=False)
        self.assertEqual(_quiet_windows({}, {}, [chip]), [(1.0, 3.0)])
        self.assertEqual(_quiet_windows({"display": "full"}, {}, [chip]), [])

    def test_hybrid_handoff_is_frame_clean(self):
        """A card running into a graphic ends one frame before it; one still spoken when it leaves resumes with a fade."""
        ws = [Word("w_0001", "open", 0.5, 1.0, 1, "s", "s"), Word("w_0002", "settings", 1.05, 2.4, 1, "s", "s"),
              Word("w_0003", "then", 4.0, 4.4, 1, "s", "s"), Word("w_0004", "select", 4.45, 6.0, 1, "s", "s")]
        segs = [Resolved("a", "s", 0.0, 7.0, 1.0, None, [w.id for w in ws], "", "", 210)]
        ev = [l for l in build_ass(segs, ws, {}, self.PRE, {}, quiet=[(1.8, 4.6)]).splitlines() if l.startswith("Dialogue")]
        t = lambda x: sum(float(v) * m for v, m in zip(x.split(":"), (3600, 60, 1)))
        self.assertEqual(len(ev), 2)
        self.assertAlmostEqual(t(ev[0].split(",")[2]), 1.8 - 1 / 30, delta=0.011)
        self.assertAlmostEqual(t(ev[1].split(",")[1]), 4.6, delta=0.011)
        self.assertIn("\\fad(100,0)", ev[1])

    def test_display_is_validated(self):
        from reels.plan.schema import CAPTION_DISPLAYS
        self.assertEqual(CAPTION_DISPLAYS, ("full", "hybrid", "key_phrases"))


class ZoomTests(unittest.TestCase):
    def test_micro_zooms_and_constant_reframing_warn(self):
        segs = [seg(f"s{k}", [f"w_{k:04d}"], zoom=(1.0 if k % 2 else 1.06)) for k in range(6)]
        text = " ".join(zoom_warnings(segs))
        self.assertIn("micro-zooms", text)
        self.assertIn("framing changes", text)

    def test_a_held_baseline_with_one_punch_is_quiet(self):
        segs = [seg(f"s{k}", [f"w_{k:04d}"], zoom=(1.2 if k == 3 else 1.0)) for k in range(6)]
        self.assertEqual(zoom_warnings(segs), [])

    def test_editorial_preset_uses_natural_zoom(self):
        import yaml
        pre = yaml.safe_load((REPO / "presets" / "editorial.yaml").read_text(encoding="utf-8"))
        z = pre["punch_in"]["zoom"]
        self.assertEqual(z[0], 1.0)
        self.assertGreaterEqual(z[1], 1.15)


class SurfaceTests(unittest.TestCase):
    def test_default_surface_is_never_the_reference_paint(self):
        self.assertEqual(pick_surface({}, {}), "glass_dark")
        self.assertEqual(pick_surface({}, {"WALL_LUMA": "0.85"}), "clean_light")
        self.assertEqual(pick_surface({"surface": "ribbed"}, {}), "ribbed")

    def test_glass_surfaces_blur_the_speaker_behind(self):
        for s in SURFACES:
            css, clip = surface_css(s, 4.0)
            self.assertEqual(clip, s != "ribbed", s)
        with self.assertRaises(ValueError):
            surface_css("orange", 4.0)

    def test_ui_steps_asks_for_the_clip_by_default(self):
        data = {"screens": [{"title": "Settings", "rows": ["Wi-Fi"]}], "steps": []}
        dev = BUILDERS["ui-steps"](data, make_resolver({}, 3.0), 3.0, {})
        self.assertTrue(dev.get("NEEDS_CLIP"))
        self.assertIn("pip.mp4", dev["BODY_HTML"])


def _rgba(c: str) -> tuple[float, float, float, float]:
    if c.startswith("#"):
        return int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16), 1.0
    r, g, b, a = (float(x) for x in re.findall(r"[\d.]+", c))
    return r, g, b, a


def _over(top: str, under: tuple) -> tuple:
    r, g, b, a = _rgba(top)
    return tuple(a * x + (1 - a) * y for x, y in zip((r, g, b), under))


def _contrast(x: tuple, y: tuple) -> float:
    def lum(c):
        ch = [v / 255 for v in c]
        ch = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in ch]
        return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2]
    a, b = sorted((lum(x), lum(y)), reverse=True)
    return (a + 0.05) / (b + 0.05)


class MotionContrastTests(unittest.TestCase):
    """Stills cannot show a bright hand passing behind a translucent card; the worst case can be computed. Overlays
    are composited after rendering (no backdrop blur), so each card must hold its text over pure white and black."""

    def test_beat_surfaces_hold_text_over_any_footage(self):
        from reels.render.beats_html import BEAT_SURFACES, surface_tokens
        for name in BEAT_SURFACES:
            s = surface_tokens({"surface": name}, {})
            for behind in ((255, 255, 255), (0, 0, 0)):
                card = _over(s["card"], behind)
                self.assertGreaterEqual(_contrast(_over(s["ink"], card), card), 7.0, (name, behind))
                self.assertGreaterEqual(_contrast(_over(s["dim"], card), card), 4.5, (name, behind, "dim"))

    def test_glass_ui_panel_holds_over_a_bright_blurred_hand(self):
        css, _ = surface_css("glass_dark", 4.0)
        self.assertNotIn("rgba(8, 9, 12", css, "the held ground is opaque: no ghost of the speaker shows through")
        panel = re.search(r"\.scr \{ background: (rgba\([^)]*\))", css).group(1)
        worst = _over("rgba(14, 15, 19, 1)", (255, 255, 255))
        card = _over(panel, worst)
        self.assertGreaterEqual(_contrast((244, 244, 245), card), 7.0)


class BeatPrimitiveTests(unittest.TestCase):
    def build(self, name, data):
        return BUILDERS[name](data, make_resolver({"w_0002": 1.0}, 3.0), 3.0, {"THEME_ACCENT": "#FFAA33"})

    def test_primitives_build_and_validate(self):
        self.assertIn("Bank", self.build("flow-diagram", {"nodes": ["Card", "App", "Bank"]})["BODY_HTML"])
        self.assertIn("c4", self.build("search-pill", {"text": "HS100", "at": "w_0002"})["DEVICE_CSS"])
        self.assertIn("strike", self.build("comparison-strike", {"old": "2% fee", "new": "Zero fee"})["BODY_HTML"])
        self.assertIn("wallet", self.build("stat-split", {"sides": [{"value": "50", "label": "off"},
                                                                     {"value": "50", "label": "wallet"}]})["BODY_HTML"])
        with self.assertRaises(ValueError):
            self.build("flow-diagram", {"nodes": ["only one"]})
        with self.assertRaises(ValueError):
            self.build("stat-split", {"sides": [{"value": "1"}]})

    def test_telugu_code_is_wiped_not_typed(self):
        css = self.build("search-pill", {"text": "హౌసింగ్", "kind": "app"})["DEVICE_CSS"]
        self.assertIn("wipe", css)
        self.assertNotIn(".c0 ", css)

    def test_every_primitive_has_a_template(self):
        from reels.render.beats_html import PRIMITIVES
        for prim, tpl in PRIMITIVES.items():
            meta = json.loads((REPO / "hyperframes" / "templates" / tpl / "template.json").read_text(encoding="utf-8"))
            if tpl == "follow-cta":                  # a plain template: its word is the insert's own text, no builder
                continue
            self.assertIn(meta["builder"], BUILDERS, prim)


class BeatScriptTests(unittest.TestCase):
    def toks(self, text):
        return [(f"w_{k:04d}", t.lower(), t) for k, t in enumerate(text.split())]

    def test_window_reading(self):
        best = lambda text: read_window(self.toks(text))[0]["primitive"]
        self.assertEqual(best("use the code hs100 at checkout"), "code_or_search_pill")
        self.assertEqual(best("pay zero convenience fee today"), "comparison_strike")
        self.assertEqual(best("move money from your credit card to any bank"), "flow_diagram")
        self.assertEqual(best("you get 50 discount and 50 cashback"), "stat_split_card")
        self.assertEqual(best("open settings and click accessibility then select mono"), "ui_mockup")

    def test_telugu_script_cues_and_letter_names(self):
        self.assertEqual(spoken_letters("హెచ్ఎస్"), "HS")
        self.assertIsNone(spoken_letters("మీకు"))
        cands = read_window([("w_0001", "బ్యాంకుకోనికైనా", "బ్యాంకుకోనికైనా"), ("w_0002", "credit", "credit"),
                             ("w_0003", "card", "card"), ("w_0004", "ట్రాన్స్ఫర్", "ట్రాన్స్ఫర్")])
        self.assertEqual(cands[0]["primitive"], "flow_diagram")

    def test_targets_scale_with_length(self):
        self.assertEqual(target_beats(50), (6, 8))
        self.assertEqual(target_beats(60), (8, 10))

    def test_script_keeps_hook_on_face_and_breaks_long_runs(self):
        lines = ["this one secret saves you money every month",          # hook
                 "use the code hs100 when you pay", "pay zero convenience fee on it",
                 "move money from credit card to bank", "you get 50 discount and 50 cashback",
                 "open the app and click pay then select bank", "so that is how it works for you",
                 "share this with a friend who needs it"]
        words, t = [], 0.0
        for line in lines:
            for tok in line.split():
                words.append(Word(f"w_{len(words) + 1:04d}", tok, t, t + 0.45, 1, "a.mp4", "a.mp4"))
                t += 0.5
            t += 0.6
        segs = [Resolved("a", "a.mp4", 0.0, t, 1.0, None, [w.id for w in words], "", "", round(t * 30))]
        res = script(words, segs)
        kinds = [b["kind"] for b in res["beats"]]
        self.assertEqual(kinds[0], "bridge")
        self.assertIn("push", res["beats"][0]["zoom"])
        run = longest = 0
        for k in kinds:
            run = run + 1 if k == "beat" else 0
            longest = max(longest, run)
        self.assertLessEqual(longest, 3)
        # after two graphics in a row the next one waits on the face (check-in) or is flagged
        run = 0
        for b in res["beats"]:
            run = run + 1 if b["kind"] == "beat" else 0
            if run == 3:
                self.assertTrue(b.get("check_in") or b.get("note"), b["id"])
            if b.get("check_in"):
                self.assertGreaterEqual(b["check_in"]["face_s"], 1.0)
                run = 1
        self.assertGreaterEqual(res["count"], 3)
        self.assertTrue(any("HS100" == (b.get("data") or {}).get("text") for b in res["beats"]))


class PaintTests(unittest.TestCase):
    def test_reference_paint_is_split_from_layout(self):
        from reels.refs.blueprint import split_paint
        layout, paint = split_paint({"surface": "fluted theme-hue gradient", "panel": "near-white, 780 px, rounded",
                                     "style": "orange waveform", "steps": "type -> tap"})
        self.assertEqual(set(layout), {"panel", "steps"})
        self.assertEqual(set(paint), {"surface", "style"})


class AsrFixTests(unittest.TestCase):
    def test_sure_fixes(self):
        from reels.render.loanwords import to_english

        # ఇంస్టంత్ is now read as "instant" by the loanword pass itself (anusvara before s is "n"), so no fix is needed.
        self.assertEqual(to_english("ఇంస్టంత్"), "instant")
        for te, en in (("సెలెట్", "select"), ("అమ్మోన్", "amount"), ("డిటైలర్స్", "details")):
            hit = near_miss(te)
            self.assertEqual((hit["text"], hit["level"]), (en, "auto"), te)

    def test_native_words_are_never_touched(self):
        for te in ("మన", "మీద", "మీకు", "చేయండి", "ఉంటే", "ఇతే", "అక్కడ", "వల్ల", "విషయం", "తెలిసింటే", "ముందే",
                   "ఏండ్రై", "ఏంట్రా", "ఏంటి"):
            self.assertIsNone(near_miss(te), te)

    def test_ambiguous_is_asked(self):
        self.assertEqual(near_miss("కంప్టైట్")["level"], "ask")

    def test_propose_skips_overridden_words(self):
        ws = [Word("w_0001", "సెలెట్", 0, 1, 1, "s", "s"), Word("w_0002", "అమ్మోన్", 1, 2, 1, "s", "s")]
        out = propose(ws, ["w_0001", "w_0002"], {"w_0001": "select"})
        self.assertEqual([o["id"] for o in out], ["w_0002"])


if __name__ == "__main__":
    unittest.main()
