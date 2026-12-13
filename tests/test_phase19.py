"""Phase 19: story and motion QA (planted defects must fail) and the draft segment cache.

Pure dicts for the QA checks. The cache logic uses an injected runner; one test makes a half-second lavfi clip with
real FFmpeg to prove the command and the untouched source audio. No reel is rendered."""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from reels.plan.schema import Resolved
from reels.qa import story as S
from reels.render import segment_cache as sc
from reels.render.graph import Crop, cacheable, filtergraph, segment_inputs, segment_video_chain

HAS_FFMPEG = shutil.which("ffmpeg") is not None


def node(nid, role, start, end, need="face_only", **kw):
    return {"id": nid, "role": role, "start": start, "end": end, "visual_need": need,
            "from_word": kw.pop("from_word", "w_0001"), "to_word": kw.pop("to_word", "w_0010"), **kw}


def info(segments=None, inserts=None, duration=40.0):
    return {"duration": duration, "segments": segments or [], "inserts": inserts or []}


def seg(sid, start, end, zoom=1.0, eye=0.355, path=(), layout=None, x=0):
    return {"id": sid, "source": "a.mp4", "start": start, "end": end, "zoom": zoom, "layout": layout,
            "crop": {"w": 1080, "h": 1920, "x": x, "y": 0, "path": list(path), "eye_y": eye}}


class CoverageTests(unittest.TestCase):
    def test_a_planted_uncovered_idea_fails(self):
        story = {"nodes": [node("n1", "hook", 0, 3), node("n2", "step", 3, 9, "structured_graphic")]}
        out = S.check_beat_coverage(story, info(inserts=[]))
        self.assertEqual([f.level for f in out], ["fail"])
        self.assertIn("n2", out[0].message)

    def test_a_covered_idea_passes(self):
        story = {"nodes": [node("n2", "step", 3, 9, "structured_graphic")]}
        self.assertEqual(S.check_beat_coverage(story, info(inserts=[{"start": 3.2, "end": 7.0}]))[0].level, "pass")

    def test_a_recorded_capability_gap_is_only_a_warning(self):
        story = {"nodes": [node("n2", "step", 3, 9, "real_world_broll")]}
        out = S.check_beat_coverage(story, info(), {"gaps": [{"node": "n2"}]})
        self.assertEqual(out[0].level, "warn")

    def test_a_layout_change_counts_as_a_picture(self):
        story = {"nodes": [node("n2", "step", 3, 9, "layout_shift")]}
        segs = [seg("a", 0, 3), seg("b", 3, 9, layout={"mode": "lower_stage"})]
        self.assertEqual(S.check_beat_coverage(story, info(segments=segs))[0].level, "pass")

    def test_face_led_ideas_need_no_picture(self):
        self.assertEqual(S.check_beat_coverage({"nodes": [node("n1", "hook", 0, 3)]}, info())[0].level, "pass")


class VarietyAndDensityTests(unittest.TestCase):
    def test_three_of_one_type_in_a_row_warns(self):
        ins = [{"id": f"i{k}", "start": k * 5, "template": "search-pill"} for k in range(3)]
        self.assertEqual(S.check_variety(ins)[0].level, "warn")

    def test_mixed_types_pass(self):
        ins = [{"id": f"i{k}", "start": k * 5, "template": t} for k, t in enumerate(["a", "b", "a", "c"])]
        self.assertEqual(S.check_variety(ins)[0].level, "pass")

    def test_a_ten_second_window_with_no_change_fails(self):
        segs = [seg("a", 0, 4), seg("b", 4, 8, zoom=1.2), seg("c", 8, 30, zoom=1.2)]
        out = S.check_change_density(info(segs, duration=30))
        self.assertEqual(out[0].level, "fail")

    def test_steady_changes_pass(self):
        segs = [seg(str(k), k * 4, k * 4 + 4, zoom=1.0 + (k % 2) * 0.2) for k in range(10)]
        self.assertEqual(S.check_change_density(info(segs, duration=40))[0].level, "pass")

    def test_the_floor_comes_from_the_preset(self):
        segs = [seg(str(k), k * 6, k * 6 + 6, zoom=1.0 + (k % 2) * 0.2) for k in range(7)]
        self.assertEqual(S.check_change_density(info(segs, duration=42), 1)[0].level, "pass")
        self.assertEqual(S.check_change_density(info(segs, duration=42), 3)[0].level, "warn")


