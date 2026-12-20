"""Editorial devices: builders, theme tokens, word timing, caption treatments, docking, flash transitions, suggestions.

No video is rendered here (CLAUDE.md core development rules): templates are filled and checked as pages."""

import json
import re
import unittest
from pathlib import Path

from reels.look import theme_for
from reels.plan.schema import Resolved
from reels.asr.base import Word
from reels.render.devices_html import BUILDERS, make_resolver, word_refs
from reels.render.insert import BRAND, fill

REPO = Path(__file__).resolve().parents[1]
TH = theme_for("#FF9F40", "warm")
TOKENS = {"THEME_ACCENT": TH["accent"], "DEEP": TH["deep"], "DEEP_2": TH["deep_2"], "ON_DEEP": TH["on_deep"],
          "PANEL": TH["panel"], "INK": TH["ink"], "PURPLE": TH["deep"], "PURPLE_LIGHT": TH["accent"]}

SAMPLES = {
    "prop-meter": {"kind": "battery", "from": 80, "to": 19, "at": "w_0002"},
    "prop-toggles": {"items": [{"icon": "wifi", "to": "off", "at": "w_0002"}, {"icon": "bluetooth", "to": "on"}]},
    "prop-tap": {"items": [{"icon": "heart", "label": "Like", "at": "w_0002"}, {"icon": "share", "label": "Share"}]},
    "checklist": {"items": [{"text": "Mono audio"}, {"text": "Scanning off", "at": "w_0003"}]},
    "follow-profile": {"handle": "techsravan", "at": "w_0002"},
    "counter-stack": {"items": [{"value": "292+", "label": "worked with", "at": "w_0001"}, {"value": "2,000+", "label": "customers"}, {"value": "5,000+", "label": "videos"}]},
    "recap-pills": {"items": [{"label": "Mono audio", "icon": "volume", "at": "w_0001"}, {"label": "Scanning off", "icon": "wifi"}, {"label": "Always-on display", "icon": "display"}]},
    "device-screen": {"time": "10:24", "date": "Sunday, 29 Nov", "notification": {"app": "Messages", "title": "New message", "body": "Mom, now", "icon": "message", "at": "w_0002"}},
    "waveform": {"levels": [0.2, 0.4, 0.7, 0.9, 0.6, 0.8, 1.0, 0.5, 0.3, 0.6, 0.85, 0.4], "at": "w_0001"},
    "word-swap": {"lead": "mee daggara", "words": [{"text": "Vivo", "at": "w_0001"}, {"text": "Redmi", "at": "w_0003"}]},
    "speech-lockup": {"size": [640, 320], "accent": True, "lines": [
        {"file": "InstrumentSerif-Italic.ttf", "px": 60, "x": 18, "y": 18, "w": 400, "align": "left",
         "words": [{"text": "I bought", "at": "w_0001"}]},
        {"file": "Anton-Regular.ttf", "px": 200, "x": 18, "y": 90, "w": 600, "hero": True, "align": "center",
         "words": [{"text": "STORE", "at": "w_0003"}]}]},
    "title-header": {"text": "3 settings"},
    "chapter-card": {"number": 2, "total": 3, "label": "Save battery"},
    "ui-steps": {"label": "01 // Louder sound",
                 "screens": [{"title": "Settings", "search": "", "rows": ["Wi-Fi", "Accessibility"]},
                             {"title": "Accessibility", "rows": [{"label": "Mono audio", "toggle": False}]}],
                 "steps": [{"do": "type", "text": "Acc", "at": "w_0001"},
                           {"do": "tap", "row": "Accessibility", "at": "w_0002", "open": 1},
                           {"do": "toggle", "row": "Mono audio", "at": "w_0003"}]},
    "handle-mark": {"handle": "@techsravan"},
    "kinetic-text": {"effect": "marker-highlight", "text": "Turn off scanning", "emph": "scanning", "at": "w_0002"},
    "flow-diagram": {"nodes": [{"label": "Credit card", "icon": "card"}, {"label": "App", "icon": "phone", "at": "w_0002"},
                               {"label": "Bank", "icon": "bank", "at": "w_0003"}]},
    "search-pill": {"text": "HS100", "kind": "code", "at": "w_0002"},
    "comparison-strike": {"old": {"text": "2% fee", "at": "w_0002"}, "new": {"text": "Zero fee", "at": "w_0003"}},
    "notification": {"title": "Rs 50 credited", "body": "Cashback added to your wallet", "app": "Wallet", "icon": "rupee", "at": "w_0002"},
    "annotation": {"shape": "ring", "label": "Tap here", "at": "w_0002"},
    "timeline": {"items": [{"label": "Apply", "when": "Day 1", "at": "w_0001"}, {"label": "Verify", "when": "Day 3", "at": "w_0002"},
                           {"label": "Paid", "when": "Day 7", "at": "w_0003"}]},
    "chart-story": {"items": [{"label": "Before", "value": 12, "at": "w_0001"}, {"label": "Now", "value": 50, "at": "w_0003"}], "unit": "%"},
    "before-after": {"before": {"text": "2% fee"}, "after": {"text": "Zero fee", "at": "w_0003"}},
    "definition-card": {"term": "Convenience fee", "meaning": "What the app charges you for paying by card", "at": "w_0001"},
    "stat-split": {"sides": [{"value": "50", "label": "discount"}, {"value": "50", "label": "wallet", "at": "w_0002"}]},
}
OFFSETS = {"w_0001": 0.5, "w_0002": 1.0, "w_0003": 1.6}


