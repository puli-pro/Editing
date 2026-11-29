"""Telugu conjuncts must render through libass with complex (HarfBuzz) shaping.

Renders క్ష, స్త్రీ and ర్థ with the project's fonts and the same `ass` filter options as the
renderer, then (1) checks the log names the COMPLEX shaper and (2) compares the frame with a
golden image that was checked by eye. Simple shaping draws broken glyph sequences; the test
proves it can tell the difference. Skipped when FFmpeg is not on PATH.

Regenerate the golden image after an intentional font or style change:
    uv run python tests/test_telugu_shaping.py --update
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "tests" / "fixtures" / "telugu_shaping.png"
TEXT = "క్ష  స్త్రీ  ర్థ  Claude"
W, H = 1080, 360


def render(shaping: str, out: Path) -> str:
    from reels.render.captions_ass import LATIN_FONT, TELUGU_FONT

    work = out.parent
    ass = work / "card.ass"
    line = TEXT.replace("Claude", r"{\fn" + LATIN_FONT + "}Claude")
    ass.write_text(
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 360\nWrapStyle: 2\n\n[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
        "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
        "MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Telugu,{TELUGU_FONT},110,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,6,0,5,"
        "20,20,20,1\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        f"Dialogue: 0,0:00:00.00,0:00:01.00,Telugu,,0,0,0,,{line}\n",
        encoding="utf-8",
    )
    from reels.render.run import fonts_dir_for

    fonts = fonts_dir_for(work, ROOT / "fonts")
    done = subprocess.run(
        [shutil.which("ffmpeg"), "-y", "-v", "verbose", "-f", "lavfi", "-i", f"color=c=0x2B2B2B:s={W}x{H}:d=1",
         "-vf", f"ass=filename=card.ass:fontsdir={fonts}:shaping={shaping}", "-frames:v", "1", out.name],
        cwd=work, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if done.returncode != 0:
        raise RuntimeError(done.stderr[-800:])
    return done.stderr


def mean_abs_diff(a: Path, b: Path) -> float:
    import numpy as np
    from PIL import Image

    x = np.asarray(Image.open(a).convert("L"), dtype=np.float32)
    y = np.asarray(Image.open(b).convert("L"), dtype=np.float32)
    return float(abs(x - y).mean()) if x.shape == y.shape else 255.0


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg not on PATH")
class TeluguShapingTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def test_complex_shaper_is_used(self):
        log = render("complex", self.dir / "complex.png")
        self.assertRegex(log, r"Shaper:.*COMPLEX", "libass did not report complex shaping")

    def test_matches_golden_image(self):
        out = self.dir / "complex.png"
        render("complex", out)
        self.assertTrue(GOLDEN.exists(), "golden image missing: run with --update and check it by eye")
        self.assertLess(mean_abs_diff(out, GOLDEN), 1.5)

    def test_simple_shaping_would_be_caught(self):
        out = self.dir / "simple.png"
        render("simple", out)
        self.assertGreater(mean_abs_diff(out, GOLDEN), 1.5, "simple shaping looks identical; test is blind")


if __name__ == "__main__":
    if "--update" in sys.argv:
        GOLDEN.parent.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp())
        render("complex", tmp / "complex.png")
        render("simple", tmp / "simple.png")
        shutil.copy(tmp / "complex.png", GOLDEN)
        print(f"wrote {GOLDEN}; compare by eye with the broken version at {tmp / 'simple.png'}")
    else:
        unittest.main()