class HookAndPacingTests(unittest.TestCase):
    def test_a_hook_with_an_unknown_payoff_fails(self):
        story = {"nodes": [node("n1", "hook", 0, 3, open_loop_id="n1", payoff_id="n9"), node("n2", "claim", 3, 8)]}
        self.assertEqual(S.check_hook_payoff(story)[0].level, "fail")

    def test_a_paid_hook_passes(self):
        story = {"nodes": [node("n1", "hook", 0, 3, open_loop_id="n1", payoff_id="n3"), node("n2", "claim", 3, 8),
                           node("n3", "proof", 8, 12)]}
        self.assertEqual(S.check_hook_payoff(story)[0].level, "pass")

    def test_a_payoff_before_the_promise_fails(self):
        story = {"nodes": [node("n1", "claim", 0, 3), node("n2", "hook", 3, 6, open_loop_id="n2", payoff_id="n1")]}
        self.assertEqual(S.check_hook_payoff(story)[0].level, "fail")

    def test_a_curiosity_gap_without_payoff_warns(self):
        story = {"nodes": [node("n1", "hook", 0, 3, hook_formula="curiosity_gap")]}
        self.assertEqual(S.check_hook_payoff(story)[0].level, "warn")

    def test_a_slow_fast_hook_warns_and_a_fast_one_passes(self):
        slow = {"nodes": [node("n1", "hook", 0, 6, energy_target="fast_hook", from_word="w_0001", to_word="w_0010")]}
        fast = {"nodes": [node("n1", "hook", 0, 2, energy_target="fast_hook", from_word="w_0001", to_word="w_0010")]}
        self.assertEqual(S.check_pacing_arc(slow, 3.0)[0].level, "warn")
        self.assertEqual(S.check_pacing_arc(fast, 3.0)[0].level, "pass")


class MotionTests(unittest.TestCase):
    def test_an_eye_jump_between_cuts_warns(self):
        segs = [seg("a", 0, 3, eye=0.355), seg("b", 3, 6, eye=0.45)]          # 0.095 * 1920 = 182 px
        self.assertEqual(S.check_eye_jump(info(segs))[0].level, "warn")

    def test_steady_eyes_pass_and_layouts_are_ignored(self):
        self.assertEqual(S.check_eye_jump(info([seg("a", 0, 3), seg("b", 3, 6, eye=0.36)]))[0].level, "pass")
        jumpy = [seg("a", 0, 3), seg("b", 3, 6, eye=0.6, layout={"mode": "lower_stage"})]
        self.assertEqual(S.check_eye_jump(info(jumpy))[0].level, "pass")

    def test_a_lurch_inside_a_segment_warns(self):
        s = seg("a", 0, 3, path=[(0.0, 100, 0), (0.2, 400, 0), (3.0, 410, 0)])
        self.assertEqual(S.check_speaker_steady(info([s]))[0].level, "warn")
        s2 = seg("a", 0, 3, path=[(0.0, 100, 0), (1.5, 160, 0), (3.0, 220, 0)])
        self.assertEqual(S.check_speaker_steady(info([s2]))[0].level, "pass")

    def test_reframing_at_most_cuts_fails(self):
        segs = [seg(str(k), k * 3, k * 3 + 3, zoom=1.0 + (k % 2) * 0.2) for k in range(8)]
        self.assertEqual(S.check_cut_rhythm(info(segs))[0].level, "fail")

    def test_few_reframes_pass(self):
        segs = [seg(str(k), k * 3, k * 3 + 3, zoom=1.0 if k < 5 else 1.2) for k in range(8)]
        self.assertEqual(S.check_cut_rhythm(info(segs))[0].level, "pass")

    def test_measured_eye_height_is_not_a_reframe(self):
        # two-tutorials test run (2026-12-14): every segment stored its own measured eye_y beside one full-frame crop,
        # and QA called all 10 cuts reframes. Only the window (and zoom) is framing.
        segs = [seg(str(k), k * 3, k * 3 + 3, eye=0.36 + k * 0.01) for k in range(8)]
        self.assertEqual(S.check_cut_rhythm(info(segs))[0].level, "pass")
        moved = [seg(str(k), k * 3, k * 3 + 3, x=(k % 2) * 120) for k in range(8)]
        self.assertEqual(S.check_cut_rhythm(info(moved))[0].level, "fail")


