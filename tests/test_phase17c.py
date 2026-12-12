"""Phase 17 audit fixes: the window follows the speaker, the eye-line is configurable, headroom is kept, captions and
graphics are decided together. Real FFmpeg where pixels matter."""
import subprocess
import tempfile
import unittest
from pathlib import Path

from reels.ingest.faces import eye_for, eye_track
from reels.plan import caption_routing as CR
from reels.plan import placement as PL
from reels.plan import tracking as TR
from reels.plan.inserts import Insert
from reels.render.graph import EYE_LINE, Crop, crop_at, crop_filter, crop_for

H = 1536.0
ZONE = {"x": [65, 1015], "y": [270, 1470], "band_top": 1340, "band_bottom": 1470}


def samples(ys, xs=None, step=0.25):
    xs = xs or [200.0] * len(ys)
    return [(i * step, x, y) for i, (x, y) in enumerate(zip(xs, ys))]


class FollowTests(unittest.TestCase):
    def test_a_still_speaker_gets_no_path(self):
        self.assertEqual(TR.follow(samples([300, 305, 298, 302, 301, 299]), H, 1.5), ())

    def test_landmark_flutter_inside_the_dead_band_is_ignored(self):
        self.assertEqual(TR.follow(samples([300, 320, 285, 315, 290, 310]), H, 1.5), ())

    def test_one_bad_sample_cannot_move_the_frame(self):
        self.assertEqual(TR.follow(samples([300, 300, 700, 300, 300, 300]), H, 1.5), ())

    def test_a_speaker_who_leans_back_moves_the_window_with_them(self):
        path = TR.follow(samples([300, 300, 300, 420, 540, 600, 600, 600]), H, 2.0)
        self.assertTrue(path)
        self.assertGreater(path[-1][2], 450)
        ys = [k[2] for k in path]
        self.assertEqual(ys, sorted(ys), "it moves one way, no wobble")

    def test_moves_left_and_right_are_followed_too(self):
        right = TR.follow(samples([300] * 8, [100, 100, 100, 220, 340, 400, 400, 400]), H, 2.0)
        left = TR.follow(samples([300] * 8, [400, 400, 400, 280, 160, 100, 100, 100]), H, 2.0)
        self.assertGreater(right[-1][1], right[0][1] + 150)
        self.assertLess(left[-1][1], left[0][1] - 150)

    def test_the_move_is_a_glide_never_a_snap(self):
        path = TR.follow(samples([0, 0, 0, 900, 900, 900, 900, 900, 900]), H, 2.25)
        for (t0, _, y0), (t1, _, y1) in zip(path, path[1:]):
            self.assertLessEqual(abs(y1 - y0), TR.MAX_SPEED * H * (t1 - t0) + 1.0)

    def test_the_path_stays_short_and_starts_at_zero_and_ends_at_the_segment_end(self):
        path = TR.follow(samples([i * 12 for i in range(40)], step=0.1), H, 4.0)
        self.assertLessEqual(len(path), TR.MAX_KEYS)
        self.assertEqual(path[0][0], 0.0)
        self.assertGreaterEqual(path[-1][0], 3.9)

    def test_too_few_samples_hold_still(self):
        self.assertEqual(TR.follow(samples([0, 900]), H, 1.0), ())

    def test_crop_at_interpolates_and_holds_outside(self):
        c = Crop(864, 1536, 100, 100, ((0.0, 100.0, 100.0), (1.0, 200.0, 300.0)))
        self.assertEqual(crop_at(c, -1), (100.0, 100.0))
        self.assertEqual(crop_at(c, 0.5), (150.0, 200.0))
        self.assertEqual(crop_at(c, 9), (200.0, 300.0))
        self.assertEqual(crop_at({"x": 7, "y": 9}, 3), (7, 9))


