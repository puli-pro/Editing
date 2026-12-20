"""The enhancement stage and the keyframe engine (2026-12-20): colour correction and grading, the measured voice chain
and mix, stabilisation through the crop, scene detection, smart reframing, keyframes with easing everywhere.

Pure logic first (no footage), then FFmpeg builds of the real filter strings on a test clip (null muxer: nothing is
written, no video is rendered)."""

from __future__ import annotations

import shutil
import subprocess
import unittest

import numpy as np

from reels.enhance import audio as au
from reels.enhance import color as co
from reels.enhance import config as cf
from reels.enhance import measure as me
from reels.enhance import reframe as rf
from reels.enhance import stability as st
from reels.render import keyframes as kf


def _ffmpeg() -> str | None:
    try:
        from reels.ff import tool

        return tool("ffmpeg")
    except Exception:
        return shutil.which("ffmpeg")


class EasingTests(unittest.TestCase):
    def test_every_curve_starts_at_0_ends_at_1(self):
        for eid in kf.ids():
            if eid == "hold":
                continue
            self.assertAlmostEqual(kf.curve(eid, 0.0), 0.0, places=3, msg=eid)
            self.assertAlmostEqual(kf.curve(eid, 1.0), 1.0, places=3, msg=eid)

    def test_python_and_ffmpeg_agree_for_every_curve(self):
        for eid in kf.ids():
            expr = kf.curve_expr(eid, "u")
            for u in [i / 20 for i in range(21)]:
                tol = 0.02 if kf.spec_of(eid)["family"] == "bezier" else 1e-6
                self.assertAlmostEqual(kf.ff_eval(expr, u=u), kf.curve(eid, u), delta=tol, msg=f"{eid} at {u}")

    def test_ease_out_is_ahead_and_ease_in_behind_at_midpoint(self):
        self.assertGreater(kf.curve("ease-out", 0.5), 0.5)
        self.assertLess(kf.curve("ease-in", 0.5), 0.5)
        self.assertAlmostEqual(kf.curve("ease-in-out", 0.5), 0.5, places=6)

    def test_back_overshoots(self):
        self.assertGreater(max(kf.curve("ease-out-back", u / 50) for u in range(51)), 1.0)

    def test_ass_accel(self):
        self.assertEqual(kf.ass_accel("ease-in"), 2.0)
        self.assertEqual(kf.ass_accel("ease-out"), 0.5)
        self.assertEqual(kf.ass_accel("ease-in-out"), 1.0)
        self.assertLess(kf.ass_accel("ease-out-expo"), 1.0)

    def test_library_validates(self):
        self.assertEqual(kf.validate_moves(), [])
        self.assertIn("material-standard", kf.ids())


class TrackTests(unittest.TestCase):
    def test_value_and_expression_agree(self):
        tr = kf.Track([kf.Key(0, 1.0), kf.Key(15, 1.2, "ease-out-expo"), kf.Key(40, 1.1, "ease-in-out")])
        e = tr.expr("on")
        for on in range(-5, 50, 3):
            self.assertAlmostEqual(kf.ff_eval(e, on=on), tr.value(on), places=4)

    def test_holds_outside_keys(self):
        tr = kf.Track([kf.Key(10, 2.0), kf.Key(20, 4.0, "linear")])
        self.assertEqual(tr.value(0), 2.0)
        self.assertEqual(tr.value(99), 4.0)
        self.assertEqual(tr.value(15), 3.0)

    def test_constant_track_is_a_number(self):
        self.assertEqual(kf.Track([kf.Key(0, 1.08), kf.Key(9, 1.08)]).expr("on"), "1.08000")

    def test_piecewise_is_shallow_and_exact(self):
        pts = [(i / 30, (i * 7 % 13) / 10) for i in range(301)]
        e = kf.piecewise_expr(pts, "t")
        self.assertLess(e.count("if("), 320)
        depth = max_depth = 0
        for ch in e:
            depth += ch == "("
            depth -= ch == ")"
            max_depth = max(max_depth, depth)
        self.assertLess(max_depth, 40, "a balanced tree, never one if() per point")
        for i in (0, 17, 150, 299):
            self.assertAlmostEqual(kf.ff_eval(e, t=i / 30), pts[i][1], places=3)

    def test_speed_ramp_remap(self):
        speed = kf.Track([kf.Key(0, 1.0), kf.Key(1, 0.5, "ease-in-out"), kf.Key(2, 0.5), kf.Key(3, 1.0, "ease-in-out")])
        expr, used = kf.remap_expr(speed, 3.0)
        self.assertTrue(1.9 < used < 2.4, used)              # slowed down: less source than output
        self.assertAlmostEqual(kf.ff_eval(expr, T=0.0), 0.0, places=3)
        self.assertAlmostEqual(kf.ff_eval(expr, T=used), 3.0, delta=0.02)

    def test_at_is_never_seconds(self):
        with self.assertRaises(ValueError):
            kf.resolve_at(1.5, 0, 3)
        self.assertEqual(kf.resolve_at("50%", 10, 14), 2.0)
        self.assertEqual(kf.resolve_at("w_0002", 10, 14, {"w_0002": (11.0, 11.4)}), 1.0)
        self.assertAlmostEqual(kf.resolve_at({"word": "w_0002", "edge": "end"}, 10, 14, {"w_0002": (11.0, 11.4)}), 1.4)

    def test_check_keyframes(self):
        errs = kf.check_keyframes({"zoom": [{"at": "start", "value": 1}, {"at": 2.0, "value": 3, "ease": "wobbly"}],
                                   "speed": [{"value": 1}, {"value": 2}]}, kf.SEGMENT_PROPS, "s")
        text = " ".join(errs)
        self.assertIn("never seconds", text)
        self.assertIn("outside", text)
        self.assertIn("unknown easing", text)
        self.assertIn("not animatable", text)

    def test_move_strength_scales_around_rest(self):
        keys = kf.move_keys("push-slow", 0.5)
        self.assertAlmostEqual(keys["zoom"][-1]["value"], 1.04)