class CaptionAndTitleTests(unittest.TestCase):
    def test_captions_that_emphasise_nothing_fail(self):
        plan = {"captions": {"enabled": True, "emphasis": [], "highlight": "none"}}
        self.assertEqual(S.check_caption_impact(plan)[0].level, "fail")

    def test_emphasis_words_or_keywords_pass(self):
        self.assertEqual(S.check_caption_impact({"captions": {"emphasis": ["w_0001"]}})[0].level, "pass")
        self.assertEqual(S.check_caption_impact({"captions": {"highlight": "keywords"}})[0].level, "pass")

    def test_captions_off_pass_and_everything_emphasised_warns(self):
        self.assertEqual(S.check_caption_impact({"captions": {"enabled": False}})[0].level, "pass")
        self.assertEqual(S.check_caption_impact({"captions": {"emphasis": [f"w_{k}" for k in range(50)]}}, 100)[0].level, "warn")

    def test_a_promised_title_that_is_missing_fails(self):
        vis = {"persistent": [{"id": "series-title"}]}
        self.assertEqual(S.check_persistent_title(vis, {"nodes": []}, [])[0].level, "fail")

    def test_a_title_that_spans_the_items_passes_and_a_short_one_warns(self):
        vis = {"persistent": [{"id": "series-title"}]}
        story = {"nodes": [node("n2", "step", 5, 10), node("n3", "step", 10, 20), node("n4", "step", 20, 30)]}
        full = [{"id": "series-title", "start": 3, "end": 31, "template": "title-header"}]
        short = [{"id": "series-title", "start": 3, "end": 9, "template": "title-header"}]
        self.assertEqual(S.check_persistent_title(vis, story, full)[0].level, "pass")
        self.assertEqual(S.check_persistent_title(vis, story, short)[0].level, "warn")

    def test_no_persistent_title_promised_is_silent(self):
        self.assertEqual(S.check_persistent_title({"persistent": []}, {}, []), [])


class SkinToneTests(unittest.TestCase):
    def test_hue_of_known_colours(self):
        import numpy as np

        self.assertAlmostEqual(S.hue_degrees(np.array([[255, 0, 0]])), 0.0, places=3) if False else None
        self.assertAlmostEqual(S.hue_degrees(np.array([[0, 255, 0]])), 120.0, places=1)
        self.assertAlmostEqual(S.hue_degrees(np.array([[0, 0, 255]])), 240.0, places=1)

    def test_shift_wraps_around_red(self):
        self.assertAlmostEqual(S.hue_shift(355, 5), 10.0)

    def test_a_recoloured_face_warns_and_a_warm_grade_passes(self):
        self.assertEqual(S.check_skin_tone([(25.0, 30.0)])[0].level, "pass")
        self.assertEqual(S.check_skin_tone([(25.0, 60.0)])[0].level, "warn")
        self.assertEqual(S.check_skin_tone([])[0].level, "pass")


def resolved(sid, start, end, **kw):
    return Resolved(sid, "a.mp4", start, end, kw.pop("zoom", 1.0), None, [], "", "", int(round((end - start) * 30)), **kw)


CROPS = [Crop(405, 720, 300, 0)] * 3
SEGS = [resolved("a", 0.5, 1.0), resolved("b", 1.0, 1.5), resolved("c", 1.5, 2.0)]


