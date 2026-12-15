"""Phase 17 (slices 4+): caption routing, compositor placement."""
import unittest

from reels.render import layout as L

from reels.plan import caption_routing as CR
from reels.plan import placement as PL
from reels.plan.inserts import Insert, face_hits

ZONE = {"x": [65, 1015], "y": [270, 1470], "band_top": 1340, "band_bottom": 1470}


class CaptionRoutingTests(unittest.TestCase):
    def test_a_face_in_the_band_moves_the_captions_above_the_head(self):
        faces = [(t, (400, 1050, 680, 1400)) for t in (1.0, 1.5, 2.0)]
        r = CR.routes(faces, ZONE)
        self.assertEqual(len(r), 1)
        a, b, y = r[0]
        self.assertLess(a, 1.0)
        self.assertGreater(b, 2.0)
        self.assertLessEqual(y + CR.CARD_H, 1050 - int(0.8 * 350), "above the hair")
        self.assertGreaterEqual(y, ZONE["y"][0])

    def test_a_chin_well_above_the_band_needs_no_route(self):
        self.assertEqual(CR.routes([(1.0, (400, 500, 680, 800))], ZONE), [])

    def test_below_the_chin_is_preferred_when_it_fits(self):
        faces = [(1.0, (400, 700, 680, 1000)), (1.5, (400, 700, 680, 1000))]
        zone = {"x": [65, 1015], "y": [270, 1250]}
        for_b = CR.routes([(1.0, (400, 900, 680, 1190))], zone)         # chin 1190: band 1080-1250 is hit; below does not fit
        self.assertTrue(for_b and for_b[0][2] < 900)
        self.assertEqual(CR.routes(faces, zone), [])

    def test_separate_stretches_get_separate_windows(self):
        faces = [(1.0, (400, 1050, 680, 1400)), (1.5, (400, 1050, 680, 1400)), (6.0, (400, 1050, 680, 1400))]
        self.assertEqual(len(CR.routes(faces, ZONE)), 2)

    def test_a_window_stops_at_the_cut_after_its_faces(self):
        # two-tutorials test run (2026-12-14): the strip chosen for a speaker in a window layout ran 0.25 s past the
        # cut into a full-frame shot, where it sat on the mouth.
        faces = [(t, (400, 1050, 680, 1400)) for t in (44.0, 44.5, 45.0)] + [(45.5, (300, 500, 780, 1000))]
        (a, b, _), = CR.routes(faces, ZONE, cuts=[30.0, 45.09])
        self.assertGreater(b, 45.0)
        self.assertLessEqual(b, 45.09)
        (a2, b2, _), = CR.routes(faces, ZONE)
        self.assertGreater(b2, 45.09, "without cuts the window keeps its half-step reach")

    def test_each_shot_gets_its_own_window_at_a_cut(self):
        # Draft 7 (2026-12-15): one strip for faces from two shots (a window layout, then full frame) was chosen for the
        # first and sat on the mouth in the second. Each shot now decides its own strip; together they still cover all.
        faces = [(t, (400, 1050, 680, 1400)) for t in (1.0, 1.5)] + [(t, (300, 900, 780, 1400)) for t in (2.0, 2.5)]
        r = CR.routes(faces, ZONE, cuts=[1.7])
        self.assertEqual(len(r), 2)
        self.assertLessEqual(r[0][1], 1.7)
        self.assertGreaterEqual(r[1][0], 1.7)
        self.assertLess(r[0][0], 1.0)
        self.assertGreater(r[1][1], 2.5)

    def test_a_sample_on_the_cut_stays_with_the_shot_that_ends(self):
        # Draft 8 (2026-12-15): the old shot's last sample sat exactly on the cut at 15.0 s and got a strip of its own
        # that ran into the next, full-frame shot over the mouth.
        faces = [(t, (720, 1147, 914, 1340)) for t in (14.0, 14.333, 14.667, 15.0)] + \
                [(t, (413, 814, 691, 1092)) for t in (15.18, 15.51)]
        r = CR.routes(faces, ZONE, cuts=[11.93, 15.0, 19.77])
        self.assertEqual(len(r), 1)
        self.assertLessEqual(r[0][1], 15.0)

    def test_cut_times_add_up_segment_lengths(self):
        from types import SimpleNamespace as N
        self.assertEqual(CR.cut_times([N(start=10, end=12.5), N(start=0, end=3), N(start=5, end=6)]), [2.5, 5.5])

    def test_group_shots_with_no_free_strip_are_reported_not_hidden(self):
        faces = [(1.0, (364, 588, 687, 911)), (1.0, (540, 1157, 936, 1553))]
        self.assertEqual(CR.routes(faces, ZONE), [])
        self.assertTrue(CR.check([], faces, ZONE))

    def test_the_caption_builder_positions_routed_cards_and_keeps_quiet_windows(self):
        from reels.plan.schema import Resolved
        from reels.render.captions_ass import build_ass
        from tests.test_phase16 import narrate
        w = narrate(["one two three four five six"], step=0.5)
        seg = [Resolved("a", w[0].source, w[0].start, w[-1].end + 0.2, 1.0, None, [x.id for x in w], "", "", 0)]
        platform = {"safe_zone": {"x": [65, 1015], "y": [270, 1470]}, "caption_band": {"y": [1340, 1470]}}
        ass = build_ass(seg, w, {}, {"captions": {}}, platform, routes=[(0.0, 100.0, 600)])
        self.assertIn("\\an8\\pos(540,600)", ass)
        quiet = build_ass(seg, w, {}, {"captions": {}}, platform, routes=[(0.0, 100.0, 600)], quiet=[(0.0, 100.0)])
        self.assertNotIn("Dialogue", quiet, "a route must not bring back captions a card suppressed")

    def test_a_card_that_starts_just_before_a_route_ends_stays_in_the_band(self):
        from reels.plan.schema import Resolved
        from reels.render.captions_ass import build_ass
        from tests.test_phase16 import narrate
        w = narrate(["one two three four five six"], step=0.5)
        seg = [Resolved("a", w[0].source, w[0].start, w[-1].end + 0.2, 1.0, None, [x.id for x in w], "", "", 0)]
        platform = {"safe_zone": {"x": [65, 1015], "y": [270, 1470]}, "caption_band": {"y": [1340, 1470]}}
        first = [ln for ln in build_ass(seg, w, {}, {"captions": {}}, platform).splitlines() if ln.startswith("Dialogue")][0]
        t0 = sum(float(p) * m for p, m in zip(first.split(",")[1].split(":"), (3600, 60, 1)))
        ass = build_ass(seg, w, {}, {"captions": {}}, platform, routes=[(0.0, t0 + 0.02, 600)])
        self.assertNotIn("\\pos(540,600)", ass.splitlines()[[i for i, ln in enumerate(ass.splitlines()) if ln.startswith("Dialogue")][0]])