def page(name: str, data: dict, total: float = 2.5) -> str:
    tdir = REPO / "hyperframes" / "templates" / name
    meta = json.loads((tdir / "template.json").read_text(encoding="utf-8"))
    dev = BUILDERS[meta["builder"]](data, make_resolver(OFFSETS, total), total, TOKENS)
    dev.pop("NEEDS_CLIP", None)
    values = {**BRAND, **TOKENS, **dev, "WIDTH": str(meta["size"][0]), "HEIGHT": str(meta["size"][1]),
              "DURATION": f"{total:g}"}
    return fill((tdir / "index.html").read_text(encoding="utf-8"), values)


class BuilderTests(unittest.TestCase):
    def test_every_device_template_fills_with_its_sample(self):
        for name, data in SAMPLES.items():
            html = page(name, data)
            self.assertEqual(re.findall(r"\{\{[A-Z_]+\}\}", html), [], name)
            self.assertNotIn("{{", html, name)

    def test_every_builder_template_has_a_sample(self):
        builders = {json.loads((d / "template.json").read_text(encoding="utf-8")).get("builder")
                    for d in (REPO / "hyperframes" / "templates").iterdir() if (d / "template.json").exists()}
        self.assertEqual({b for b in builders if b}, {json.loads(
            (REPO / "hyperframes" / "templates" / n / "template.json").read_text(encoding="utf-8"))["builder"]
            for n in SAMPLES})

    def test_moves_land_on_their_words(self):
        html = page("prop-meter", SAMPLES["prop-meter"])
        self.assertIn("1.00s forwards", html)                         # the drain starts on w_0002 (1.0 s in)
        self.assertIn("#FF3B30", html)                                # 19% is critical: phone red
        steps = page("ui-steps", SAMPLES["ui-steps"])
        self.assertIn("type0", steps)
        self.assertIn("1.60s forwards", steps)                        # toggle on w_0003

    def test_resolver_rejects_words_outside_the_window_and_clamps(self):
        at = make_resolver(OFFSETS, 2.0)
        self.assertEqual(at(None, 0.0), 0.12)                         # never before the entrance settles
        self.assertLessEqual(at(9.0, 0), 2.0 - 0.28)                  # never after the exit starts
        with self.assertRaises(ValueError):
            at("w_0999", 0)

    def test_word_refs_found_at_any_depth(self):
        self.assertEqual(sorted(set(word_refs(SAMPLES["ui-steps"]))), ["w_0001", "w_0002", "w_0003"])

    def test_ui_steps_refuses_a_row_that_is_not_on_screen(self):
        bad = json.loads(json.dumps(SAMPLES["ui-steps"]))
        bad["steps"][2]["row"] = "Hotspot"
        with self.assertRaises(ValueError):
            page("ui-steps", bad)

    def test_title_header_sets_the_number_in_the_theme(self):
        html = page("title-header", {"text": "3 settings"})
        self.assertIn('<span class="num">3</span>', html)
        self.assertIn("SETTINGS", html)
        self.assertIn(TH["deep"], html)

    def test_icons_are_ours_and_complete(self):
        from reels.render.icons import ALIASES, ICONS, svg

        for alias, name in ALIASES.items():
            self.assertIn(name, ICONS, alias)
        self.assertIn('stroke-width="2"', svg("wifi"))
        with self.assertRaises(KeyError):
            svg("not-an-icon")


