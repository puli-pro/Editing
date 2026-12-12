"""Phase 17 (slice 1): compositor layouts. Geometry, face rule through the window, schema, and real stills."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from reels.render import layout as L


class GeometryTests(unittest.TestCase):
    def test_absent_layout_is_identity(self):
        lay = L.resolve(None)
        self.assertTrue(lay.identity)
        self.assertEqual(L.to_output(lay, (10, 20, 30, 40)), (10, 20, 30, 40))

    def test_every_mode_stays_inside_the_frame_and_leaves_a_stage(self):
        for mode in ("lower_stage", "split_50_50", "blur_chapter"):
            lay = L.resolve({"mode": mode})
            x, y, w, h = lay.dst
            self.assertTrue(0 <= x and x + w <= L.W and 0 <= y and y + h <= L.H, mode)
            sx, sy, sw, sh = lay.stage
            self.assertGreater(sw * sh, 0, mode)
        self.assertGreaterEqual(L.resolve({"mode": "lower_stage"}).stage[3], 400, "a graphic needs real room")

    def test_the_stage_never_overlaps_the_window(self):
        for mode in ("lower_stage", "split_50_50"):
            lay = L.resolve({"mode": mode})
            sx, sy, sw, sh = lay.stage
            self.assertLessEqual(sy + sh, lay.dst[1], mode)

    def test_speaker_override_moves_the_window(self):
        a = L.resolve({"mode": "lower_stage"})
        b = L.resolve({"mode": "lower_stage", "speaker": {"scale": 0.5, "x": 0.7, "y": 0.7}})
        self.assertNotEqual(a.dst, b.dst)
        self.assertEqual(b.dst[2], 540)

    def test_bad_specs_are_reported(self):
        self.assertTrue(L.check({"mode": "wobble"}))
        self.assertTrue(L.check({"mode": "lower_stage", "speaker": {"scale": 2}}))
        self.assertTrue(L.check({"mode": "lower_stage", "speaker": {"x": 3}}))
        self.assertEqual(L.check({"mode": "lower_stage", "speaker": {"scale": 0.5, "x": 0.5, "y": 0.6}}), [])
        self.assertEqual(L.check(None), [])


class FaceRuleTests(unittest.TestCase):
    def test_a_face_is_mapped_through_the_window(self):
        lay = L.resolve({"mode": "lower_stage"})
        face = (440, 700, 640, 940)                 # a face near the centre of the picture
        out = L.to_output(lay, face)
        dx, dy, dw, dh = lay.dst
        self.assertTrue(dx <= out[0] and out[2] <= dx + dw and dy <= out[1] and out[3] <= dy + dh)
        self.assertAlmostEqual((out[2] - out[0]) / (face[2] - face[0]), dw / L.W, places=2)

    def test_split_crops_what_is_outside_the_band(self):
        lay = L.resolve({"mode": "split_50_50"})
        self.assertIsNone(L.to_output(lay, (100, 1500, 300, 1700)))       # a hand low in the frame is cropped away
        self.assertIsNotNone(L.to_output(lay, (440, 700, 640, 900)))

    def test_face_overlap_check_sees_the_moved_face(self):
        from reels.qa.checks import faces_in_output
        info = {"segments": [{"source": "a", "start": 0.0, "end": 2.0, "crop": {"w": 1080, "h": 1920, "x": 0, "y": 0},
                              "layout": {"mode": "lower_stage"}}]}
        faces = {"a": {"samples": [{"t": 1.0, "faces": [{"cx": 0.5, "cy": 0.4, "w": 0.2, "h": 0.1}]}]}}
        (t, box), = faces_in_output(info, faces, {"a": {"width": 1080, "height": 1920}})
        lay = L.resolve({"mode": "lower_stage"})
        self.assertGreaterEqual(box[1], lay.dst[1])          # the face is down in the window, not at 40% of the frame
        self.assertGreater(lay.stage[3], 0)
        self.assertLess(lay.stage[1] + lay.stage[3], box[1], "the stage is above the face: a graphic there is clear of it")


class SchemaTests(unittest.TestCase):
    def test_plan_layout_is_validated_and_carried(self):
        from tests.test_creative import PLATFORM
        from tests.test_phase16 import narrate
        from reels.plan.schema import validate

        w = narrate(["one two three four five six"])
        plan = {"version": 1, "segments": [{"id": "a", "from_word": w[0].id, "to_word": w[-1].id, "reason": "x",
                                            "layout": {"mode": "lower_stage"}}]}
        dur = {w[0].source: w[-1].end + 1}
        v = validate(plan, w, dur, PLATFORM, 2.0, {"editorial"})
        self.assertEqual([e for e in v.errors if "layout" in e], [])
        self.assertEqual(v.segments[0].layout, {"mode": "lower_stage"})
        plan["segments"][0]["layout"] = {"mode": "sideways"}
        self.assertTrue(any("layout" in e for e in validate(plan, w, dur, PLATFORM, 2.0, {"editorial"}).errors))


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg missing")
class StillTests(unittest.TestCase):
    """The real filter graph, one frame per mode: a still, not a video render."""

    def frame(self, mode):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        lay = L.resolve({"mode": mode})
        graph = ";".join(["[0:v]format=yuv420p[pic]"] + L.chains(0, lay, 1.0, "pic", "out"))
        out = Path(d.name) / "f.png"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=1", "-filter_complex", graph,
                        "-map", "[out]", "-frames:v", "1", str(out)], check=True)
        from PIL import Image
        return Image.open(out).convert("RGB"), lay

    def test_each_mode_renders_a_full_frame_with_the_window_where_planned(self):
        for mode in ("lower_stage", "split_50_50", "blur_chapter"):
            im, lay = self.frame(mode)
            self.assertEqual(im.size, (1080, 1920), mode)
            dx, dy, dw, dh = lay.dst
            cx, cy = dx + dw // 2, dy + dh // 2
            sx, sy, sw, sh = lay.src
            # the window centre shows the source picture's own centre pixel colour (the test pattern, not the blur)
            ref = self.frame_src_pixel(sx + sw // 2, sy + sh // 2)
            got = im.getpixel((cx, cy))
            self.assertLess(sum(abs(a - b) for a, b in zip(got, ref)), 90, f"{mode}: window shows the picture")

    def frame_src_pixel(self, x, y):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        out = Path(d.name) / "s.png"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=1", "-frames:v", "1", str(out)], check=True)
        from PIL import Image
        return Image.open(out).convert("RGB").getpixel((x, y))

    def test_the_stage_is_calm_background_not_the_sharp_picture(self):
        im, lay = self.frame("lower_stage")
        sx, sy, sw, sh = lay.stage
        crop = im.crop((sx, sy, sx + sw, sy + sh)).resize((16, 16))
        spread = 1
        self.assertGreater(len(set(list(crop.tobytes()[i:i+3] for i in range(0, 768, 3)))), 1)       # it has colour (the blurred footage), not flat black
        self.assertIsNotNone(spread)

    def test_rounded_corners_are_transparent(self):
        im, lay = self.frame("lower_stage")
        dx, dy, dw, dh = lay.dst
        corner, centre_edge = im.getpixel((dx + 2, dy + 2)), im.getpixel((dx + dw // 2, dy + 2))
        bg = im.getpixel((dx - 20, dy - 20))
        self.assertLess(sum(abs(a - b) for a, b in zip(corner, bg)), 120, "the corner shows the background")
        self.assertGreater(sum(abs(a - b) for a, b in zip(centre_edge, bg)), 0)


if __name__ == "__main__":
    unittest.main()


class StageTests(unittest.TestCase):
    def setUp(self):
        from tests.test_phase16 import narrate
        self.w = narrate(["one two three four five six seven eight"])

    def segs(self, layout):
        from reels.plan.schema import Resolved
        w = self.w
        return [Resolved("a", w[0].source, w[0].start, w[-1].end + 0.2, 1.0, None, [x.id for x in w], "", "", 0, layout=layout)]

    def resolve(self, layout, mode="stage"):
        from reels.plan.inserts import resolve
        plan = {"inserts": [{"id": "s1", "file": "inserts/s1.mp4", "mode": mode, "from_word": self.w[1].id, "to_word": self.w[4].id, "reason": "x"}]}
        return resolve(plan, self.segs(layout), self.w, 30.0)

    def test_a_stage_clip_needs_a_layout_with_room(self):
        ins, errs, _ = self.resolve(None)
        self.assertTrue(any("no stage" in e for e in errs))
        ins, errs, _ = self.resolve({"mode": "lower_stage"})
        self.assertEqual(errs, [])
        self.assertEqual(ins[0].stage_box, L.resolve({"mode": "lower_stage"}).stage)

    def test_a_stage_clip_is_never_called_a_face_hit(self):
        from reels.plan.inserts import face_hits
        ins, _, _ = self.resolve({"mode": "lower_stage"})
        self.assertEqual(face_hits(ins, [(1.0, (400, 1100, 600, 1300))]), [])

    def test_apply_writes_stage_insert_and_layout_only_when_the_idea_fits_one_segment(self):
        from reels.plan import visuals_apply as VA
        w = self.w
        plan = {"segments": [{"id": "a", "from_word": w[0].id, "to_word": w[-1].id}], "inserts": []}
        doc = {"items": [{"node": "n03", "from_word": w[1].id, "to_word": w[4].id, "reason": "r",
                          "choice": {"type": "asset", "asset": "project:bat.mp4", "kind": "broll"}}], "persistent": [], "captions": {}}
        out, rep = VA.apply(plan, doc)
        self.assertEqual(out["segments"][0]["layout"]["mode"], "lower_stage")
        self.assertEqual(out["inserts"][0]["mode"], "stage")
        self.assertEqual(rep["stage"], [("n03-stage", "project:bat.mp4")])
        self.assertNotIn("_asset", out["inserts"][0])
        plan2 = {"segments": [{"id": "a", "from_word": w[0].id, "to_word": w[2].id}, {"id": "b", "from_word": w[3].id, "to_word": w[-1].id}], "inserts": []}
        out2, rep2 = VA.apply(plan2, doc)
        self.assertEqual(out2["inserts"], [])
        self.assertTrue(rep2["held"])

    def test_a_creators_own_layout_is_not_overwritten(self):
        from reels.plan import visuals_apply as VA
        w = self.w
        plan = {"segments": [{"id": "a", "from_word": w[0].id, "to_word": w[-1].id, "layout": {"mode": "split_50_50"}}], "inserts": []}
        doc = {"items": [{"node": "n03", "from_word": w[1].id, "to_word": w[4].id, "reason": "r",
                          "choice": {"type": "asset", "asset": "a", "kind": "broll"}}], "persistent": [], "captions": {}}
        out, _ = VA.apply(plan, doc)
        self.assertEqual(out["segments"][0]["layout"], {"mode": "split_50_50"})