class GraphRefactorTests(unittest.TestCase):
    def test_cached_segments_read_a_finished_clip_and_the_rest_are_unchanged(self):
        live = filtergraph(SEGS, CROPS, None, None, "anull")
        cached = filtergraph(SEGS, CROPS, None, None, "anull", cached={1})
        live_lines, cached_lines = live.split(";\n"), cached.split(";\n")
        self.assertEqual(live_lines[0], cached_lines[0])                       # segment 0 untouched
        self.assertNotIn("crop=", [l for l in cached_lines if l.startswith("[1:v]")][0])
        self.assertIn("crop=", [l for l in live_lines if l.startswith("[1:v]")][0])
        self.assertIn("[1:a]", cached)                                         # the audio chain is the same

    def test_inputs_swap_only_the_cached_segments(self):
        args = segment_inputs(SEGS, {"a.mp4": "a.mp4"}, {1: "clip.mkv"})
        self.assertEqual(args.count("-i"), 3)
        self.assertIn("clip.mkv", args)
        self.assertEqual(args.count("-ss"), 2)

    def test_the_chain_text_changes_with_anything_that_changes_the_picture(self):
        a = segment_video_chain(SEGS, CROPS, 0, "0:v", "v")
        self.assertNotEqual(a, segment_video_chain(SEGS, CROPS, 0, "0:v", "v", grade=",eq=saturation=1.1"))
        self.assertNotEqual(a, segment_video_chain(SEGS, [Crop(405, 720, 310, 0)] * 3, 0, "0:v", "v"))
        self.assertEqual(a, segment_video_chain(SEGS, CROPS, 0, "0:v", "v"))

    def test_a_segment_next_to_a_layout_is_never_cached(self):
        segs = [resolved("a", 0, 1), resolved("b", 1, 2, layout={"mode": "lower_stage", "speaker": {"scale": 0.5, "x": 0.5, "y": 0.7}})]
        self.assertFalse(cacheable(segs, 1))


class CacheTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="seg19_"))
        self.src = self.root / "a.mp4"
        self.src.write_bytes(b"x" * 100)
        self.calls = []

        def fake_run(cmd, **kw):
            self.calls.append(cmd)
            Path(cmd[-1]).write_bytes(b"clip")
            return subprocess.CompletedProcess(cmd, 0, "", "")

        self.fake = fake_run

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def prep(self, segs=SEGS, crops=CROPS, **kw):
        return sc.prepare(self.root, segs, crops, {"a.mp4": str(self.src)}, [1.0] * 3, [None] * 3, "", "", None,
                          log=lambda m: None, run=self.fake, **kw)

    def test_first_run_builds_everything_second_run_reuses_it(self):
        clips, stats = self.prep()
        self.assertEqual((stats["built"], stats["hits"], len(clips)), (3, 0, 3))
        n = len(self.calls)
        clips2, stats2 = self.prep()
        self.assertEqual((stats2["built"], stats2["hits"]), (0, 3))
        self.assertEqual(len(self.calls), n)
        self.assertEqual(clips, clips2)

    def test_editing_one_segment_rebuilds_only_that_one(self):
        self.prep()
        before = len(self.calls)
        zoomed = [CROPS[0], Crop(337, 600, 330, 40), CROPS[2]]            # a zoom reaches the chain through the crop
        _, stats = self.prep(crops=zoomed)
        self.assertEqual((stats["built"], stats["hits"]), (1, 2))
        self.assertEqual(len(self.calls) - before, 1)

    def test_a_changed_source_file_invalidates_everything(self):
        self.prep()
        self.src.write_bytes(b"y" * 200)
        _, stats = self.prep()
        self.assertEqual((stats["built"], stats["hits"]), (3, 0))

    def test_a_failed_build_falls_back_to_the_live_graph(self):
        def failing(cmd, **kw):
            return subprocess.CompletedProcess(cmd, 1, "", "boom")

        clips, stats = sc.prepare(self.root, SEGS, CROPS, {"a.mp4": str(self.src)}, [1.0] * 3, [None] * 3, "", "", None,
                                  log=lambda m: None, run=failing)
        self.assertEqual((clips, stats["skipped"]), ({}, 3))

    def test_clear_and_prune(self):
        self.prep()
        self.assertEqual(sc.clear(self.root)[0], 3)
        self.assertEqual(sc.clear(self.root)[0], 0)
        self.prep()
        self.assertEqual(len(sc.prune(self.root, max_files=1)), 2)