class PlacementTests(unittest.TestCase):
    def ins(self, **kw):
        base = dict(id="p", file="inserts/p.mov", start=0.0, end=2.0, x=0.5, y=0.6, scale=0.6, reason="r", width=1000, height=300, mode="overlay", place="auto")
        base.update(kw)
        return Insert(**base)

    FACE = [(1.0, (420, 700, 660, 960))]
    LOW = [(1.0, (420, 900, 660, 1160))]

    def test_it_never_sits_on_the_face(self):
        spot = PL.place(self.ins(), self.FACE, ZONE)
        x, y, scale, _ = spot
        placed = self.ins(x=x, y=y, scale=scale)
        self.assertEqual(face_hits([placed], self.FACE), [])

    def test_it_keeps_off_the_body_when_there_is_room(self):
        x, y, scale, why = PL.place(self.ins(), self.LOW, ZONE)
        from reels.plan.inserts import painted_rect
        r = painted_rect(self.ins(x=x, y=y, scale=scale))
        body = PL.body_zone(self.LOW[0][1])
        self.assertEqual(PL._overlap(r, body), 0)
        self.assertNotIn("body", why)

    def test_lead_room_is_the_side_with_more_space(self):
        self.assertEqual(PL.lead_side([(100, 0, 300, 100)]), 1)
        self.assertEqual(PL.lead_side([(700, 0, 900, 100)]), -1)

    def test_a_graphic_too_big_to_fit_shrinks_but_not_below_sixty_percent(self):
        big = self.ins(scale=0.95)
        spot = PL.place(big, self.FACE, ZONE)
        self.assertTrue(spot is None or spot[2] >= 0.95 * PL.MIN_SHRINK - 0.01)

    def test_no_room_is_reported_as_none(self):
        full = [(1.0, (65, 270, 1015, 1470))]
        self.assertIsNone(PL.place(self.ins(), full, ZONE))

    def test_the_plan_accepts_place_auto_and_rejects_other_values(self):
        from reels.plan.inserts import resolve
        from reels.plan.schema import Resolved
        from tests.test_phase16 import narrate
        w = narrate(["one two three four five six"])
        seg = [Resolved("a", w[0].source, w[0].start, w[-1].end + 0.2, 1.0, None, [x.id for x in w], "", "", 0)]
        mk = lambda place: {"inserts": [{"id": "p", "file": "inserts/p.mov", "from_word": w[1].id, "to_word": w[3].id, "reason": "x", "place": place}]}
        ins, errs, _ = resolve(mk("auto"), seg, w, 30.0)
        self.assertEqual((errs, ins[0].place), ([], "auto"))
        self.assertTrue(resolve(mk("middle"), seg, w, 30.0)[1])