class CaptionTreatmentTests(unittest.TestCase):
    SEG = [Resolved("a", "s", 0.0, 6.0, 1.0, None, ["w_0001", "w_0002", "w_0003", "w_0004"], "", "", 180)]
    WORDS = [Word("w_0001", "open", 0.5, 0.8, 1, "s", "s"), Word("w_0002", "settings", 0.85, 1.4, 1, "s", "s"),
             Word("w_0003", "మీరు", 3.0, 3.3, 1, "s", "s"), Word("w_0004", "చేయండి", 3.35, 3.8, 1, "s", "s")]

    def ass(self, **kw):
        from reels.render.captions_ass import build_ass

        preset = {"captions": {"highlight": "keywords", "emphasis_style": "auto", "case": "as-spoken", "words_per_card": 2}}
        return [l for l in build_ass(self.SEG, self.WORDS, {}, preset, {}, emphasis={"w_0002", "w_0004"}, **kw)
                .splitlines() if l.startswith("Dialogue")]

    def test_latin_key_word_in_serif_telugu_in_colour(self):
        ev = self.ass()
        self.assertIn(r"\fnInstrument Serif\i1", ev[0])              # "settings" in the italic serif
        self.assertNotIn("Instrument Serif", ev[1])                    # Telugu: no italic face, colour instead
        self.assertIn(r"\c&H", ev[1])

    def test_docked_card_moves_captions_up_instead_of_hiding(self):
        hidden = self.ass(quiet=[(0.0, 2.0)])
        self.assertEqual(len(hidden), 1)
        docked = self.ass(quiet=[(0.0, 2.0)], docks=[(0.0, 2.0, 430)])
        self.assertEqual(len(docked), 2)
        self.assertIn(r"\an8\pos(540,430)", docked[0])

    def test_tag_moment_is_a_red_label_in_caps(self):
        from reels.render.captions_ass import build_ass

        preset = {"captions": {"highlight": "keywords"}}
        text = build_ass(self.SEG, self.WORDS, {}, preset, {}, styles=[(0.4, 1.5, "tag")])
        self.assertIn("Style: Tag,", text)
        ev = [l for l in text.splitlines() if l.startswith("Dialogue")][0]
        self.assertIn(",Tag,", ev)
        self.assertIn("OPEN SETTINGS", ev)


class FlashTests(unittest.TestCase):
    def test_flash_fades_through_the_theme_colour_without_moving_time(self):
        from reels.render.graph import flash_chain

        a = Resolved("a", "s", 0.0, 2.0, 1.0, None, [], "", "", 60)
        b = Resolved("b", "s", 5.0, 7.0, 1.0, None, [], "", "", 60, transition="flash")
        self.assertIn("fade=t=out:st=1.9000:d=0.1:color=0xE0750B", flash_chain([a, b], 0, "#E0750B"))
        self.assertIn("fade=t=in:st=0:d=0.1:color=0xE0750B", flash_chain([a, b], 1, "#E0750B"))
        self.assertEqual(flash_chain([a, b], 0, None), "")

    def test_schema_accepts_flash(self):
        from reels.render.transitions import IDS

        for tid in ("ease", "cut", "flash"):
            self.assertIn(tid, IDS)


class SuggestTests(unittest.TestCase):
    def test_devices_follow_what_is_said(self):
        from reels.plan.devices import library, suggest

        texts = ["these", "3", "settings", "help", "first", "setting", "volume", "full", "then", "open", "settings",
                 "search", "accessibility", "click", "enable", "second", "setting", "battery", "drain", "turn", "off",
                 "wifi", "bluetooth", "like", "and", "save"]
        words = [Word(f"w_{k + 1:04d}", t, k * 0.6, k * 0.6 + 0.5, 1, "s", "s") for k, t in enumerate(texts)]
        seg = [Resolved("a", "s", 0.0, len(texts) * 0.6, 1.0, None, [w.id for w in words], "", "", 1)]
        got = {c["device"] for c in suggest(words, seg, library(), {}, (), {})}
        for want in ("title_header", "chapter_card", "meter_volume", "ui_demo", "meter_battery", "toggles", "tap_actions"):
            self.assertIn(want, got)
        self.assertIn("follow_profile", {c["device"] for c in suggest(
            words + [Word("w_0099", "follow", 20.0, 20.4, 1, "s", "s")],
            [Resolved("a", "s", 0.0, 21.0, 1.0, None, [w.id for w in words] + ["w_0099"], "", "", 1)],
            library(), {}, (), {})})                                   # suggested, flagged as needing brief.handle

    def test_one_chapter_word_is_not_a_chapter(self):
        from reels.plan.devices import library, suggest

        words = [Word("w_0001", "first", 0.0, 0.4, 1, "s", "s"), Word("w_0002", "thing", 0.5, 0.9, 1, "s", "s")]
        seg = [Resolved("a", "s", 0.0, 1.0, 1.0, None, ["w_0001", "w_0002"], "", "", 1)]
        self.assertNotIn("chapter_card", {c["device"] for c in suggest(words, seg, library(), {}, (), {})})


if __name__ == "__main__":
    unittest.main()
