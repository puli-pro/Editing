"""Phase 17 hands: the model is the one we pinned, hands are measured once and cached, and placement and captions keep
clear of them (gesturing ones first)."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from reels.ingest import hands as H
from reels.plan import caption_routing as CR
from reels.plan import placement as PL
from reels.plan.inserts import Insert, painted_rect

ZONE = {"x": [65, 1015], "y": [270, 1470], "band_top": 1340, "band_bottom": 1470}


def hand(t, x, y, side="Left", w=0.1, h=0.1):
    return {"x0": x, "y0": y, "x1": x + w, "y1": y + h, "wrist": {"x": x + w / 2, "y": y + h}, "side": side, "score": 0.9}


class ModelTests(unittest.TestCase):
    def test_the_pinned_model_on_disk_is_the_verified_file(self):
        p = H.model_path()
        if not p.exists():
            self.skipTest("run `uv run reels setup --hands`")
        self.assertEqual(p.stat().st_size, H.MODEL["bytes"])
        self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), H.MODEL["sha256"])
        self.assertEqual(H.MODEL["licence"], "Apache-2.0")
        self.assertEqual(len(H.MODEL["revision"]), 40, "pinned to one commit, never `main`")

    def test_a_download_that_does_not_match_is_refused_and_removed(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "hand_landmarker.task"

            class Resp:
                def __enter__(self): return self
                def __exit__(self, *a): return False
                def read(self): return b"not the model"
            with mock.patch.object(H, "model_path", return_value=target), mock.patch.object(H.urllib.request, "urlopen", return_value=Resp()):
                with self.assertRaises(RuntimeError):
                    H.ensure_model(log=lambda *_: None)
            self.assertFalse(target.exists())
            self.assertFalse(target.with_suffix(".part").exists())

    def test_a_token_is_sent_only_when_one_is_set(self):
        seen = {}

        class Resp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b"x"

        def fake(req):
            seen["auth"] = req.get_header("Authorization")
            return Resp()
        with tempfile.TemporaryDirectory() as d, mock.patch.object(H, "model_path", return_value=Path(d) / "m.task"), \
                mock.patch.object(H.urllib.request, "urlopen", fake), mock.patch.dict(H.os.environ, {}, clear=False):
            H.os.environ.pop("HF_TOKEN", None)
            with self.assertRaises(RuntimeError):
                H.ensure_model(log=lambda *_: None)
        self.assertIsNone(seen["auth"])


class CacheTests(unittest.TestCase):
    def test_ranges_are_padded_and_merged(self):
        self.assertEqual(H.merge_ranges([(1.0, 2.0), (2.3, 3.0), (9.0, 10.0)]), [(0.5, 3.5), (8.5, 10.5)])

    def test_a_cache_that_covers_the_plan_is_fresh_and_anything_else_is_not(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "a.mp4"
            src.write_bytes(b"12345")
            entry = {"available": True, "model": H.MODEL["sha256"], "size": 5, "ranges": [[0.0, 10.0]], "samples": []}
            self.assertTrue(H.fresh(entry, src, [(1.0, 9.0)]))
            self.assertFalse(H.fresh(entry, src, [(1.0, 12.0)]), "a stretch the cache does not cover")
            self.assertFalse(H.fresh({**entry, "size": 6}, src, [(1.0, 2.0)]), "a different file")
            self.assertFalse(H.fresh({**entry, "model": "other"}, src, [(1.0, 2.0)]), "a different model")
            self.assertFalse(H.fresh(None, src, [(1.0, 2.0)]))


class GestureTests(unittest.TestCase):
    def test_a_travelling_wrist_is_gesturing_and_a_still_one_is_resting(self):
        s = [{"t": 0.0, "hands": [hand(0, 0.1, 0.5)]}, {"t": 0.33, "hands": [hand(0, 0.3, 0.5)]},
             {"t": 0.66, "hands": [hand(0, 0.3, 0.5)]}, {"t": 1.0, "hands": [hand(0, 0.3, 0.5)]}]
        a = H.annotate(s)
        self.assertTrue(a[0]["hands"][0]["moving"] and a[1]["hands"][0]["moving"])
        self.assertFalse(a[3]["hands"][0]["moving"])
        self.assertGreater(H.activity(s), 0.0)
        self.assertEqual(H.activity([]), 0.0)

    def test_two_hands_are_matched_by_side_not_swapped(self):
        s = [{"t": 0.0, "hands": [hand(0, 0.1, 0.5, "Left"), hand(0, 0.7, 0.5, "Right")]},
             {"t": 0.33, "hands": [hand(0, 0.1, 0.5, "Left"), hand(0, 0.7, 0.5, "Right")]}]
        self.assertFalse(any(h["moving"] for x in H.annotate(s) for h in x["hands"]))

    def test_the_cache_is_not_modified_by_annotating(self):
        s = [{"t": 0.0, "hands": [hand(0, 0.1, 0.5)]}]
        H.annotate(s)
        self.assertNotIn("moving", s[0]["hands"][0])

    def test_tiles_see_the_same_hand_once(self):
        a, b = hand(0, 0.1, 0.1), hand(0, 0.11, 0.11)
        a["score"], b["score"] = 0.9, 0.8
        self.assertEqual(len(H._dedupe([a, b])), 1)


class OutputMappingTests(unittest.TestCase):
    def test_hands_land_through_the_crop_and_the_layout_like_faces(self):
        from reels.qa.checks import hands_in_output
        info = {"segments": [{"source": "a.mp4", "start": 0.0, "end": 2.0, "crop": {"w": 1080, "h": 1920, "x": 0, "y": 0}, "layout": None}]}
        hands = {"a.mp4": {"samples": [{"t": 1.0, "hands": [hand(0, 0.25, 0.5, w=0.2, h=0.1)]},
                                       {"t": 5.0, "hands": [hand(0, 0.25, 0.5)]}]}}
        out = hands_in_output(info, hands, {"a.mp4": {"width": 1080, "height": 1920}})
        self.assertEqual(len(out), 1, "a sighting outside the segment is not counted")
        t, box, moving = out[0]
        self.assertEqual((t, box), (1.0, (270, 960, 486, 1152)))
        info["segments"][0]["layout"] = {"mode": "lower_stage"}
        win = hands_in_output(info, hands, {"a.mp4": {"width": 1080, "height": 1920}})[0][1]
        self.assertLess(win[2] - win[0], 216, "the speaker window shrinks the hand with the picture")
        self.assertEqual(hands_in_output(info, {}, {"a.mp4": {"width": 1080, "height": 1920}}), [])

    def test_a_moving_crop_moves_the_hands_with_it(self):
        from reels.qa.checks import hands_in_output
        c = {"w": 540, "h": 960, "x": 0, "y": 0, "path": [(0.0, 0.0, 0.0), (2.0, 0.0, 400.0)]}
        info = {"segments": [{"source": "a.mp4", "start": 0.0, "end": 2.0, "crop": c, "layout": None}]}
        hands = {"a.mp4": {"samples": [{"t": 0.0, "hands": [hand(0, 0.1, 0.5)]}, {"t": 2.0, "hands": [hand(0, 0.1, 0.5)]}]}}
        out = hands_in_output(info, hands, {"a.mp4": {"width": 1080, "height": 1920}})
        self.assertGreater(out[0][1][1], out[1][1][1] + 600, "the same hand sits higher once the window has moved down")


class AvoidHandsTests(unittest.TestCase):
    FACE = [(1.0, (420, 500, 660, 760))]

    def ins(self, **kw):
        base = dict(id="p", file="inserts/p.mov", start=0.0, end=2.0, x=0.5, y=0.78, scale=0.5, reason="r",
                    width=1000, height=300, mode="overlay", place="auto")
        base.update(kw)
        return Insert(**base)

    def test_a_graphic_keeps_off_a_gesturing_hand(self):
        hands = [(1.0, (300, 1100, 780, 1500), True)]
        x, y, s, why = PL.place(self.ins(), self.FACE, ZONE, None, hands)
        r = painted_rect(self.ins(x=x, y=y, scale=s))
        self.assertTrue(r[2] <= 300 - PL.HAND_AIR or r[0] >= 780 + PL.HAND_AIR or r[3] <= 1100 - PL.HAND_AIR or r[1] >= 1500 + PL.HAND_AIR)

    def test_a_resting_hand_is_a_preference_not_a_wall(self):
        wide = [(1.0, (65, 270, 1015, 1330), False)]
        spot = PL.place(self.ins(), self.FACE, ZONE, None, wide)
        self.assertIsNotNone(spot, "it still finds the least-bad spot")

    def test_hands_in_another_moment_are_ignored(self):
        later = [(9.0, (0, 0, 1080, 1920), True)]
        self.assertNotIn("over a hand", PL.place(self.ins(), self.FACE, ZONE, None, later)[3])

    def test_with_no_room_the_reason_says_a_hand_is_covered(self):
        everywhere = [(1.0, (0, 270, 1080, 1470), True)]
        spot = PL.place(self.ins(), [(1.0, (420, 500, 660, 700))], ZONE, None, everywhere)
        self.assertTrue(spot is None or "hand" in spot[3])

    def test_no_hand_data_gives_the_old_placement(self):
        self.assertEqual(PL.place(self.ins(), self.FACE, ZONE, None, None), PL.place(self.ins(), self.FACE, ZONE, None, []))


class CaptionHandsTests(unittest.TestCase):
    FACE = [(t, (400, 500, 680, 800)) for t in (1.0, 1.33, 1.66)]

    def test_a_hand_that_stays_in_the_band_moves_the_captions_up_to_free_space(self):
        band_hand = [(t, (300, 1350, 700, 1470), True) for t in (1.0, 1.33, 1.66)]
        r = CR.routes(self.FACE, ZONE, hands=band_hand)
        self.assertEqual(len(r), 1)
        self.assertLess(r[0][2] + CR.CARD_H, 1350, "the strip is clear of the hand")

    def test_a_passing_hand_does_not_make_the_captions_jump(self):
        self.assertEqual(CR.routes(self.FACE, ZONE, hands=[(1.0, (300, 1350, 700, 1470), True)]), [])

    def test_a_hand_resting_in_the_band_leaves_the_captions_alone(self):
        rest = [(t, (300, 1350, 700, 1470), False) for t in (1.0, 1.33, 1.66)]
        self.assertEqual(CR.routes(self.FACE, ZONE, hands=rest), [])

    def test_the_face_rule_wins_when_hands_leave_no_clear_strip(self):
        faces = [(t, (400, 1050, 680, 1400)) for t in (1.0, 1.33)]
        hands = [(t, (65, 270, 1015, 1000), True) for t in (1.0, 1.33)]
        r = CR.routes(faces, ZONE, hands=hands)
        self.assertEqual(len(r), 1, "the captions still leave the face")

    def test_without_hands_nothing_changes(self):
        faces = [(t, (400, 1050, 680, 1400)) for t in (1.0, 1.5)]
        self.assertEqual(CR.routes(faces, ZONE), CR.routes(faces, ZONE, hands=[]))


class RealFootageTests(unittest.TestCase):
    def test_the_real_model_finds_hands_in_a_real_clip(self):
        root = Path(__file__).resolve().parents[1] / "projects" / "video-2-e2e" / "raw" / "Video_2.mp4"
        if not (root.exists() and H.model_path().exists()):
            self.skipTest("needs the video-2-e2e project and the hand model")
        out = H.detect_hands(root, 1080, 1920, [(16.0, 19.0)])
        self.assertTrue(out["available"])
        self.assertGreaterEqual(len(out["samples"]), 3, "he gestures with a hand in front of the camera")
        for s in out["samples"]:
            for h in s["hands"]:
                self.assertTrue(0 <= h["x0"] < h["x1"] <= 1 and 0 <= h["y0"] < h["y1"] <= 1)


if __name__ == "__main__":
    unittest.main()
