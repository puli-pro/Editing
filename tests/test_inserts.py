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
        self.assertIn("enable='gte(t,2.5833)*lt(t,5.0833)'", g)   # half-open [2.6, 5.1) on whole frames
        self.assertLess(g.index("overlay="), g.index("ass=filename"))  # captions stay on top


class InsertFaceTests(unittest.TestCase):
    """Inserts must never sit on a face, on any video."""

    def make(self, y):
        i = ins.Insert("follow", "inserts/f.mov", 1.0, 3.0, 0.5, y, 0.6, "r", 800, 220)
        return i

    FACE = [(2.0, (420, 820, 660, 1060))]         # a face in the lower middle of the frame at 2 s

    def test_insert_over_the_face_is_caught(self):
        self.assertEqual(ins.face_hits([self.make(0.45)], self.FACE), [("follow", 2.0)])

    def test_insert_on_the_hair_counts_as_on_the_face(self):
        # Box bottom at ~790 px: above the detector's box (820) but inside the hair zone (820 - 192 - 60).
        self.assertTrue(ins.face_hits([self.make(0.365)], self.FACE))

    def test_face_outside_the_window_is_ignored(self):
        self.assertEqual(ins.face_hits([self.make(0.35)], [(5.0, self.FACE[0][1])]), [])

    def test_free_spot_avoids_face_hair_and_captions(self):
        zone = {"x": [65, 1015], "y": [270, 1250]}
        y = ins.free_y(self.make(0.45), self.FACE, zone)
        self.assertIsNotNone(y)
        moved = self.make(y)
        self.assertEqual(ins.face_hits([moved], self.FACE), [])
        x0, y0, w, h = ins.box(moved)
        self.assertGreaterEqual(y0, 270)
        self.assertLessEqual(y0 + h, 1250 - ins.CAPTION_BAND_PX)

    def test_free_spot_moves_sideways_when_above_and_below_are_full(self):
        zone = {"x": [65, 1015], "y": [270, 1250]}
        big_face = [(2.0, (380, 700, 700, 1000))]           # head zone 256-824 wide, from ~400 down
        small = ins.Insert("chip", "inserts/c.mov", 1.0, 3.0, 0.5, 0.2, 0.15, "r", 800, 220)
        spot = ins.free_spot(small, big_face, zone)
        self.assertIsNotNone(spot)
        from dataclasses import replace
        self.assertEqual(ins.face_hits([replace(small, x=spot[0], y=spot[1])], big_face), [])

    def test_band_chip_may_use_the_caption_band_and_clears_captions(self):
        from dataclasses import replace

        from reels.render.run import _quiet_windows

        zone = {"x": [65, 1015], "y": [270, 1250]}
        tight = [(2.0, (300, 450, 780, 1000))]              # a close-up: the head reaches past the band's top
        chip = ins.Insert("follow", "inserts/f.mov", 1.0, 3.0, 0.5, 0.6, 0.5, "r", 1200, 300)
        chip.content = (0.3, 0.25, 0.7, 0.85)
        self.assertIsNone(ins.free_spot(chip, tight, zone))  # no room above the band at this size
        band = replace(chip, band=True)
        spot = ins.free_spot(band, tight, zone)
        self.assertIsNotNone(spot)
        self.assertEqual(ins.face_hits([replace(band, x=spot[0], y=spot[1])], tight), [])
        self.assertEqual(_quiet_windows({}, {"captions": {"suppress_during_inserts": False}}, [band]), [(1.0, 3.0)])
        self.assertEqual(_quiet_windows({"display": "full"}, {}, [chip]), [])
        self.assertEqual(_quiet_windows({}, {}, [chip]), [(1.0, 3.0)])      # hybrid (default): a graphic clears captions

    def test_painted_area_not_canvas_decides(self):
        a = ins.Insert("p", "inserts/p.mov", 1.0, 3.0, 0.5, 0.5, 0.5, "r", 1200, 300)
        a.content = (0.25, 0.25, 0.75, 0.75)                # paint is the middle half of the canvas
        x0, y0, x1, y1 = ins.painted_rect(a)
        bx, by, bw, bh = ins.box(a)
        self.assertEqual((x1 - x0), bw // 2)
        self.assertGreater(y0, by)

    def test_no_spot_when_the_face_fills_the_frame(self):
        zone = {"x": [65, 1015], "y": [270, 1250]}
        self.assertIsNone(ins.free_y(self.make(0.35), [(2.0, (0, 300, 1080, 1300))], zone))


class QaCardTests(unittest.TestCase):
    def test_card_is_not_checked_by_qa(self):
        from reels.qa.checks import check_insert_faces

        info = {"inserts": [{"id": "hook", "start": 0.0, "end": 1.0, "box": [0, 0, 1080, 1920], "mode": "card"}]}
        self.assertEqual(check_insert_faces(info, [(0.5, (300, 500, 700, 900))]), [])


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
