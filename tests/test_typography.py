"""Typography, captions and text animation (creator's checklist, 2026-12-21): stroke/shadow/background treatments as
data, card exits, motion paths and text attached to a tracked face."""

import unittest

from reels.plan import inserts as I
from reels.render import captions_ass as C
from reels.render import keyframes as kf


class TreatmentTests(unittest.TestCase):
    def test_library_keeps_the_existing_looks_exactly(self):
        t = C.text_treatments()
        self.assertEqual((t["outline"]["border"], t["outline"]["edge"], t["outline"]["shadow"]), (1, 7, 0))
        self.assertEqual((t["shadow"]["edge"], t["shadow"]["shadow"], t["shadow"]["back"]), (1.5, 4, "&H80000000"))
        self.assertEqual(t["shadow"]["low_contrast"], "halo")
        self.assertEqual(t["outline"]["low_contrast"], "backing")
        for tid, spec in t.items():
            self.assertIn(spec.get("low_contrast"), t, tid)
            self.assertTrue(spec.get("use") and spec.get("avoid"), tid)


class ExitTests(unittest.TestCase):
    def ev(self, a, b, text="{\\fad(140,0)}HELLO", style="Latin"):
        return f"Dialogue: 0,{C._ass_time(a)},{C._ass_time(b)},{style},,0,0,0,,{text}"

    def test_exit_only_before_a_pause(self):
        spec = C.caption_exits()["blur-out"]
        events = [self.ev(0, 1.0), self.ev(1.0, 2.0, "WORLD"), self.ev(3.0, 4.0, "{\\fad(140,0)}AGAIN"), self.ev(4.0, 5.0, "TAG", "Tag")]
        out = C.with_exits(events, spec, 0.15)
        self.assertEqual(out[0], events[0])                            # hands straight to the next card: a cut
        self.assertIn("\\fad(0,160)", out[1])                          # a pause follows: it leaves
        self.assertIn("\\t(840,1000,\\blur6)", out[1])
        self.assertIn("\\fad(140,160)", out[2])                        # its own entrance fade is kept
        self.assertEqual(out[3], events[3])                            # labels keep their hard cut

    def test_every_motion_names_a_real_exit(self):
        exits = C.caption_exits()
        for mid, spec in C.motion_library().items():
            if mid is not None:
                self.assertIn(spec.get("exit", "none"), exits, mid)


class PathTests(unittest.TestCase):
    def test_paths_are_curves(self):
        self.assertEqual(kf.validate_moves(), [])
        for mid in ("arc-in", "swoop-up", "orbit-drift", "exit-arc"):
            keys = kf.move_keys(mid)
            self.assertIn("x", keys)
            self.assertIn("y", keys)
            ex = [k.get("ease") for k in keys["x"][1:]]
            ey = [k.get("ease") for k in keys["y"][1:]]
            self.assertNotEqual(ex, ey, mid)                           # different easings: the path bends
            motion = I.insert_motion({"move": mid}, {}, 10.0, 13.0, "overlay")
            self.assertTrue(motion["x"].keys)


class FollowTests(unittest.TestCase):
    def faces(self, path):
        return [(t, (int(540 + dx * 1080) - 100, int(700 + dy * 1920) - 100, 200, 200)) for t, dx, dy in path]

    def test_rides_the_head_and_holds_at_a_cut(self):
        path = [(10 + k * 0.1, 0.004 * k, 0.0) for k in range(21)]                         # a slow drift right
        tr = I.follow_track(10.0, 12.0, self.faces(path))
        self.assertGreater(tr["x"].keys[-1].v, 0.05)
        self.assertAlmostEqual(tr["x"].keys[0].v, 0.0, places=3)
        cut = [(10 + k * 0.1, 0.004 * k if k < 10 else 0.4, 0.0) for k in range(21)]      # the shot changes at 11 s
        held = I.follow_track(10.0, 12.0, self.faces(cut))
        self.assertLess(max(k.v for k in held["x"].keys), 0.05)                           # never flies across
        self.assertIsNone(I.follow_track(10.0, 12.0, self.faces([(10 + k * 0.1, 0.0, 0.0) for k in range(21)])))

    def test_plan_entry(self):
        plan = {"inserts": [{"id": "x", "file": "inserts/x.mov", "from_word": "w_0001", "to_word": "w_0002", "follow": "face"},
                            {"id": "y", "file": "inserts/y.mov", "from_word": "w_0001", "to_word": "w_0002", "follow": "hand"}]}
        from tests.test_speech_design import words_of
        from reels.plan.schema import Resolved

        ws = words_of([("a", 0.0, 0.4), ("b", 0.5, 0.9)])
        seg = Resolved(id="s", source=ws[0].source, start=0.0, end=1.0, zoom=1.0, word_ids=[w.id for w in ws],
                       center={}, text="a b", reason="")
        ins, errs, _ = I.resolve(plan, [seg], ws, 1.0)
        self.assertEqual(next(i for i in ins if i.id == "x").follow, "face")
        self.assertTrue(any("follow must be" in e for e in errs))


if __name__ == "__main__":
    unittest.main()