if __name__ == "__main__":
    unittest.main()


class GridTests(unittest.TestCase):
    def test_eyes_land_on_the_eye_line_at_every_zoom(self):
        from reels.render.graph import EYE_LINE, crop_for
        for z in (1.15, 1.25, 1.4):
            c = crop_for(1080, 1920, z, {"cx": 0.5, "cy": 0.47}, {"x": 0.5, "y": 0.44})
            self.assertAlmostEqual((0.44 * 1920 - c.y) / c.h, EYE_LINE, delta=0.01)

    def test_without_eyes_framing_is_unchanged(self):
        from reels.render.graph import crop_for
        self.assertEqual(crop_for(1080, 1920, 1.25, {"cx": 0.5, "cy": 0.47}),
                         crop_for(1080, 1920, 1.25, {"cx": 0.5, "cy": 0.47}, None))

    def test_the_pivot_follows_the_grid(self):
        from reels.render.graph import EYE_LINE, push_chain
        self.assertIn(f"ih*{EYE_LINE}", push_chain(1.1, 60, EYE_LINE))
        self.assertIn("ih*0.4-", push_chain(1.1, 60))

    def test_eye_for_picks_the_face_nearest_the_crop_centre(self):
        from reels.ingest.faces import eye_for
        info = {"samples": [{"t": t, "faces": [{"cx": 0.3, "cy": .4, "w": .1, "h": .1, "eye": {"x": .3, "y": .38}},
                                               {"cx": 0.7, "cy": .4, "w": .1, "h": .1, "eye": {"x": .7, "y": .41}}]} for t in (1, 2, 3)]}
        self.assertEqual(eye_for(info, 0, 5, {"cx": 0.68, "cy": .4})["y"], 0.41)
        self.assertIsNone(eye_for({"samples": []}, 0, 5, None))


