"""Editorial look: fonts chosen by the preset, soft-shadow captions, case options, missing-font guard."""

import unittest
from pathlib import Path

import yaml

from reels.asr.base import Word
from reels.plan.schema import Resolved
from reels.render.captions_ass import build_ass, display_text

REPO = Path(__file__).resolve().parents[1]
WORDS = [Word("w_0001", "Mono", 0.1, 0.4, 0.9, "s_001", "a.mp4"), Word("w_0002", "audio", 0.5, 0.9, 0.9, "s_001", "a.mp4")]
SEG = [Resolved("a", "a.mp4", 0.0, 1.0, 1.0, None, ["w_0001", "w_0002"], "", "", 30)]


def style_line(ass: str, name: str) -> list[str]:
    line = next(l for l in ass.splitlines() if l.startswith(f"Style: {name},"))
    return line.split(",")


class EditorialTests(unittest.TestCase):
    def test_preset_fonts_reach_the_caption_file(self):
        preset = {"captions": {"font_latin": {"file": "X.ttf", "family": "Inter SemiBold"},
                               "font_telugu": {"file": "Y.ttf", "family": "Noto Sans Telugu SemiBold"}}}
        ass = build_ass(SEG, WORDS, {}, preset, {})
        self.assertEqual(style_line(ass, "Latin")[1], "Inter SemiBold")
        self.assertEqual(style_line(ass, "Telugu")[1], "Noto Sans Telugu SemiBold")

    def test_default_fonts_unchanged_for_old_presets(self):
        ass = build_ass(SEG, WORDS, {}, {"captions": {"font_latin": "Montserrat"}}, {})
        self.assertEqual(style_line(ass, "Latin")[1], "Montserrat Thin ExtraBold")

    def test_shadow_style_drops_the_thick_outline(self):
        ass = build_ass(SEG, WORDS, {}, {"captions": {"style": "shadow"}}, {})
        f = style_line(ass, "Latin")
        # Format: ... BorderStyle(15), Outline(16), Shadow(17)
        self.assertEqual((f[15], f[16], f[17]), ("1", "1.5", "4"))
        classic = style_line(build_ass(SEG, WORDS, {}, {}, {}), "Latin")
        self.assertEqual((classic[16], classic[17]), ("7", "0"))

    def test_shadow_style_low_contrast_gets_a_soft_halo_not_a_box(self):
        ass = build_ass(SEG, WORDS, {}, {"captions": {"style": "shadow"}}, {}, backing=True)
        f = style_line(ass, "Latin")
        self.assertEqual((f[15], f[16]), ("1", "16"))                 # wide outline halo, BorderStyle 1: no box
        self.assertIn(r"{\blur14}", ass)
        boxed = style_line(build_ass(SEG, WORDS, {}, {}, {}, backing=True), "Latin")
        self.assertEqual(boxed[15], "4")                               # classic looks keep the box

    def test_case_options(self):
        self.assertEqual(display_text("Mono", "upper"), "MONO")
        self.assertEqual(display_text("Mono", "lower"), "mono")
        self.assertEqual(display_text("Mono", "as-spoken"), "Mono")

    def test_editorial_preset_is_licence_clean_and_complete(self):
        p = yaml.safe_load((REPO / "presets" / "editorial.yaml").read_text(encoding="utf-8"))
        c = p["captions"]
        self.assertEqual(c["case"], "as-spoken")
        self.assertEqual(c["style"], "shadow")
        self.assertNotIn("SF Pro", c["font_latin"]["family"])         # Apple-licensed: never burned in
        self.assertEqual(p["status"], "draft")
        self.assertFalse(c["bold"])                                    # SemiBold files: no fake bold
        licences = (REPO / "fonts" / "LICENSES.csv").read_text(encoding="utf-8")
        for spec in (c["font_latin"], c["font_telugu"], p["brand"]["serif_moments"]):
            self.assertTrue((REPO / "fonts" / spec["file"]).is_file(), spec["file"])
            self.assertIn(spec["file"], licences)


if __name__ == "__main__":
    unittest.main()