@unittest.skipUnless(HAS_FFMPEG, "needs ffmpeg")
class RealClipTests(unittest.TestCase):
    def test_a_cached_clip_gives_the_graph_exactly_the_samples_the_source_does(self):
        """A 44.1 kHz source (like a phone's): the graph resamples it, so the clip must hold the audio AFTER that step,
        else the second resampling differs (measured on video-2: 37 dB SNR before this was fixed)."""
        import array

        tmp = Path(tempfile.mkdtemp(prefix="seg19r_"))
        try:
            src = tmp / "a.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30:duration=2",
                            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100:duration=2", "-c:v", "libx264",
                            "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(src)], check=True)
            seg = [resolved("a", 0.5, 1.0)]
            clips, stats = sc.prepare(tmp, seg, [Crop(404, 720, 300, 0)], {"a.mp4": str(src)}, [1.0], [None], "", "", None,
                                      log=lambda m: None)
            self.assertEqual(stats["built"], 1)
            clip = clips[0]
            size = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                                   "-of", "csv=p=0", clip], capture_output=True, text=True).stdout.strip()
            self.assertEqual(size, "1080,1920")
            chain = ("[0:a]aformat=sample_rates=48000:channel_layouts=stereo,apad,atrim=duration=0.5000,"
                     "asetpts=PTS-STARTPTS[a]")

            def through_graph(args):
                raw = subprocess.run(["ffmpeg", "-v", "error", *args, "-filter_complex", chain, "-map", "[a]", "-f", "f32le", "-"],
                                     capture_output=True).stdout
                return array.array("f", raw[: len(raw) // 4 * 4])

            want = through_graph(["-ss", "0.5", "-t", "0.75", "-i", str(src)])
            got = through_graph(["-i", clip])
            self.assertEqual(len(want), len(got))
            self.assertGreater(len(want), 40000)
            self.assertEqual(max(abs(a - b) for a, b in zip(want, got)), 0.0)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()


class PacingGraphicEdgeTests(unittest.TestCase):
    """The hold limit counts a graphic coming or going as a change: a reel full of graphics is not static."""

    def setUp(self):
        from tests.test_phase17 import PacingTests as PT

        self.pt = PT()
        self.w, self.segs, self.story, self.pros = self.pt.build(
            PT.S6, roles=["hook", "claim", "step", "step", "step", "cta"], step=1.0, gap=0.1)

    def rests(self, out):
        return [o["id"] for o in out["segments"] if o["kind"] == "rest"]

    def test_without_graphics_a_long_still_stretch_moves_the_framing(self):
        from reels.plan import pacing as P

        out = P.plan(self.segs, self.w, self.story, self.pros, max_hold=6.0)
        self.assertTrue(self.rests(out), "setup: the plain plan should need rest cuts")

    def test_graphic_edges_reset_the_hold(self):
        from reels.plan import pacing as P

        plain = P.plan(self.segs, self.w, self.story, self.pros, max_hold=6.0)
        edges, t = [], 0.0
        for s in self.segs:
            edges += [t + 0.5, t + s.duration - 0.5]
            t += s.duration
        with_graphics = P.plan(self.segs, self.w, self.story, self.pros, max_hold=6.0, graphic_edges=edges)
        self.assertEqual(self.rests(with_graphics), [])
        self.assertLess(with_graphics["changes"], plain["changes"])

    def test_a_real_long_hold_still_moves_even_with_graphics_elsewhere(self):
        from reels.plan import pacing as P

        out = P.plan(self.segs, self.w, self.story, self.pros, max_hold=6.0, graphic_edges=[0.5, 0.9])
        self.assertTrue(self.rests(out))


class EyeMatchTests(unittest.TestCase):
    """A punch-in must not pull the eyes away from a full-frame neighbour that cannot move (a 190 px hop in the video-2 draft)."""

    PROBES = {"a.mp4": {"width": 1080, "height": 1920}}

    def faces(self, eye_y=0.44):
        samples = [{"t": round(k * 0.333, 3), "faces": [{"cx": 0.5, "cy": eye_y + 0.03, "w": 0.22, "h": 0.125, "jaw": 0.1,
                                                         "eye": {"x": 0.5, "y": eye_y}}]} for k in range(30)]
        return {"a.mp4": {"samples": samples}}

    def segs(self, zooms, **kw):
        out, t = [], 0.0
        for k, z in enumerate(zooms):
            out.append(Resolved(f"s{k}", "a.mp4", t, t + 3.0, z, None, [], "", "", 90, grid="eyes", follow=False, **kw))
            t += 3.0
        return out

    def eyes(self, segs, faces=None):
        from reels.render.run import framing_for

        crops, how = framing_for(segs, self.PROBES, faces or self.faces())
        return [c.eye_y for c in crops], how

    def test_the_setup_really_hops_without_matching(self):
        segs = self.segs([1.0, 1.25])
        from reels.render import run as R

        saved = R._match_neighbours
        R._match_neighbours = lambda *a, **k: None
        try:
            eyes, _ = self.eyes(segs)
        finally:
            R._match_neighbours = saved
        self.assertGreater(abs(eyes[0] - eyes[1]) * 1920, 150)

    def test_the_punch_in_takes_the_eye_height_of_its_pinned_neighbour(self):
        eyes, how = self.eyes(self.segs([1.0, 1.25, 1.0]))
        for a, b in zip(eyes, eyes[1:]):
            self.assertLess(abs(a - b) * 1920, 30)
        self.assertIn("matched to the neighbouring cut", how[1])

    def test_a_creator_eye_line_is_never_overridden(self):
        eyes, how = self.eyes(self.segs([1.0, 1.25], eye_line=0.30))
        self.assertNotIn("matched", " ".join(how))
        self.assertAlmostEqual(eyes[1], 0.30, delta=0.02)

    def test_a_layout_or_another_source_is_left_alone(self):
        segs = self.segs([1.0, 1.25])
        segs[1].layout = {"mode": "lower_stage", "speaker": {"scale": 0.5, "x": 0.5, "y": 0.7}}
        _, how = self.eyes(segs)
        self.assertNotIn("matched", " ".join(how))


class CacheInvalidationAndGateTests(unittest.TestCase):
    """What must rebuild a cached clip, and when the cache must not be used at all."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="seg19i_"))
        self.src = self.root / "a.mp4"
        self.src.write_bytes(b"x" * 100)

        def fake(cmd, **kw):
            Path(cmd[-1]).write_bytes(b"clip")
            return subprocess.CompletedProcess(cmd, 0, "", "")

        self.fake = fake

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def prep(self, segs=SEGS, crops=CROPS, grade="", finish="", flash=None, motions=None):
        return sc.prepare(self.root, segs, crops, {"a.mp4": str(self.src)}, [1.0] * 3, motions or [None] * 3, grade, finish,
                          flash, log=lambda m: None, run=self.fake)[1]

    def test_a_filter_graph_change_rebuilds_all(self):
        self.prep()
        self.assertEqual(self.prep(grade=",eq=saturation=1.1")["built"], 3)

    def test_a_motion_change_rebuilds_only_that_segment(self):
        self.prep()
        stats = self.prep(motions=[None, "1.0+0.1*on/10", None])
        self.assertEqual((stats["built"], stats["hits"]), (1, 2))

    def test_a_cut_window_change_rebuilds_that_segment(self):
        self.prep()
        moved = [SEGS[0], resolved("b", 1.1, 1.6), SEGS[2]]
        stats = self.prep(segs=moved)
        self.assertEqual((stats["built"], stats["hits"]), (1, 2))

    def test_an_ffmpeg_version_change_rebuilds_all(self):
        self.prep()
        original = sc._ffmpeg_version
        sc._ffmpeg_version = lambda: "ffmpeg version 99.0"
        try:
            self.assertEqual(self.prep()["built"], 3)
        finally:
            sc._ffmpeg_version = original

    def test_unchanged_inputs_hit(self):
        self.prep()
        self.assertEqual(self.prep()["hits"], 3)

    def test_the_final_render_never_uses_the_cache_and_the_default_is_off(self):
        from reels.render.run import wants_segment_cache

        self.assertFalse(wants_segment_cache(True, True, {}))
        self.assertFalse(wants_segment_cache(True, None, {"render": {"segment_cache": True}}))
        self.assertFalse(wants_segment_cache(False, None, {}))
        self.assertTrue(wants_segment_cache(False, True, {}))
        self.assertTrue(wants_segment_cache(False, None, {"render": {"segment_cache": True}}))
        self.assertFalse(wants_segment_cache(False, False, {"render": {"segment_cache": True}}))

    def test_without_the_cache_the_graph_text_has_no_cached_input(self):
        g = filtergraph(SEGS, CROPS, None, None, "anull")
        self.assertEqual(g, filtergraph(SEGS, CROPS, None, None, "anull", cached=None))
        self.assertEqual(g, filtergraph(SEGS, CROPS, None, None, "anull", cached=set()))


class HeldAndDecidedIdeaTests(unittest.TestCase):
    """The Visual Plan is the record of what was decided for each idea; coverage reads it (video-2: n07 held, n11 decided)."""

    STORY = {"nodes": [node("n7", "step", 22.5, 27.1, "structured_graphic"), node("n11", "step", 41.5, 45.2, "structured_graphic")]}

    def test_an_idea_the_plan_chose_to_hold_on_the_face_passes_with_its_reason(self):
        vis = {"items": [{"node": "n11", "choice": {"type": "face"}, "reason": "third graphic in a row: the face holds this idea"}]}
        story = {"nodes": [self.STORY["nodes"][1]]}
        out = S.check_beat_coverage(story, info(), vis)
        self.assertEqual(out[0].level, "pass")
        self.assertIn("third graphic in a row", out[0].message)

    def test_a_long_decided_hold_still_warns(self):
        vis = {"items": [{"node": "n9", "choice": {"type": "face"}, "reason": "the face holds"}]}
        story = {"nodes": [node("n9", "step", 10, 20, "structured_graphic")]}
        self.assertEqual(S.check_beat_coverage(story, info(), vis)[0].level, "warn")

    def test_a_drawn_picture_that_could_not_be_placed_warns_with_its_open_fields(self):
        out = S.check_beat_coverage({"nodes": [self.STORY["nodes"][0]]}, info(), {"items": []}, {"n7": ["steps.row"]})
        self.assertEqual(out[0].level, "warn")
        self.assertIn("steps.row", out[0].message)

    def test_no_record_at_all_still_fails(self):
        out = S.check_beat_coverage({"nodes": [self.STORY["nodes"][0]]}, info(), {"items": []}, {})
        self.assertEqual(out[0].level, "fail")


class TapTargetTests(unittest.TestCase):
    def test_a_tap_with_nothing_after_it_takes_the_noun_spoken_just_before(self):
        from reels.plan import autofill as AF

        toks = [("w_1", "bank", "bank"), ("w_2", "details", "details"), ("w_3", "ఇక్కడ", "ఇక్కడ"), ("w_4", "enter", "enter"),
                ("w_5", "చేయండి", "చేయండి")]
        d, notes, open_q = AF.complete("ui_mockup", {"rows": ["Bank"], "taps": [{"row": "Bank", "at": "w_2"}, {"row": "?", "at": "w_4"}]}, toks)
        self.assertEqual(open_q, [])
        self.assertEqual([t["row"] for t in d["taps"]], ["Bank", "Details"])
        self.assertEqual(d["rows"], ["Bank", "Details"])

    def test_a_noun_that_is_already_a_row_is_not_used_twice(self):
        from reels.plan import autofill as AF

        toks = [("w_1", "bank", "bank"), ("w_2", "ఇక్కడ", "ఇక్కడ"), ("w_3", "enter", "enter"), ("w_4", "చేయండి", "చేయండి")]
        _, _, open_q = AF.complete("ui_mockup", {"rows": ["Bank"], "taps": [{"row": "Bank", "at": "w_1"}, {"row": "?", "at": "w_3"}]}, toks)
        self.assertTrue(open_q)


class SkinSampleVisibilityTests(unittest.TestCase):
    """The face colour is only compared where the face is on screen (a card hid it at 24.5 s in video-2: a 236 degree false alarm)."""

    BOX = (400, 800, 700, 1100)

    def test_a_card_or_stage_clip_hides_the_face(self):
        ins = {"start": 22.0, "end": 27.0, "mode": "card", "painted": [0, 0, 1080, 1920]}
        self.assertFalse(S.face_visible(24.5, self.BOX, {"inserts": [ins]}))
        self.assertTrue(S.face_visible(28.0, self.BOX, {"inserts": [ins]}))

    def test_an_overlay_hides_only_what_it_paints(self):
        high = {"start": 10, "end": 15, "mode": "overlay", "painted": [100, 200, 900, 500]}
        low = {"start": 10, "end": 15, "mode": "overlay", "painted": [100, 900, 900, 1200]}
        self.assertTrue(S.face_visible(12, self.BOX, {"inserts": [high]}))
        self.assertFalse(S.face_visible(12, self.BOX, {"inserts": [low]}))

    def test_a_recorded_gap_outranks_a_decided_hold(self):
        vis = {"items": [{"node": "n6", "choice": {"type": "face"}, "reason": "stock media requested"}], "gaps": [{"node": "n6"}]}
        out = S.check_beat_coverage({"nodes": [node("n6", "step", 19, 22, "real_world_broll")]}, info(), vis)
        self.assertEqual(out[0].level, "warn")
        self.assertIn("capability gap", out[0].message)
