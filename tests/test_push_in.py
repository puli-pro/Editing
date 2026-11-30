"""Slow push-in (calm-story): plan field, preset default and the zoompan chain."""

import shutil
import subprocess
import unittest

from reels.asr.base import Word
from reels.plan.schema import Resolved, validate
from reels.render.graph import Crop, filtergraph, push_chain

WORDS = [Word(f"w_{n:04d}", "word", n * 1.0, n * 1.0 + 0.5, 0.9, "s_001", "a.mp4") for n in range(1, 6)]
PLATFORM = {"length_seconds": {"target": [1, 60], "max": 180}}


def plan(**seg):
    s = {"id": "a", "from_word": "w_0001", "to_word": "w_0003", "zoom": 1.0, "reason": "r"}
    s.update(seg)
    return {"schema_version": 1, "platform": "reels", "preset": "calm-story", "segments": [s]}


class PushTests(unittest.TestCase):
    def check(self, **seg):
        return validate(plan(**seg), WORDS, {"a.mp4": 10.0}, PLATFORM, 2.0, {"calm-story"})

    def test_push_is_read_and_limited(self):
        self.assertEqual(self.check(push=1.06).segments[0].push, 1.06)
        self.assertIsNone(self.check().segments[0].push)
        self.assertTrue(any("push" in e for e in self.check(push=1.4).errors))

    def test_graph_has_zoompan_only_where_pushed(self):
        segs = [Resolved("a", "a.mp4", 0, 2, 1.0, None, [], "", "", 60),
                Resolved("b", "a.mp4", 2, 4, 1.0, None, [], "", "", 60)]
        g = filtergraph(segs, [Crop(1080, 1920, 0, 0)] * 2, None, None, "anull", pushes=[1.05, 1.0])
        self.assertEqual(g.count("zoompan"), 1)
        self.assertIn("z='1+0.0500*(1-cos(PI*on/59))/2'", g)

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
    def test_chain_runs_and_keeps_the_frame_count(self):
        chain = "fps=30,scale=1080:1920" + push_chain(1.05, 30)
        out = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:d=1:r=30",
                              "-vf", chain, "-f", "null", "-"], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        probe = subprocess.run(["ffmpeg", "-v", "info", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:d=1:r=30",
                                "-vf", chain + ",showinfo", "-f", "null", "-"], capture_output=True, text=True)
        self.assertEqual(probe.stderr.count(" n:"), 30)


if __name__ == "__main__":
    unittest.main()