class CropTests(unittest.TestCase):
    def test_a_window_without_a_path_keeps_the_old_filter_string(self):
        self.assertEqual(crop_filter(Crop(864, 1536, 108, 298)), "crop=864:1536:108:298")

    def test_the_eye_line_is_a_target_not_a_fact(self):
        eye = {"x": 0.5, "y": 0.42}
        for line in (0.30, 0.355, 0.40):
            c = crop_for(1080, 1920, 1.3, {"cx": 0.5, "cy": 0.42}, eye, line)
            self.assertAlmostEqual((0.42 * 1920 - c.y) / c.h, line, delta=0.01)
            self.assertAlmostEqual(c.eye_y, line, delta=0.01)

    def test_a_speaker_standing_lower_or_higher_still_lands_on_the_line(self):
        for ey in (0.30, 0.36, 0.42):
            c = crop_for(1080, 1920, 1.3, {"cx": 0.5, "cy": ey}, {"x": 0.5, "y": ey})
            self.assertAlmostEqual(c.eye_y, EYE_LINE, delta=0.01)

    def test_the_hair_is_never_cropped_even_when_it_costs_the_eye_line(self):
        eye = {"x": 0.5, "y": 0.30}
        c = crop_for(1080, 1920, 1.6, {"cx": 0.5, "cy": 0.3}, eye, 0.2, head_top=0.20)
        self.assertLessEqual(c.y, 0.20 * 1920)

    def test_where_the_window_cannot_reach_the_pivot_is_the_real_eye_position(self):
        c = crop_for(1080, 1920, 1.0, {"cx": 0.5, "cy": 0.47}, {"x": 0.5, "y": 0.44})
        self.assertAlmostEqual(c.eye_y, 0.44, delta=0.005, msg="zoom 1.0 cannot move the window: pivot on the actual eyes")

    def test_the_filter_expression_follows_the_path_in_real_ffmpeg(self):
        # a bright 100 px square whose centre moves down the frame; the window follows it, so it stays at the same row
        path = ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (2.0, 0.0, 400.0))
        c = Crop(400, 800, 0, 0, path)
        src = ("color=c=black:s=400x1200:r=30:d=2.2[bg];color=c=white:s=100x100:r=30:d=2.2[sq];"
               "[bg][sq]overlay=x=150:y='if(lt(t,1),200,200+(t-1)*400)'")
        with tempfile.TemporaryDirectory() as d:
            rows = []
            for t in (0.5, 1.5, 1.98):
                out = Path(d) / f"f{t}.png"
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", src, "-vf", crop_filter(c), "-ss", str(t),
                                "-frames:v", "1", str(out)], check=True)
                from PIL import Image
                im = Image.open(out).convert("L")
                ys = [y for y in range(im.height) if im.getpixel((200, y)) > 128]
                rows.append(min(ys))
        self.assertLess(max(rows) - min(rows), 25, f"the square stays on its row while the window follows: {rows}")


class EyeTrackTests(unittest.TestCase):
    def info(self, rows):
        return {"samples": [{"t": t, "faces": fs} for t, fs in rows]}

    def face(self, cx, ey=0.4, eye=True):
        f = {"cx": cx, "cy": ey + 0.02, "w": 0.2, "h": 0.12}
        if eye:
            f["eye"] = {"x": cx, "y": ey}
        return f

    def test_the_speaker_is_the_face_nearest_the_crop_aim(self):
        info = self.info([(t, [self.face(0.25, 0.4), self.face(0.75, 0.5)]) for t in (1, 2, 3)])
        self.assertAlmostEqual(eye_for(info, 0, 5, {"cx": 0.74, "cy": 0.5})["y"], 0.5)

    def test_a_vanished_face_or_hidden_eyes_leave_gaps_not_guesses(self):
        info = self.info([(1, [self.face(0.5, 0.4)]), (2, []), (3, [self.face(0.5, eye=False)]), (4, [self.face(0.5, 0.42)])])
        t = eye_track(info, 0, 5, {"cx": 0.5, "cy": 0.4})
        self.assertEqual([p["t"] for p in t], [1, 4])
        self.assertIsNone(eye_for(self.info([(1, [self.face(0.5, eye=False)])]), 0, 5, None))

    def test_a_person_who_walked_in_is_not_the_speaker(self):
        info = self.info([(1, [self.face(0.9, 0.3)]), (2, [self.face(0.9, 0.3)])])
        self.assertEqual(eye_track(info, 0, 5, {"cx": 0.3, "cy": 0.4}), [])