class LayoutPlannerTests(unittest.TestCase):
    def setUp(self):
        from reels.plan.schema import Resolved
        from tests.test_phase16 import narrate
        self.w = narrate(["one two three four five six seven eight nine ten"], step=0.5)
        ids = [x.id for x in self.w]
        self.seg = Resolved("a", self.w[0].source, self.w[0].start, self.w[-1].end + 0.2, 1.0, None, ids, "", "", 0)
        self.story = {"nodes": [{"id": "n1", "role": "hook", "from_word": ids[0], "to_word": ids[-1]}]}

    def graphic(self, **kw):
        base = dict(id="g", file="inserts/g.mov", start=0.5, end=4.0, x=0.5, y=0.5, scale=0.95, reason="r",
                    width=1000, height=400, mode="overlay", content=(0.0, 0.0, 1.0, 1.0))
        base.update(kw)
        return Insert(**base)

    def test_a_large_graphic_moves_the_speaker_into_a_window_and_fits_the_stage(self):
        from reels.plan import layouts as LO
        from reels.render import layout as L
        p = LO.plan([self.seg], [self.graphic()], None, self.w)
        self.assertEqual(p["segments"][0]["layout"]["mode"], "lower_stage")
        s = p["segments"][0]["slots"][0]
        fitted = self.graphic(x=s["x"], y=s["y"], scale=s["scale"])
        from reels.plan.inserts import painted_rect
        r = painted_rect(fitted)
        sx, sy, sw, sh = L.resolve(p["segments"][0]["layout"]).stage
        self.assertTrue(r[0] >= sx and r[2] <= sx + sw and r[1] >= sy and r[3] <= sy + sh + 2)

    def test_a_hook_graphic_with_a_matte_model_puts_the_speaker_in_front(self):
        from reels.plan import layouts as LO
        p = LO.plan([self.seg], [self.graphic()], self.story, self.w, has_matte=True)
        self.assertEqual(p["segments"][0]["layout"]["mode"], "cutout_foreground")
        self.assertEqual(LO.plan([self.seg], [self.graphic()], self.story, self.w)["segments"][0]["layout"]["mode"], "lower_stage")

    def test_a_small_or_short_graphic_leaves_the_framing_alone(self):
        from reels.plan import layouts as LO
        self.assertEqual(LO.plan([self.seg], [self.graphic(scale=0.3)], None, self.w)["segments"], [])
        self.assertEqual(LO.plan([self.seg], [self.graphic(end=1.2)], None, self.w)["segments"], [])

    def test_a_creator_layout_is_never_replaced_and_a_graphic_across_a_cut_is_held(self):
        from reels.plan import layouts as LO
        self.seg.layout = {"mode": "split_50_50"}
        self.assertEqual(LO.plan([self.seg], [self.graphic()], None, self.w)["segments"], [])
        self.seg.layout = None
        from reels.plan.schema import Resolved
        far = Resolved("b", self.seg.source, self.seg.end + 9.0, self.seg.end + 13.0, 1.0, None, ["x"], "", "", 0)
        p = LO.plan([self.seg, far], [self.graphic(end=7.0)], None, self.w)
        self.assertTrue(p["held"] and not p["segments"])
        near = Resolved("b", self.seg.source, self.seg.end, self.seg.end + 4.0, 1.0, None, ["x"], "", "", 0)
        both = LO.plan([self.seg, near], [self.graphic(end=7.0)], None, self.w)
        self.assertEqual([x["id"] for x in both["segments"]], ["a", "b"])
        self.assertEqual(both["segments"][1]["slots"], [])

    def test_apply_writes_layout_and_slot_and_keeps_creator_layouts(self):
        from reels.plan import layouts as LO
        prop = {"segments": [{"id": "a", "layout": {"mode": "lower_stage", "source": "auto"},
                              "slots": [{"insert": "g", "x": 0.5, "y": 0.2, "scale": 0.7}], "reason": ""},
                             {"id": "b", "layout": {"mode": "lower_stage", "source": "auto"}, "slots": [], "reason": ""}],
                "held": []}
        plan = {"segments": [{"id": "a"}, {"id": "b", "layout": {"mode": "split_50_50"}}],
                "inserts": [{"id": "g", "x": 0.5, "y": 0.6, "scale": 0.9, "place": "auto"}]}
        new, rep = LO.apply(plan, prop)
        self.assertEqual(new["segments"][0]["layout"]["mode"], "lower_stage")
        self.assertEqual(new["segments"][1]["layout"]["mode"], "split_50_50")
        self.assertEqual((new["inserts"][0]["y"], "place" in new["inserts"][0]), (0.2, False))
        self.assertEqual(rep["kept_creator"], ["b"])

    def test_a_stage_too_small_holds_the_graphic(self):
        from reels.plan import layouts as LO
        self.assertIsNone(LO.fit_to_stage(self.graphic(), (60, 230, 960, 200)))