class GraphTests(unittest.TestCase):
    def test_motion_chain_without_pan_is_unchanged(self):
        from reels.render.graph import motion_chain

        self.assertEqual(motion_chain("1.1", 0.4),
                         ",scale=2160:3840:flags=bicubic,zoompan=z='1.1':d=1:x='iw/2-(iw/zoom/2)':"
                         "y='ih*0.4-(ih/zoom*0.4)':s=1080x1920:fps=30")

    def test_pan_is_clamped_and_rotation_covers(self):
        from reels.render.graph import motion_chain, rotation_cover

        c = motion_chain("1.1", 0.4, {"x": "0.02", "rot": "3", "cover": rotation_cover(3)})
        self.assertIn("clip(", c)
        self.assertIn("rotate=a='(3)*PI/180'", c)
        self.assertGreater(rotation_cover(3), 1.09)
        self.assertEqual(rotation_cover(0), 1.002)

    def test_steadied_crop_clamps_inside_the_source(self):
        from reels.render.graph import Crop, crop_filter

        c = Crop(1080, 1920, 20, 0, (), None, tuple((i / 30, (-1) ** i * 3.0, 1.0) for i in range(31)))
        f = crop_filter(c)
        self.assertIn("in_w-out_w", f)
        self.assertIn("in_h-out_h", f)
        self.assertEqual(crop_filter(Crop(1080, 1920, 20, 0)), "crop=1080:1920:20:0")

    def test_segment_chain_takes_the_look(self):
        from reels.plan.schema import Resolved
        from reels.render.graph import Crop, segment_video_chain

        seg = Resolved("a", "t.mp4", 0.0, 1.0, 1.0, None, [], "", "", 30)
        c = [Crop(1080, 1920, 0, 0)]
        plain = segment_video_chain([seg], c, 0, "0:v", "v", grade=",eq=gamma=1.1")
        looked = segment_video_chain([seg], c, 0, "0:v", "v", grade=",eq=gamma=1.1",
                                     looks=[{"grade": ",curves=master='0/0 1/1'", "pre": ",null"}])
        self.assertIn("eq=gamma=1.1", plain)
        self.assertNotIn("eq=gamma=1.1", looked)
        self.assertIn("curves", looked)
        self.assertIn("setpts=PTS-STARTPTS,null,crop", looked)

    def test_default_ducking_string_is_unchanged(self):
        from reels.render.graph import mix_chain

        chains, _ = mix_chain(10.0, music={"idx": 3, "gain_db": -18}, polish=True)
        self.assertIn("sidechaincompress=threshold=0.03:ratio=4:attack=20:release=350", ";".join(chains))
        chains, _ = mix_chain(10.0, music={"idx": 3, "gain_db": -18}, voice="highpass=f=90",
                              duck={"threshold": 0.01, "ratio": 4.0, "attack": 15, "release": 300})
        text = ";".join(chains)
        self.assertIn("[acat]highpass=f=90[vpol]", text)
        self.assertIn("release=300", text)

    def test_insert_motion_overlay(self):
        from reels.render.graph import opacity_chain, overlay_xy

        tr = kf.Track([kf.Key(0, 0.0), kf.Key(0.4, 1.0, "ease-out")])
        self.assertIn("geq", opacity_chain(tr, 2.0))
        self.assertEqual(opacity_chain(kf.Track([kf.Key(0, 1.0), kf.Key(1, 1.0)]), 0), "")
        x, y = overlay_xy(100, 200, {"y": kf.Track([kf.Key(0, 0.03), kf.Key(0.5, 0.0)])}, 2.0)
        self.assertEqual(x, "100")
        self.assertIn("if(lt(t,2.0000)", y)


GOOD = {"p1": 0.03, "p50": 0.46, "p99": 0.95, "std": 0.2, "sat": 0.22, "clip_hi": 0.0, "clip_lo": 0.0,
        "neutral_share": 0.1, "neutral_rgb": [0.5, 0.5, 0.5], "skin_share": 0.05, "skin_rgb": [0.7, 0.52, 0.42]}


class ColourTests(unittest.TestCase):
    def test_good_footage_is_left_alone(self):
        p, notes = co.correction(GOOD, co.reference([GOOD]))
        self.assertEqual(p, {})
        self.assertEqual(co.correction_filter(p), "")

    def test_milky_dark_footage_is_corrected(self):
        bad = {**GOOD, "p1": 0.12, "p50": 0.26, "p99": 0.8}
        p, notes = co.correction(bad, {"mid": 0.45, "cast": [1, 1, 1]})
        self.assertGreater(p["black"], 0)
        self.assertLess(p["white"], 1)
        self.assertGreater(p["gamma"], 1.0)                     # eq gamma above 1 brightens the mids
        self.assertIn("colorlevels", co.correction_filter(p))

    def test_white_balance_moves_toward_the_reference_and_keeps_skin(self):
        warm = {**GOOD, "neutral_rgb": [0.58, 0.5, 0.4]}
        p, _ = co.correction(warm, {"mid": 0.46, "cast": [1, 1, 1]})
        r, g, b = p["gains"]
        self.assertLess(r, 1.0)
        self.assertGreater(b, 1.0)
        self.assertTrue(all(abs(x - 1) <= co.WB_MAX + 1e-9 for x in p["gains"]))

    def test_reference_keeps_part_of_the_rooms_warmth(self):
        ref = co.reference([{**GOOD, "neutral_rgb": [0.6, 0.5, 0.4]}])
        self.assertGreater(ref["cast"][0], 1.0)
        self.assertLess(ref["cast"][0], 0.6 / 0.5)

    def test_scenes_meet_one_mid(self):
        a, b = {**GOOD, "p50": 0.33}, {**GOOD, "p50": 0.55}
        ref = co.reference([a, b])
        pa, _ = co.correction(a, ref)
        pb, _ = co.correction(b, ref)
        self.assertGreater(pa["gamma"], 1)
        self.assertLess(pb["gamma"], 1)

    def test_look_strength(self):
        self.assertEqual(co.look_filter("warm-film", 0), "")
        self.assertEqual(co.look_filter("natural", 1), "")
        half, full = co.look_filter("warm-film", 0.5), co.look_filter("warm-film", 1.0)
        self.assertIn("colortemperature=temperature=6275", half)
        self.assertIn("colortemperature=temperature=6050", full)

    def test_looks_validate(self):
        self.assertEqual(co.validate_looks(), [])

    def test_choose_look_from_content(self):
        look, why = co.choose_look({"tutorial_steps", "list_content"}, "screen-tutorial", "neutral")
        self.assertEqual(look, "clean-bright")
        look, _ = co.choose_look({"tone_calm", "story_payoff"}, "personal-story", "warm")
        self.assertEqual(look, "warm-film")
        self.assertEqual(co.choose_look(set(), None, None)[0], "natural")

    def test_strength_is_light_on_edited_footage(self):
        self.assertEqual(co.choose_strength("warm-film", {"sat": 0.2}, {"music_bed"})[0], 0.3)
        self.assertEqual(co.choose_strength("warm-film", {"sat": 0.08}, set())[0], 0.7)


