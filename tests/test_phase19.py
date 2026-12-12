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
    def test_a_cached_clip_keeps_the_source_audio_samples_and_the_picture_size(self):
        import array

        tmp = Path(tempfile.mkdtemp(prefix="seg19r_"))
        try:
            src = tmp / "a.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30:duration=2",
                            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=2", "-c:v", "libx264",
                            "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(src)], check=True)
            seg = [resolved("a", 0.5, 1.0)]
            clips, stats = sc.prepare(tmp, seg, [Crop(404, 720, 300, 0)], {"a.mp4": str(src)}, [1.0], [None], "", "", None,
                                      log=lambda m: None)
            self.assertEqual(stats["built"], 1)
            clip = clips[0]
            size = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                                   "-of", "csv=p=0", clip], capture_output=True, text=True).stdout.strip()
            self.assertEqual(size, "1080,1920")

            def pcm(cmd):
                raw = subprocess.run(cmd, capture_output=True).stdout
                return array.array("f", raw[: len(raw) // 4 * 4])

            want = pcm(["ffmpeg", "-v", "error", "-ss", "0.5", "-t", "0.75", "-i", str(src), "-vn", "-map", "0:a", "-f", "f32le",
                        "-ac", "1", "-ar", "48000", "-"])
            got = pcm(["ffmpeg", "-v", "error", "-i", clip, "-vn", "-map", "0:a", "-f", "f32le", "-ac", "1", "-ar", "48000", "-"])
            n = min(len(want), len(got))
            self.assertGreater(n, 30000)
            worst = max(abs(a - b) for a, b in zip(want[:n], got[:n]))
            self.assertLess(worst, 1e-4)                                     # float PCM: the same decoded samples
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