import tests.test_phase17 as T17


class SilhouetteTests(T17.CutoutAndGlideTests):
    """The silhouette opener: a dark colourless shape on paper, then the colour comes back (real ffmpeg stills)."""
    SPEC = {"mode": "cutout_foreground", "silhouette_s": 1.0}

    def test_the_opening_frame_is_a_dark_flat_shape_on_a_light_background(self):
        im, lay = self.grab(self.SPEC, None, 0.2, matte=True)
        dx, dy, dw, dh = lay.dst
        person = im.getpixel((dx + dw * 3 // 4, dy + dh // 2))
        paper = im.getpixel((dx + dw // 4, dy + dh // 2))
        self.assertLess(sum(person), 120, "the speaker is nearly black")
        self.assertLess(max(person) - min(person), 25, "and colourless")
        self.assertGreater(sum(paper), 600, "against a light background")

    def test_after_the_reveal_the_speaker_is_back_in_colour(self):
        im, lay = self.grab(self.SPEC, None, 1.7, matte=True)
        dx, dy, dw, dh = lay.dst
        self.assertTrue(self.near(im.getpixel((dx + dw * 3 // 4, dy + dh // 2)), self.src_pixel(810, 960, 1.7), 110))

    def test_only_the_cutout_takes_a_silhouette(self):
        self.assertTrue(L.check({"mode": "lower_stage", "silhouette_s": 1.0}))
        self.assertEqual(L.check(self.SPEC), [])
        self.assertTrue(L.check({"mode": "cutout_foreground", "silhouette_s": 9}))
        self.assertEqual(L.resolve(self.SPEC).background, L.SILHOUETTE_BG)


class BeforeAfterTests(unittest.TestCase):
    def test_two_stage_slots_do_not_overlap_and_stay_in_the_stage(self):
        from reels.plan.inserts import SLOT_GAP, stage_slot
        stage = (60, 230, 960, 446)
        a, b = stage_slot(stage, "left"), stage_slot(stage, "right")
        self.assertGreaterEqual(b[0] - (a[0] + a[2]), SLOT_GAP - 2)
        self.assertLessEqual(b[0] + b[2], stage[0] + stage[2])
        self.assertEqual(stage_slot(stage, "full"), stage)
        top, bottom = stage_slot(stage, "top"), stage_slot(stage, "bottom")
        self.assertLessEqual(top[1] + top[3], bottom[1])
        self.assertTrue(all(v % 2 == 0 for v in a + b))

    def test_the_plan_places_a_before_and_an_after_clip_in_the_stage(self):
        from reels.plan.inserts import resolve
        from reels.plan.schema import Resolved
        from tests.test_phase16 import narrate
        w = narrate(["one two three four five six seven eight"])
        seg = [Resolved("a", w[0].source, w[0].start, w[-1].end + 0.2, 1.0, None, [x.id for x in w], "", "", 0)]
        seg[0].layout = {"mode": "lower_stage"}
        mk = lambda iid, slot: {"id": iid, "file": f"inserts/{iid}.mp4", "mode": "stage", "slot": slot,
                                "from_word": w[1].id, "to_word": w[5].id, "reason": "x"}
        ins, errs, _ = resolve({"inserts": [mk("before", "left"), mk("after", "right")]}, seg, w, 30.0)
        self.assertEqual(errs, [])
        self.assertEqual(len(ins), 2)
        self.assertLessEqual(ins[0].stage_box[0] + ins[0].stage_box[2], ins[1].stage_box[0])
        self.assertTrue(resolve({"inserts": [mk("c", "middle")]}, seg, w, 30.0)[1])


class JLCutAndVoiceoverTests(unittest.TestCase):
    def setUp(self):
        from reels.plan.schema import Resolved
        from tests.test_phase16 import narrate
        self.w = narrate(["one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen"], step=0.8)
        self.seg = [Resolved("a", self.w[0].source, self.w[0].start, self.w[-1].end + 0.2, 1.0, None, [x.id for x in self.w], "", "", 0)]
        self.total = self.seg[0].end - self.seg[0].start

    def run_(self, entry, plan_extra=None):
        from reels.plan.inserts import resolve
        e = {"id": "p", "file": "inserts/p.mov", "reason": "x", "from_word": self.w[4].id, "to_word": self.w[6].id, **entry}
        return resolve({"inserts": [e], **(plan_extra or {})}, self.seg, self.w, self.total)

    def test_a_j_cut_starts_the_graphic_before_its_words_and_an_l_cut_holds_it_after(self):
        base = self.run_({})[0][0]
        cut = self.run_({"video_in_ms": 250, "video_out_ms": 200})[0][0]
        self.assertAlmostEqual(base.start - cut.start, 0.25, places=2)
        self.assertAlmostEqual(cut.end - base.end, 0.2, places=2)

    def test_offsets_outside_the_range_are_refused(self):
        self.assertTrue(self.run_({"video_in_ms": 900})[1])

    def test_a_stage_clip_with_an_offset_stays_inside_its_shot(self):
        self.seg[0].layout = {"mode": "lower_stage"}
        ins, errs, _ = self.run_({"mode": "stage", "from_word": self.w[0].id, "to_word": self.w[2].id, "video_in_ms": 300})
        self.assertEqual(errs, [])
        self.assertGreaterEqual(ins[0].start, 0.0)

    def test_a_voiceover_card_needs_the_creators_ok(self):
        entry = {"mode": "card", "voiceover": True, "from_word": self.w[3].id, "to_word": self.w[9].id}
        self.assertTrue(any("creator" in e for e in self.run_(entry)[1]))
        ins, errs, warns = self.run_(entry, {"voiceover": {"allow": True}})
        self.assertEqual((errs, warns), ([], []))
        self.assertTrue(ins[0].voiceover)

    def test_a_voiceover_card_is_capped_and_starts_and_ends_on_the_speaker(self):
        ok = {"voiceover": {"allow": True}}
        long = {"mode": "card", "voiceover": True, "from_word": self.w[1].id, "to_word": self.w[15].id}
        self.assertTrue(self.run_(long, ok)[1])
        early = {"mode": "card", "voiceover": True, "from_word": self.w[0].id, "to_word": self.w[3].id}
        self.assertTrue(any("speaker" in e for e in self.run_(early, ok)[1]))


class StageCornersTests(unittest.TestCase):
    def test_the_stage_clip_has_rounded_corners_and_opaque_middle(self):
        import subprocess, tempfile
        from pathlib import Path
        from PIL import Image
        from reels.render.graph import stage_corners
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "c.png"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=400x200:d=1,format=yuv420p",
                            "-vf", stage_corners(400, 200), "-frames:v", "1", str(out)], check=True)
            im = Image.open(out).convert("RGBA")
        self.assertEqual(im.getpixel((0, 0))[3], 0, "the corner is cut away")
        self.assertEqual(im.getpixel((200, 100))[3], 255)
        self.assertEqual(im.getpixel((200, 0))[3], 255, "the straight edges stay")