CLEAN = {"speech_db": -22.0, "speech_p10_db": -27.0, "speech_p90_db": -19.0, "floor_db": -68.0, "peak_db": -4.0,
         "clipped_runs": 0, "clipped_per_min": 0.0, "bandwidth_hz": 16000,
         "bands_db": {"rumble": -55, "low": -9, "mud": -6, "body": -3, "presence": -11.5, "sibilance": -19, "air": -27}}


class AudioTests(unittest.TestCase):
    def test_clean_take_gets_only_the_essentials(self):
        p, notes = au.take_chain(CLEAN, cf.DEFAULTS["audio"])
        self.assertNotIn("denoise", p)
        self.assertNotIn("compress", p)
        self.assertNotIn("declip", p)
        self.assertEqual(au.voice_filter(p).split(",")[0], "highpass=f=80")

    def test_noisy_dull_uneven_clipped_take(self):
        bad = {**CLEAN, "floor_db": -40.0, "speech_db": -36.0, "speech_p10_db": -46.0, "speech_p90_db": -29.0,
               "clipped_runs": 9, "clipped_per_min": 6.0,
               "bands_db": {**CLEAN["bands_db"], "presence": -16.0, "mud": -2.0, "rumble": -35}}
        p, notes = au.take_chain(bad, cf.DEFAULTS["audio"])
        chain = au.voice_filter(p)
        for part in ("volume=+12.0dB", "adeclip", "highpass=f=90", "afftdn", "equalizer=f=300", "equalizer=f=3500",
                     "acompressor"):
            self.assertIn(part, chain)

    def test_music_bed_is_never_denoised(self):
        p, notes = au.take_chain({**CLEAN, "floor_db": -30.0, "music_bed": True}, cf.DEFAULTS["audio"])
        self.assertNotIn("denoise", p)
        self.assertTrue(any("music" in n for n in notes))

    def test_switches(self):
        p, _ = au.take_chain({**CLEAN, "floor_db": -40.0}, {**cf.DEFAULTS["audio"], "denoise": "off"})
        self.assertNotIn("denoise", p)
        p, _ = au.take_chain(CLEAN, {**cf.DEFAULTS["audio"], "denoise": "on"})
        self.assertIn("denoise", p)

    def test_no_presence_lift_on_a_narrow_recording(self):
        p, _ = au.take_chain({**CLEAN, "bandwidth_hz": 3800, "bands_db": {**CLEAN["bands_db"], "presence": -18}},
                             cf.DEFAULTS["audio"])
        self.assertNotIn("presence_db", p)

    def test_fades_never_reach_a_word(self):
        f, why = au.master_fades(0.12, 29.5, 30.0, loop=False)
        self.assertIn("afade=t=in:d=0.096", f)
        self.assertIn("st=29.5500", f)
        f, _ = au.master_fades(0.4, 29.0, 30.0, loop=True)
        self.assertIn("d=0.030", f)


class StabilityTests(unittest.TestCase):
    def test_phase_correlation_recovers_a_shift(self):
        rng = np.random.default_rng(1)
        a = rng.random((64, 96)).astype(np.float32)
        b = np.roll(np.roll(a, 3, axis=1), -2, axis=0)
        dx, dy, conf = me.phase_shift(a, b)
        self.assertAlmostEqual(dx, 3, delta=0.3)
        self.assertAlmostEqual(dy, -2, delta=0.3)
        self.assertGreater(conf, 4)

    def test_shake_separates_jitter_from_a_pan(self):
        rng = np.random.default_rng(2)
        pan = [(1.0, 0.0, 10.0)] * 90                              # a steady pan: intended motion
        jitter = [(1.0 + rng.normal(0, 2), rng.normal(0, 2), 10.0) for _ in range(90)]
        self.assertLess(me.shake_from(pan, [], 216, 384)["rms"], 0.001)
        self.assertGreater(me.shake_from(jitter, [], 216, 384)["rms"], 0.004)

    def test_decide(self):
        doc = {"takes": {"a.mp4": {"video": {"shake": {"rms": 0.001, "dx": [0.0, 0.001], "dy": [0, 0]}}},
                         "b.mp4": {"video": {"shake": {"rms": 0.006, "dx": [0.01, -0.012] * 20, "dy": [0.0] * 40}}}}}
        d = st.decide(doc, {"mode": "auto"})
        self.assertFalse(d["a.mp4"]["apply"])
        self.assertTrue(d["b.mp4"]["apply"])
        self.assertTrue(1.0 < d["b.mp4"]["margin"] <= st.MAX_MARGIN)
        self.assertFalse(st.decide(doc, {"mode": "off"})["b.mp4"]["apply"])

    def test_segment_shake_uses_the_take_clock(self):
        take = {"video": {"shake": {"dx": [i / 1000 for i in range(300)], "dy": [0.0] * 300}}}
        sh = st.segment_shake(take, 2.0, 1.0, 1000, 1000)
        self.assertEqual(len(sh), 31)
        self.assertAlmostEqual(sh[0][1], 60.0)                  # frame 60 of the take, 0.06 * 1000 px


