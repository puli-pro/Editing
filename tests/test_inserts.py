"""Word-anchored inserts: timing from word IDs, validation, and the overlay filtergraph."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from reels.asr.base import Word
from reels.plan import inserts as ins
from reels.plan.schema import Resolved
from reels.render.graph import Crop, filtergraph

WORDS = [Word(f"w_{n:04d}", f"word{n}", n * 1.0, n * 1.0 + 0.5, 0.9, "s_001", "a.mp4") for n in range(1, 11)]
# Two segments: words 1-3 (1.0-3.5 s in the take) and 7-9 (7.0-9.5 s), so the reel skips 4-6.
SEGS = [Resolved("a", "a.mp4", 1.0, 3.6, 1.0, None, ["w_0001", "w_0002", "w_0003"], "", "", 78),
        Resolved("b", "a.mp4", 7.0, 9.6, 1.0, None, ["w_0007", "w_0008", "w_0009"], "", "", 78)]


def plan(**kw):
    item = {"id": "follow", "file": "inserts/follow.mov", "from_word": "w_0007", "to_word": "w_0009",
            "x": 0.5, "y": 0.3, "scale": 0.6, "reason": "follow ask"}
    item.update(kw)
    return {"inserts": [item]}


class InsertTimingTests(unittest.TestCase):
    def test_times_follow_the_words_on_the_output_timeline(self):
        out, errors, _ = ins.resolve(plan(), SEGS, WORDS, 5.2)
        self.assertEqual(errors, [])
        # Segment a lasts 78 frames = 2.6 s; w_0007 is the first word of segment b.
        self.assertAlmostEqual(out[0].start, 2.6, places=2)
        self.assertAlmostEqual(out[0].end, 2.6 + 2.5, places=2)

    def test_word_cut_from_the_reel_is_an_error(self):
        _, errors, _ = ins.resolve(plan(from_word="w_0005"), SEGS, WORDS, 5.2)
        self.assertTrue(any("kept in the reel" in e for e in errors))

    def test_file_outside_inserts_folder_and_bad_scale(self):
        _, errors, _ = ins.resolve(plan(file="../secret.mov"), SEGS, WORDS, 5.2)
        self.assertTrue(any("inserts/ folder" in e for e in errors))
        _, errors, _ = ins.resolve(plan(scale=1.5), SEGS, WORDS, 5.2)
        self.assertTrue(any("scale" in e for e in errors))

    def test_missing_reason(self):
        _, errors, _ = ins.resolve(plan(reason=""), SEGS, WORDS, 5.2)
        self.assertTrue(any("reason" in e for e in errors))

    def test_alpha_detection(self):
        self.assertTrue(ins.has_alpha("yuva444p12le"))
        self.assertTrue(ins.has_alpha("rgba"))
        self.assertFalse(ins.has_alpha("yuv420p"))


class InsertGraphTests(unittest.TestCase):
    def test_overlay_sits_under_the_captions_with_its_own_clock(self):
        out, _, _ = ins.resolve(plan(), SEGS, WORDS, 5.2)
        out[0].width, out[0].height = 800, 220
        g = filtergraph(SEGS, [Crop(1080, 1920, 0, 0)] * 2, "captions.ass", "fonts", "anull", out)
        self.assertIn("[2:v]format=yuva420p", g)                      # first input after the 2 segments
        self.assertIn("setpts=PTS-STARTPTS+2.6000/TB", g)
        self.assertIn("enable='between(t,2.6000,5.1000)'", g)
        self.assertLess(g.index("overlay="), g.index("ass=filename"))  # captions stay on top


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class InsertFileTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "inserts").mkdir()

    def make(self, name, vf, pix):
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c=black@0.0:s=200x100:d=1:r=30,{vf}",
                        "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", pix, str(self.root / "inserts" / name)],
                       check=True)

    def resolved(self, name):
        out, _, _ = ins.resolve(plan(file=f"inserts/{name}"), SEGS, WORDS, 5.2)
        return out

    def test_painted_insert_passes(self):
        self.make("ok.mov", "format=yuva444p10le,drawbox=x=0:y=0:w=200:h=100:color=red@1.0:t=fill:replace=1",
                  "yuva444p10le")
        errors, warnings = ins.check_files(self.root, self.resolved("ok.mov"))
        self.assertEqual(errors, [])
        self.assertFalse(any("transparent" in w for w in warnings))

    def test_invisible_insert_warns(self):
        self.make("empty.mov", "format=yuva444p10le", "yuva444p10le")
        _, warnings = ins.check_files(self.root, self.resolved("empty.mov"))
        self.assertTrue(any("transparent" in w for w in warnings))

    def test_no_alpha_is_an_error(self):
        self.make("solid.mov", "format=yuv422p10le", "yuv422p10le")
        errors, _ = ins.check_files(self.root, self.resolved("solid.mov"))
        self.assertTrue(any("no alpha" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