class FramingTests(unittest.TestCase):
    def setUp(self):
        from reels.plan.schema import Resolved
        self.R = Resolved
        self.probes = {"a.mp4": {"width": 1080, "height": 1920}}

    def seg(self, **kw):
        s = self.R("s", "a.mp4", 0.0, 3.0, 1.3, kw.pop("center", None), ["w1"], "", "", 90)
        s.grid = "eyes"
        for k, v in kw.items():
            setattr(s, k, v)
        return s

    def faces(self, ys, cx=0.5):
        return {"a.mp4": {"center": {"cx": cx, "cy": 0.45}, "samples": [
            {"t": 0.25 * i, "faces": [{"cx": cx, "cy": y + 0.02, "w": 0.2, "h": 0.12, "jaw": 0.1, "eye": {"x": cx, "y": y}}]}
            for i, y in enumerate(ys)]}}

    def test_a_centre_the_creator_set_beats_the_grid(self):
        from reels.render.run import framing_for
        s = self.seg(center={"x": 0.3, "y": 0.5})
        crops, how = framing_for([s], self.probes, self.faces([0.4] * 12))
        self.assertEqual(how, ["plan"])
        self.assertIsNone(crops[0].eye_y)

    def test_a_speaker_who_moves_inside_a_segment_gets_a_following_window(self):
        from reels.render.run import framing_for
        ys = [0.40] * 4 + [0.44, 0.48, 0.50, 0.50, 0.50, 0.50, 0.50, 0.50]
        crops, how = framing_for([self.seg()], self.probes, self.faces(ys))
        self.assertTrue(crops[0].path)
        self.assertIn("following", how[0])
        first, last = crops[0].path[0], crops[0].path[-1]
        self.assertGreater(last[2], first[2] + 100)

    def test_follow_can_be_switched_off_and_a_steady_speaker_stays_static(self):
        from reels.render.run import framing_for
        ys = [0.40] * 4 + [0.44, 0.48, 0.50, 0.50, 0.50, 0.50, 0.50, 0.50]
        self.assertEqual(framing_for([self.seg(follow=False)], self.probes, self.faces(ys))[0][0].path, ())
        self.assertEqual(framing_for([self.seg()], self.probes, self.faces([0.4] * 12))[0][0].path, ())

    def test_no_eye_data_is_said_out_loud_and_keeps_the_old_framing(self):
        from reels.render.run import framing_for
        info = self.faces([0.4] * 12)
        for s in info["a.mp4"]["samples"]:
            del s["faces"][0]["eye"]
        s = self.seg()
        crops, how = framing_for([s], self.probes, info)
        self.assertIn("no eye data", how[0])
        s.grid = ""
        self.assertEqual(crops, framing_for([s], self.probes, info)[0])

    def test_eye_line_is_validated_and_carried_from_the_plan(self):
        from reels.plan.schema import validate
        from tests.test_phase16 import narrate
        w = narrate(["one two three four five six"])
        from tests.test_creative import PLATFORM
        base = {"version": 1, "segments": [{"id": "a", "from_word": w[0].id, "to_word": w[-1].id, "reason": "x"}]}
        dur = {w[0].source: w[-1].end + 1}
        ok = validate({**base, "framing": {"grid": "eyes", "eye_line": 0.38}}, w, dur, PLATFORM, 2.0, {"editorial"})
        self.assertEqual(ok.segments[0].eye_line, 0.38)
        bad = validate({**base, "framing": {"grid": "eyes", "eye_line": 0.9}}, w, dur, PLATFORM, 2.0, {"editorial"})
        self.assertTrue(any("eye_line" in e for e in bad.errors))

    def test_the_split_band_is_aimed_at_the_face_not_at_a_fixed_row(self):
        from reels.render.layout import DEFAULT_BAND_Y, resolve
        from reels.render.run import framing_for
        low = self.seg(layout={"mode": "split_50_50"}, grid="")
        high = self.seg(layout={"mode": "split_50_50"}, grid="")
        framing_for([low], self.probes, self.faces([0.55] * 12))
        framing_for([high], self.probes, self.faces([0.30] * 12))
        self.assertNotEqual(low.layout["band_y"], high.layout["band_y"])
        self.assertEqual(resolve({"mode": "split_50_50"}).src[1], DEFAULT_BAND_Y, "no face data: the old band")
        mine = self.seg(layout={"mode": "split_50_50", "band_y": 100}, grid="")
        framing_for([mine], self.probes, self.faces([0.55] * 12))
        self.assertEqual(mine.layout["band_y"], 100, "the creator's band stays")