class MeasureTests(unittest.TestCase):
    def test_scene_cut_and_light_change(self):
        diffs = [0.02] * 300
        diffs[120] = 0.7
        lumas = [0.4] * 120 + [0.6] * 100 + [0.75] * 80
        sc = me.scenes_from(diffs, lumas)
        kinds = [s["kind"] for s in sc]
        self.assertEqual(kinds[0], "start")
        self.assertIn("cut", kinds)
        self.assertIn("light", kinds)
        self.assertAlmostEqual(sc[1]["start"], 4.0)

    def test_colour_stats_find_the_neutral_and_the_skin(self):
        f = np.zeros((40, 40, 3), np.float32)
        f[:, :20] = [0.53, 0.5, 0.47]                            # a warm grey wall
        f[:, 20:] = [0.75, 0.55, 0.45]                           # skin
        s = me.colour_stats(f)
        self.assertGreater(s["neutral_rgb"][0], s["neutral_rgb"][2])
        self.assertGreater(s["skin_share"], 0.3)

    def test_audio_stats(self):
        rate = 48000
        t = np.arange(rate * 4) / rate
        rng = np.random.default_rng(0)
        y = (0.3 * np.sin(2 * np.pi * 220 * t) * (t % 1 < 0.6) + rng.normal(0, 0.003, len(t))).astype(np.float32)
        y[1000:1010] = 1.0
        a = me.audio_stats(y, rate, [(0, 0.6), (1, 1.6), (2, 2.6), (3, 3.6)])
        self.assertGreater(a["speech_db"] - a["floor_db"], 30)
        self.assertEqual(a["clipped_runs"], 1)
        self.assertIn("presence", a["bands_db"])


class ConfigTests(unittest.TestCase):
    def test_layers(self):
        c = cf.settings({"enhance": {"color": {"look": "moody"}}}, {"enhance": {"audio": "off"}},
                        {"enhance": {"color": {"strength": 0.4}}})
        self.assertEqual(c["color"]["look"], "moody")
        self.assertEqual(c["color"]["strength"], 0.4)
        self.assertEqual(c["audio"]["mode"], "off")
        self.assertEqual(cf.switch(c, "audio", "denoise"), "off")
        self.assertEqual(cf.settings(None, {"enhance": False}, None)["stabilize"]["mode"], "off")

    def test_validate(self):
        self.assertEqual(cf.validate({"color": {"look": "warm-film", "strength": 0.5}, "audio": "auto"}), [])
        errs = cf.validate({"color": {"look": "sepia-ish", "strength": 3}, "lights": {}, "audio": {"denoise": "maybe"}})
        self.assertEqual(len(errs), 4)


class SchemaTests(unittest.TestCase):
    def test_segment_move_and_keys(self):
        from reels.plan.schema import segment_keyframes

        spec, errs = segment_keyframes({"move": "drift-right", "move_strength": 0.5}, set(), "s")
        self.assertEqual(errs, [])
        self.assertAlmostEqual(spec["x"][-1]["value"], 0.0125)
        _, errs = segment_keyframes({"move": "float-in"}, set(), "s")
        self.assertIn("for graphics", errs[0])
        _, errs = segment_keyframes({"keyframes": {"zoom": [{"at": "start", "value": 1}, {"at": "w_0099", "value": 1.1}]}},
                                    {"w_0001"}, "s")
        self.assertIn("not a word in this window", errs[0])

    def test_insert_speed_only_on_stage(self):
        from reels.plan.inserts import insert_motion

        with self.assertRaises(ValueError):
            insert_motion({"move": "slowmo-middle"}, {}, 0.0, 2.0, "overlay")
        m = insert_motion({"move": "slowmo-middle"}, {}, 0.0, 2.0, "stage")
        self.assertIn("speed", m)
        with self.assertRaises(ValueError):
            insert_motion({"move": "push-slow"}, {}, 0.0, 2.0, "overlay")

    def test_keyframe_motion_gives_a_pan_room(self):
        from reels.plan.schema import Resolved
        from reels.render.run import keyframe_motion

        s = Resolved("a", "t.mp4", 0.0, 2.0, 1.0, None, [], "", "", 60)
        s.keyframes = {"x": [{"at": "start", "value": -0.03}, {"at": "end", "value": 0.03}]}
        m = keyframe_motion(s, 60, {})
        self.assertAlmostEqual(float(m["z"]), 1 / (1 - 0.06), places=3)
        self.assertIn("on", m["x"])


class ReframeTests(unittest.TestCase):
    FACE = {"samples": [{"t": i / 3, "faces": [{"cx": 0.62, "cy": 0.35, "w": 0.12, "h": 0.2,
                                                   "eye": {"x": 0.62, "y": 0.32}}]} for i in range(12)]}

    def test_square_from_landscape_keeps_the_subject(self):
        r = rf.plan_segment(1920, 1080, self.FACE, 0.0, 3.0, "1:1")
        self.assertEqual((r["w"], r["h"]), (1080, 1080))
        self.assertGreater(r["kept"], 0.9)
        self.assertEqual(r["path"], [])                         # still subject: a locked window
        cx = r["x"] + r["w"] / 2
        self.assertAlmostEqual(cx / 1920, 0.62, delta=0.03)

    def test_wide_from_portrait(self):
        r = rf.plan_segment(1080, 1920, self.FACE, 0.0, 3.0, "16:9")
        self.assertEqual(r["w"], 1080)
        self.assertEqual(r["h"], 606)

    def test_no_face_is_centred(self):
        r = rf.plan_segment(1920, 1080, {}, 0.0, 3.0, "9:16")
        self.assertEqual(r["x"], (1920 - r["w"]) // 2 // 2 * 2)


class CaptionEaseTests(unittest.TestCase):
    def test_ease_adds_acceleration_only_when_asked(self):
        from reels.render.captions_ass import word_in

        spec = {"word": r"{\alpha&HFF&\t($off,$end,\alpha&H00&)}", "ms": 100}
        self.assertEqual(word_in(spec, 40), r"{\alpha&HFF&\t(40,140,\alpha&H00&)}")
        self.assertEqual(word_in({**spec, "ease": "ease-out"}, 40), r"{\alpha&HFF&\t(40,140,0.5,\alpha&H00&)}")


@unittest.skipUnless(_ffmpeg(), "FFmpeg not on this machine")
class FFmpegBuildTests(unittest.TestCase):
    """The real filter strings, built by FFmpeg on a one-second test source to the null muxer (nothing written)."""

    def _ok(self, vf: str, src: str = "testsrc2=s=540x960:r=30:d=1"):
        r = subprocess.run([_ffmpeg(), "-v", "error", "-f", "lavfi", "-i", src, "-filter_complex", vf, "-f", "null", "-"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(r.returncode, 0, r.stderr[-400:])

    def test_segment_chain_with_everything(self):
        from reels.plan.schema import Resolved
        from reels.render.graph import Crop, segment_video_chain
        from reels.render.run import keyframe_motion

        s = Resolved("a", "t.mp4", 0.0, 1.0, 1.0, None, [], "", "", 30)
        s.keyframes = {**kf.move_keys("handheld-breathe"), **kf.move_keys("push-slow")}
        m = keyframe_motion(s, 30, {})
        shake = tuple((i / 30, 2.0 * (-1) ** i, 1.0) for i in range(31))
        crop = Crop(480, 854, 30, 50, (), None, shake)
        grade = co.correction_filter({"black": 0.04, "white": 0.92, "gains": [0.97, 1.0, 1.04], "gamma": 1.1,
                                      "contrast": 1.05, "vibrance": 0.15, "curve": "0/0.025 0.8/0.78 1/0.97"})
        grade += co.look_filter("teal-orange", 0.6)
        chain = segment_video_chain([s], [crop], 0, "0:v", "v", motions=[m], looks=[{"grade": grade}])
        self._ok(chain + ";[v]null")

    def test_every_look_builds(self):
        for lid in co.looks():
            g = co.look_filter(lid, 1.0).lstrip(",")
            if g:
                self._ok(f"[0:v]{g}")

    def test_voice_chain_builds(self):
        bad = {**CLEAN, "floor_db": -40.0, "speech_db": -36.0, "speech_p10_db": -46.0, "speech_p90_db": -29.0,
               "clipped_runs": 9, "clipped_per_min": 6.0, "bands_db": {**CLEAN["bands_db"], "presence": -16.0}}
        chain = au.voice_filter(au.take_chain(bad, cf.DEFAULTS["audio"])[0])
        r = subprocess.run([_ffmpeg(), "-v", "error", "-f", "lavfi", "-i", "sine=f=220:d=1:sample_rate=48000",
                            "-af", chain + au.master_fades(0.1, 0.9, 1.0, False)[0], "-f", "null", "-"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(r.returncode, 0, r.stderr[-400:])

    def test_insert_speed_and_opacity_build(self):
        from reels.render.graph import opacity_chain, speed_chain

        speed = kf.track_from_plan(kf.move_keys("slowmo-middle")["speed"], 0, 1, None, "speed")
        fade = kf.track_from_plan(kf.move_keys("fade-through")["opacity"], 0, 1, None, "opacity")
        self._ok(f"[0:v]{speed_chain(speed, 1.0)}format=yuva420p{opacity_chain(fade, 0.0)}")


# ---- second pass (2026-12-20): reliability, restraint, precedence -------------------------------------------------

from types import SimpleNamespace  # noqa: E402


def _seg(sid, source, start, end, **kw):
    base = dict(id=sid, source=source, start=start, end=end, duration=end - start, zoom=1.0, push=None,
                transition="ease", keyframes=None, word_ids=[])
    base.update(kw)
    return SimpleNamespace(**base)


class SceneReliabilityTests(unittest.TestCase):
    def test_a_flash_is_not_a_cut(self):
        n = 120
        lumas = [0.4] * n
        diffs = [0.0] * n
        for i in (60, 61):
            lumas[i] = 0.9                               # two bright frames, then the same picture again
        diffs[60], diffs[62] = 0.8, 0.8
        self.assertEqual([s["kind"] for s in me.scenes_from(diffs, lumas)], ["start"])

    def test_a_real_cut_stays(self):
        n = 120
        lumas = [0.4] * 60 + [0.7] * 60
        diffs = [0.0] * n
        diffs[60] = 0.8
        kinds = [s["kind"] for s in me.scenes_from(diffs, lumas)]
        self.assertEqual(kinds, ["start", "cut"])

    def test_two_close_cuts_keep_the_stronger(self):
        d = [0.0] * 100
        d[40], d[45] = 0.5, 0.9
        self.assertEqual(me.clean_cuts([40, 45], d, [0.1] * 40 + [0.5] * 5 + [0.9] * 55, 0.32), [45])

    def test_one_strip_alone_is_not_camera_shake(self):
        self.assertEqual(me.camera_shift([(5.0, 0.0, 9.0), (0.1, 0.0, 2.0), (0.0, 0.0, 1.0)])[2], 0.0)
        dx, dy, conf = me.camera_shift([(2.0, 1.0, 9.0), (2.2, 1.1, 8.0), (-6.0, 0.0, 7.0)])
        self.assertAlmostEqual(dx, 2.1, places=3)
        self.assertGreater(conf, 0)

    def test_face_luma(self):
        f = np.zeros((100, 100, 3), np.float32)
        f[40:60, 40:60] = 0.8
        self.assertAlmostEqual(me.face_luma(f, (0.5, 0.5, 0.2, 0.2)), 0.8, places=3)
        self.assertIsNone(me.face_luma(f, None))

    def test_settings_key_is_stable(self):
        self.assertEqual(me.settings_key(), me.settings_key())
        self.assertGreaterEqual(me.VERSION, 3)


class ColourRestraintTests(unittest.TestCase):
    def test_exposure_follows_the_face(self):
        window = {**GOOD, "p50": 0.62, "face_luma": 0.36}       # bright window behind a dim face
        ref = {"mid": 0.45, "face": 0.5, "cast": [1, 1, 1]}
        p, notes = co.correction(window, ref)
        self.assertGreater(p["gamma"], 1.0)                      # brightened for the face, not darkened for the window
        self.assertTrue(any("face" in n for n in notes))

    def test_change_budget_holds_a_big_correction(self):
        blue = {**GOOD, "neutral_rgb": [0.4, 0.5, 0.66], "skin_rgb": None}      # a strong cast
        p, notes = co.correction(blue, {"mid": 0.46, "cast": [1, 1, 1]})
        self.assertLessEqual(max(abs(g - 1) for g in p["gains"]), co.MAX_CAST_SHIFT + 1e-4)
        self.assertTrue(any("held to" in n for n in notes))
        dark = {**GOOD, "p1": 0.0, "p50": 0.2, "p99": 0.95}
        p, _ = co.correction(dark, {"mid": 0.5, "cast": [1, 1, 1]})
        self.assertLessEqual(abs(co.predicted(p, 0.2) - 0.2), co.MAX_MID_SHIFT + 0.005)
        p_on, _ = co.correction(blue, {"mid": 0.46, "cast": [1, 1, 1]}, mode="on")
        self.assertGreater(max(abs(g - 1) for g in p_on["gains"]), co.MAX_CAST_SHIFT)   # `on` is not budgeted

    def test_natural_skin_keeps_the_rooms_colour(self):
        warm = {**GOOD, "neutral_rgb": [0.58, 0.5, 0.4]}
        plain, _ = co.correction({**warm, "skin_rgb": None}, {"mid": 0.46, "cast": [1, 1, 1]})
        skin, notes = co.correction({**warm, "skin_rgb": [0.75, 0.55, 0.45]}, {"mid": 0.46, "cast": [1, 1, 1]})
        self.assertLess(abs(skin["gains"][0] - 1), abs(plain["gains"][0] - 1))
        self.assertTrue(any("natural" in n for n in notes))

    def test_one_correction_per_continuous_stretch(self):
        scenes = [{"start": 0.0, "end": 4.0, "kind": "start", "colour": {**GOOD, "p50": 0.30}},
                  {"start": 4.0, "end": 10.0, "kind": "light", "colour": {**GOOD, "p50": 0.55}}]
        doc = {"takes": {"a.mp4": {"video": {"scenes": scenes}}}}
        segs = [_seg("s1", "a.mp4", 2.0, 4.5), _seg("s2", "a.mp4", 4.5, 9.0)]
        grades, _ = co.segment_grades(doc, segs, {"mode": "auto", "look": "natural", "strength": 0})
        self.assertEqual(grades[0], grades[1])
        other = [_seg("s1", "a.mp4", 1.0, 3.0), _seg("s2", "a.mp4", 6.0, 9.0)]   # a real jump: each its own
        g2, _ = co.segment_grades(doc, other, {"mode": "auto", "look": "natural", "strength": 0})
        self.assertNotEqual(g2[0], g2[1])

    def test_unmeasured_take_gets_the_look_only(self):
        doc = {"takes": {"a.mp4": {"error": "RuntimeError: broken"}}}
        g, notes = co.segment_grades(doc, [_seg("s1", "a.mp4", 0, 2)], {"mode": "auto", "look": "warm-film", "strength": 0.5})
        self.assertEqual(g[0], co.look_filter("warm-film", 0.5))
        self.assertTrue(any("broken" in n for n in notes))


class SoundBalanceTests(unittest.TestCase):
    def test_deess_only_on_hot_sibilance(self):
        p, _ = au.take_chain(CLEAN, cf.DEFAULTS["audio"])
        self.assertNotIn("deess", p)
        p, _ = au.take_chain({**CLEAN, "bands_db": {**CLEAN["bands_db"], "sibilance": -15}}, cf.DEFAULTS["audio"])
        self.assertIn("deess", p)

    def test_takes_are_balanced_to_the_main_take(self):
        doc = {"takes": {"a.mp4": {"audio": {**CLEAN, "speech_db": -20.0}},
                         "b.mp4": {"audio": {**CLEAN, "speech_db": -26.0}}}}
        segs = [_seg("s1", "a.mp4", 0, 10), _seg("s2", "b.mp4", 0, 3)]
        gains, notes = au.take_balance(doc, segs)
        self.assertEqual(gains, [0.0, 6.0])
        self.assertEqual(au.take_balance(doc, [segs[0]])[0], [0.0])

    def test_duck_keys_on_the_cleaned_voice(self):
        quiet = {"takes": {"a.mp4": {"audio": {**CLEAN, "speech_db": -38.0}}}}
        segs = [_seg("s1", "a.mp4", 0, 10)]
        d, why = au.duck_params(quiet, segs, None, cf.DEFAULTS["audio"])
        # -38 dBFS raw, +14 dB pre-gain: keyed 18 dB under -24 dBFS
        self.assertAlmostEqual(d["threshold"], round(10 ** ((-24 - 18) / 20), 4), places=4)


class MotionCheckTests(unittest.TestCase):
    def test_whip_pan_warns(self):
        s = _seg("s1", "a.mp4", 0, 1, keyframes={"x": [{"at": "start", "value": -0.2}, {"at": "end", "value": 0.2}]})
        self.assertTrue(any("whip" in w for w in kf.motion_warnings([s])))
        slow = _seg("s1", "a.mp4", 0, 6, keyframes={"x": [{"at": "start", "value": -0.02}, {"at": "end", "value": 0.02}]})
        self.assertEqual(kf.motion_warnings([slow]), [])

    def test_push_reset_at_an_invisible_cut_warns(self):
        a = _seg("s1", "a.mp4", 0, 3, push=1.06)
        b = _seg("s2", "a.mp4", 3, 6)
        self.assertTrue(any("picture-only cut" in w for w in kf.motion_warnings([a, b])))
        c = _seg("s2", "a.mp4", 4, 6)                                # a real jump cut: no warning
        self.assertEqual(kf.motion_warnings([a, c]), [])


class SteadyLimitTests(unittest.TestCase):
    def test_soft_limit_is_gentle_and_bounded(self):
        self.assertAlmostEqual(st.soft_limit(0.5, 20, 20), 0.5, places=2)
        self.assertLess(st.soft_limit(100, 20, 20), 20)
        self.assertEqual(st.soft_limit(5, 10, 0), 0.0)
        self.assertGreater(st.soft_limit(-5, 10, 0), -10)

    def test_limit_to_crop(self):
        from reels.render.graph import Crop

        c = Crop(900, 1600, 10, 100, (), None)
        out = st.limit_to_crop(((0.0, -40.0, 0.0), (0.033, 40.0, 0.0)), c, 1080, 1920)
        self.assertGreater(out[0][1], -10)                         # only 10 px of room on the left
        self.assertLess(out[1][1], 40)


class ReframeFollowTests(unittest.TestCase):
    def test_small_wander_holds_the_window(self):
        still = {"w": 1000, "h": 1000}
        pts = [(t * 0.5, {"x": 100 + (10 if t % 2 else 0), "y": 0}) for t in range(10)]
        self.assertEqual(rf.follow_path(pts, still), [])

    def test_a_real_move_is_followed_with_eased_keys(self):
        still = {"w": 1000, "h": 1000}
        pts = [(t * 0.5, {"x": 100 + t * 40, "y": 0}) for t in range(10)]
        path = rf.follow_path(pts, still)
        self.assertGreater(len(path), 1)
        self.assertEqual(path[-1][3], rf.FOLLOW_EASE)
        self.assertLess(path[-1][1], 100 + 9 * 40)                 # lands at the dead zone's edge, not dead centre

    def test_pad_is_suggested_when_the_crop_cuts_the_person(self):
        self.assertEqual(rf._fit({"kept": 0.55}, 1080, 1920)["fit"], "pad")
        self.assertEqual(rf._fit({"kept": 0.95}, 1080, 1920)["fit"], "crop")


class PrecedenceTests(unittest.TestCase):
    def test_an_auto_plan_block_only_fills_what_is_auto(self):
        plan = {"enhance": {"source": "auto", "color": {"look": "warm-film", "strength": 0.5, "mode": "on"},
                            "audio": {"mode": "on", "denoise": "on"}}}
        c = cf.settings(None, {"enhance": {"audio": "off", "color": {"look": "moody"}}}, plan)
        self.assertEqual(c["audio"]["mode"], "off")                # the brief's off wins over a stale copy
        self.assertEqual(c["color"]["look"], "moody")              # an explicit brief look wins
        self.assertEqual(c["color"]["strength"], 0.5)              # the decision fills what was auto
        self.assertEqual(c["color"]["mode"], "auto")
        self.assertTrue(cf.stale(None, {"enhance": {"color": {"look": "moody"}}}, plan))

    def test_manual_and_hand_written_blocks_win(self):
        manual = {"enhance": {"source": "auto", "color": {"source": "manual", "look": "moody", "mode": "on"}}}
        self.assertEqual(cf.settings(None, {"enhance": {"color": {"look": "crisp-cool"}}}, manual)["color"]["look"], "moody")
        hand = {"enhance": {"audio": {"denoise": "off"}}}
        self.assertEqual(cf.settings(None, {"enhance": {"audio": {"denoise": "on"}}}, hand)["audio"]["denoise"], "off")


class GradeSeamTests(unittest.TestCase):
    def test_seam_cuts_only_at_picture_only_cuts(self):
        info = {"segments": [{"id": "a", "source": "x", "start": 0, "end": 2, "zoom": 1},
                             {"id": "b", "source": "x", "start": 2, "end": 4, "zoom": 1},
                             {"id": "c", "source": "x", "start": 6, "end": 8, "zoom": 1},
                             {"id": "d", "source": "x", "start": 8, "end": 9, "zoom": 1.2}]}
        from reels.qa.framecheck import seam_cuts

        self.assertEqual(seam_cuts(info), [(60, "a->b")])

    def test_a_colour_step_is_found(self):
        from reels.qa.framecheck import grade_seams

        means = np.full((120, 3), 100.0)
        means[60:] = [100, 100, 115]
        self.assertEqual(len(grade_seams(means, [(60, "a->b")])), 1)
        self.assertEqual(grade_seams(np.full((120, 3), 100.0), [(60, "a->b")]), [])


class CreatorEditTests(unittest.TestCase):
    STAGE_BLOCK = {"source": "auto", "stage": cf.STAGE,
                   "color": {"look": "clean-bright", "strength": 0.3, "reason": "x",
                             "auto": {"look": "clean-bright", "strength": 0.3}}}

    def test_a_hand_edit_inside_the_stage_block_wins(self):
        import copy

        plan = {"enhance": copy.deepcopy(self.STAGE_BLOCK)}
        plan["enhance"]["color"]["strength"] = 0.6                   # the creator nudged it
        plan["enhance"]["audio"] = {"denoise": "off"}                 # and added a switch
        c = cf.settings(None, {"enhance": {"color": {"strength": 0.2}}}, plan)
        self.assertEqual(c["color"]["strength"], 0.6)
        self.assertEqual(c["audio"]["denoise"], "off")
        self.assertEqual(cf.creator_part(plan["enhance"]["color"]), {"strength": 0.6})
        self.assertEqual(cf.stale(None, {"enhance": {"color": {"strength": 0.2}}}, plan), [])

    def test_untouched_stage_block_only_fills_auto(self):
        c = cf.settings(None, {"enhance": {"color": {"look": "moody"}}}, {"enhance": self.STAGE_BLOCK})
        self.assertEqual(c["color"]["look"], "moody")
        self.assertEqual(c["color"]["strength"], 0.3)
        self.assertEqual(cf.validate(self.STAGE_BLOCK), [])


class LayerTests(unittest.TestCase):
    DOC = {"takes": {"a.mp4": {"video": {"scenes": [{"start": 0.0, "end": 9.0, "kind": "start",
                                                     "colour": {**GOOD, "p1": 0.12, "p50": 0.3, "p99": 0.8}}]}}}}

    def test_correction_and_look_switch_apart(self):
        segs = [_seg("s1", "a.mp4", 0, 3)]
        both, _ = co.segment_layers(self.DOC, segs, {"mode": "auto", "look": "warm-film", "strength": 0.5})
        self.assertTrue(both[0]["correction"])
        self.assertIn("colortemperature", both[0]["look"])
        no_fix, notes = co.segment_layers(self.DOC, segs, {"mode": "auto", "correct": "off", "look": "warm-film",
                                                           "strength": 0.5})
        self.assertEqual(no_fix[0]["correction"], "")
        self.assertEqual(no_fix[0]["look"], both[0]["look"])
        self.assertIn("correction: off", notes)
        no_look, _ = co.segment_layers(self.DOC, segs, {"mode": "auto", "look": "natural", "strength": 0.5})
        self.assertEqual(no_look[0]["look"], "")
        self.assertEqual(no_look[0]["correction"], both[0]["correction"])
        self.assertEqual(cf.validate({"color": {"correct": "off"}}), [])
        self.assertTrue(cf.validate({"color": {"correct": "maybe"}}))


class TakeMatchTests(unittest.TestCase):
    def test_a_boomier_second_take_is_matched(self):
        doc = {"takes": {"a.mp4": {"audio": CLEAN},
                         "b.mp4": {"audio": {**CLEAN, "bands_db": {**CLEAN["bands_db"], "mud": -2.0}}}}}
        segs = [_seg("s1", "a.mp4", 0, 10), _seg("s2", "b.mp4", 0, 3)]
        eqs, notes = au.take_match(doc, segs)
        self.assertEqual(eqs[0], "")
        self.assertIn("equalizer=f=300", eqs[1])
        self.assertIn("g=-2.8", eqs[1])
        from reels.render.graph import gain_filter

        self.assertEqual(gain_filter([0.0, (2.0, eqs[1])], 1), ",volume=+2.00dB" + eqs[1])
        self.assertEqual(gain_filter([1.5], 0), ",volume=+1.50dB")


class StampTests(unittest.TestCase):
    def test_content_stamp_ignores_name_and_time(self):
        import os
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d) / "a.bin", Path(d) / "b.bin"
            data = os.urandom(5 << 20)
            a.write_bytes(data)
            b.write_bytes(data)
            os.utime(b, (1, 1))
            self.assertEqual(me.content_stamp(a), me.content_stamp(b))
            b.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
            self.assertNotEqual(me.content_stamp(a), me.content_stamp(b))


class HarderSceneTests(unittest.TestCase):
    def test_gradual_exposure_is_a_light_section_not_a_cut(self):
        n = 300
        lumas = [0.3 + 0.25 * min(1.0, max(0.0, (i - 120) / 60)) for i in range(n)]
        diffs = [0.02] * n
        kinds = [s["kind"] for s in me.scenes_from(diffs, lumas)]
        self.assertNotIn("cut", kinds)
        self.assertIn("light", kinds)

    def test_fast_motion_is_not_a_run_of_cuts(self):
        rng = np.random.default_rng(3)
        diffs = list(0.4 + 0.05 * rng.random(200))            # every frame changes a lot: a whip, a dance
        self.assertEqual([s["kind"] for s in me.scenes_from(diffs, [0.4] * 200)], ["start"])

    def test_low_texture_reads_no_shake(self):
        flat = np.full((64, 96), 0.5, np.float32)
        dx, dy, conf = me.phase_shift(flat, flat + 1e-4)
        self.assertEqual(me.camera_shift([(dx, dy, conf)] * 3)[2], 0.0)


@unittest.skipUnless(_ffmpeg(), "ffmpeg not found")
class FrameAccurateKeyframeTests(unittest.TestCase):
    """The compiled expressions, evaluated by FFmpeg itself on real frame timestamps, match the Python curves at every
    frame and on both sides of every key (the boundary the eye sees)."""

    def _frames(self, expr: str, n: int = 45) -> np.ndarray:
        out = subprocess.run([_ffmpeg(), "-v", "error", "-f", "lavfi", "-i", f"color=c=black:s=8x8:r=30:d={n / 30}",
                              "-vf", f"format=gray,geq=lum='clip(255*({expr}),0,255)'", "-f", "rawvideo", "-"],
                             capture_output=True, check=True).stdout
        return np.frombuffer(out, np.uint8).reshape(-1, 64)[:, 27].astype(float)

    def test_time_track_matches_python_at_every_frame(self):
        tr = kf.Track([kf.Key(0.0, 0.0), kf.Key(0.5, 1.0, "ease-out-cubic"), kf.Key(1.0, 0.2, "ease-in-out")])
        got = self._frames(tr.expr("T"))
        want = np.array([255 * tr.value(i / 30) for i in range(len(got))])
        self.assertLessEqual(float(np.abs(got - want).max()), 1.5)

    def test_frame_track_matches_python_at_every_frame(self):
        tr = kf.Track([kf.Key(0, 0.1), kf.Key(15, 0.9, "ease-out-expo"), kf.Key(30, 0.5, "hold")])
        got = self._frames(tr.expr("N"))
        want = np.array([255 * tr.value(i) for i in range(len(got))])
        self.assertLessEqual(float(np.abs(got - want).max()), 1.5)
        self.assertAlmostEqual(got[15], 255 * 0.9, delta=1.5)          # lands exactly on its key frame