class CollisionTests(unittest.TestCase):
    def ins(self, **kw):
        base = dict(id="p", file="inserts/p.mov", start=0.0, end=2.0, x=0.5, y=0.5, scale=0.5, reason="r",
                    width=1000, height=300, mode="overlay", place="auto")
        base.update(kw)
        return Insert(**base)

    FACE = [(1.0, (420, 700, 660, 960))]

    def test_a_graphic_keeps_clear_of_a_caption_strip_and_another_graphic(self):
        from reels.plan.inserts import painted_rect
        strip = (0.0, 2.0, (65, 270, 1015, 440))
        first = PL.place(self.ins(), self.FACE, ZONE, [strip])
        placed = self.ins(x=first[0], y=first[1], scale=first[2])
        r = painted_rect(placed)
        self.assertTrue(r[1] >= 440 + PL.CLEAR or r[3] <= 270 - PL.CLEAR)
        second = PL.place(self.ins(id="q"), self.FACE, ZONE, [strip, (0.0, 2.0, r)])
        r2 = painted_rect(self.ins(x=second[0], y=second[1], scale=second[2]))
        self.assertFalse(r2[0] < r[2] and r[0] < r2[2] and r2[1] < r[3] and r[1] < r2[3], "two graphics never overlap")

    def test_when_nothing_is_free_the_conflict_is_reported_not_hidden(self):
        wall = [(0.0, 2.0, (0, 0, 1080, 1920))]
        spot = PL.place(self.ins(), self.FACE, ZONE, wall)
        self.assertIsNotNone(spot)
        self.assertIn("overlaps", spot[3])

    def test_an_obstacle_in_another_moment_does_not_matter(self):
        later = [(5.0, 6.0, (0, 0, 1080, 1920))]
        self.assertNotIn("overlaps", PL.place(self.ins(), self.FACE, ZONE, later)[3])

    def test_captions_take_the_free_strip_when_a_graphic_holds_the_other(self):
        faces = [(t, (400, 1050, 680, 1400)) for t in (1.0, 1.5)]
        free = CR.routes(faces, ZONE)
        self.assertEqual(len(free), 1)
        y = free[0][2]
        sitting = [(0.0, 3.0, (65, y - 10, 1015, y + CR.CARD_H + 10))]
        self.assertEqual(CR.routes(faces, ZONE, blocked=sitting), [], "the only strip is taken: no route, QA reports it")


class RenderGraphTests(unittest.TestCase):
    def test_the_filtergraph_for_a_following_window_uses_the_expression(self):
        from reels.plan.schema import Resolved
        from reels.render.graph import filtergraph
        s = Resolved("a", "a.mp4", 0.0, 2.0, 1.3, None, ["w"], "", "", 60)
        c = Crop(830, 1476, 100, 200, ((0.0, 100.0, 200.0), (2.0, 100.0, 400.0)), 0.355)
        g = filtergraph([s], [c], None, None, "loudnorm=I=-14")
        self.assertIn("crop=830:1476:'", g)
        plain = filtergraph([s], [Crop(830, 1476, 100, 200)], None, None, "loudnorm=I=-14")
        self.assertIn("crop=830:1476:100:200,", plain)


if __name__ == "__main__":
    unittest.main()


class ConflictReportTests(unittest.TestCase):
    def test_a_group_shot_with_no_free_strip_is_reported_by_the_render_helper(self):
        from reels.render import run as R
        faces = [(1.0, (364, 588, 687, 911)), (1.0, (540, 1157, 936, 1553))]
        orig, orig_h = R.faces_in_frame, R.hands_in_frame
        R.faces_in_frame, R.hands_in_frame = (lambda *a, **k: faces), (lambda *a, **k: [])
        try:
            class Res:
                inserts = []
            platform = {"safe_zone": {"x": [65, 1015], "y": [270, 1470]}, "caption_band": {"y": [1340, 1470]}}
            lines = R.caption_conflicts(None, {}, Res, {}, platform, {})
            self.assertTrue(lines and "no free strip" in lines[0])
            self.assertEqual(R.caption_conflicts(None, {"captions": {"routing": False}}, Res, {}, platform, {}), [])
        finally:
            R.faces_in_frame, R.hands_in_frame = orig, orig_h
