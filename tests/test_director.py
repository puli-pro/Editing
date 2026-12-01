"""Director pass: seamless audio on picture-only cuts, eased zoom moves, moments across channels, voice-first mix,
sounds that never land on the key word, caption styles and lead."""

import shutil
import subprocess
import unittest

from reels.asr.base import Word
from reels.plan import moments as mo
from reels.plan.schema import Resolved
from reels.render.captions_ass import CAPTION_LEAD_S, build_ass
from reels.render.graph import Crop, contiguous, filtergraph, mix_chain, motion_chain, motion_expr
from reels.render.run import plan_motion

HAS_FFMPEG = shutil.which("ffmpeg") is not None
A = Resolved("a", "s.mp4", 0.0, 3.0, 1.0, None, ["w_0001", "w_0002"], "", "", 90)
B = Resolved("b", "s.mp4", 3.0, 6.0, 1.12, None, ["w_0003", "w_0004"], "", "", 90)       # contiguous with A
C = Resolved("c", "s.mp4", 9.0, 12.0, 1.0, None, ["w_0005", "w_0006"], "", "", 90)       # a real jump
WORDS = [Word(f"w_{n:04d}", f"word{n}", t, t + 0.5, 0.9, "s", "s.mp4")
         for n, t in zip(range(1, 7), (0.5, 1.5, 3.5, 4.5, 9.5, 10.5))]


class SeamTests(unittest.TestCase):
    def test_no_audio_fades_on_picture_only_cuts(self):
        g = filtergraph([A, B, C], [Crop(1080, 1920, 0, 0)] * 3, None, None, "anull")
        a0 = next(l for l in g.split(";\n") if l.startswith("[0:a]"))
        a1 = next(l for l in g.split(";\n") if l.startswith("[1:a]"))
        self.assertIn("afade=t=in", a0)                    # the reel's first frame
        self.assertNotIn("afade=t=out", a0)                # A -> B is continuous speech
        self.assertNotIn("afade=t=in", a1)
        self.assertIn("afade=t=out", a1)                   # B -> C jumps in the take
        self.assertTrue(contiguous(A, B))
        self.assertFalse(contiguous(B, C))

    def test_zoom_change_glides_but_a_jump_or_a_cut_snaps(self):
        zooms, motions = plan_motion([A, B, C], 1.0)
        self.assertEqual(zooms, {1: 1.0})                  # B crops at A's zoom and moves in
        self.assertIn("1.1200", motions[1])
        self.assertIsNone(motions[2])                      # after a real jump: a cut
        snap = Resolved("b", "s.mp4", 3.0, 6.0, 1.12, None, [], "", "", 90, transition="cut")
        self.assertEqual(plan_motion([A, snap], 1.0)[0], {})

    @unittest.skipUnless(HAS_FFMPEG, "needs ffmpeg")
    def test_motion_expression_runs_in_ffmpeg(self):
        z = motion_expr([(0, 1.0), (10, 1.12)], 30) + "*(1+0.05*(1-cos(PI*(on/29)))/2)"
        p = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=1",
                            "-vf", "fps=30" + motion_chain(z), "-f", "null", "-"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)


class MixTests(unittest.TestCase):
    def test_voice_polish_and_sounds_under_speech(self):
        chains, label = mix_chain(10.0, sfx_idx=3, music={"idx": 4, "gain_db": -18, "duck": True},
                                  polish=True, music_env="max(0,1-0.5)")
        g = ";".join(chains)
        self.assertIn("highpass=f=80", g)
        self.assertIn("deesser", g)
        self.assertIn("[sfxr][key1]sidechaincompress", g)      # SFX dips under the voice
        self.assertIn("volume='max(0,1-0.5)':eval=frame", g)   # music follows the moments
        self.assertEqual(label, "amix")

    def test_polish_alone_still_builds_a_chain(self):
        chains, label = mix_chain(10.0, polish=True)
        self.assertEqual(label, "amix")

    @unittest.skipUnless(HAS_FFMPEG, "needs ffmpeg")
    def test_voice_first_mix_runs_in_ffmpeg(self):
        chains, label = mix_chain(3.0, sfx_idx=1, music={"idx": 2, "gain_db": -18, "duck": True}, polish=True,
                                  noisy=True, music_env=mo.music_envelope([mo.Moment("m", "secret", 1.0, 2.0,
                                                                                      {"music": {"duck_db": -60}})]))
        graph = ";".join(["[0:a]anull[acat]", *chains, f"[{label}]anull[out]"])
        p = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=f=220:d=3:sample_rate=48000",
                            "-f", "lavfi", "-i", "sine=f=880:d=3:sample_rate=48000",
                            "-f", "lavfi", "-i", "anoisesrc=d=3:sample_rate=48000",
                            "-filter_complex", graph, "-map", "[out]", "-f", "null", "-"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)


class MomentTests(unittest.TestCase):
    LIB = {"secret": {"zoom": {"kind": "push", "to": 1.08}, "music": {"duck_db": -60, "ramp_s": 0.3},
                      "sfx": {"quiet": True}, "captions": "whisper", "tighten": False, "cues": ["secret", "రహస్యం"]},
           "reveal": {"zoom": {"kind": "snap", "to": 1.12}, "music": {"duck_db": -8}, "sfx": {"before": "whoosh.long",
                      "land": "hit"}, "captions": "punch", "cues": ["the trick is"]}}

    def test_resolve_and_each_channel_gets_its_part(self):
        plan = {"moments": [{"id": "m1", "type": "secret", "from_word": "w_0001", "to_word": "w_0002", "reason": "lean in"},
                            {"id": "m2", "type": "reveal", "from_word": "w_0003", "to_word": "w_0003", "reason": "payoff",
                             "zoom": {"to": 1.2}}]}
        ms, errors, _ = mo.resolve(plan, [A, B], WORDS, self.LIB)
        self.assertEqual(errors, [])
        self.assertEqual(ms[1].recipe["zoom"], {"kind": "snap", "to": 1.2})          # plan override merges
        factors = mo.zoom_factors(ms, [A, B])
        self.assertIn(0, factors)
        self.assertIn(1, factors)
        env = mo.music_envelope(ms)
        self.assertTrue(env.startswith("max(0,1-max("))                               # nested for FFmpeg
        self.assertEqual(mo.quiet_windows(ms)[0][0], round(0.5 - 0.1, 3))
        cues = mo.sfx_cues(ms)
        self.assertEqual([c["sound"] for c in cues], ["whoosh.long", "hit"])
        self.assertEqual(mo.caption_styles(ms)[0][2], "whisper")

    def test_suggestions_find_cues_in_english_and_telugu(self):
        words = [Word("w_0001", "can", 0, 0.2, 1, "s", "s"), Word("w_0002", "I", 0.2, 0.3, 1, "s", "s"),
                 Word("w_0003", "tell", 0.3, 0.5, 1, "s", "s"), Word("w_0004", "a", 0.5, 0.6, 1, "s", "s"),
                 Word("w_0005", "secret?", 0.6, 1.0, 1, "s", "s"), Word("w_0006", "రహస్యం", 1.2, 1.6, 1, "s", "s")]
        seg = [Resolved("a", "s", 0, 2, 1.0, None, [w.id for w in words], "", "", 60)]
        types = {(c["type"], c["from_word"]) for c in mo.suggest(words, seg, self.LIB)}
        self.assertIn(("secret", "w_0005"), types)
        self.assertIn(("secret", "w_0006"), types)


class CaptionMomentTests(unittest.TestCase):
    def test_whisper_and_punch_styles_and_lead(self):
        seg = [Resolved("a", "s", 0.0, 4.0, 1.0, None, ["w_0001", "w_0002"], "", "", 120)]
        words = [Word("w_0001", "Secret", 1.0, 1.4, 1, "s", "s"), Word("w_0002", "Reveal", 2.5, 3.0, 1, "s", "s")]
        ass = build_ass(seg, words, {}, {"captions": {"highlight": "keywords"}}, {},
                        styles=[(0.9, 1.6, "whisper"), (2.4, 3.2, "punch")])
        events = [l for l in ass.splitlines() if l.startswith("Dialogue")]
        self.assertIn(r"\fscx84", events[0])
        self.assertIn("secret", events[0])                 # whisper is lower case
        self.assertIn(r"\fscx145", events[1])
        self.assertNotIn(r"\fscx100", events[1])           # the pop must not reset the punch size
        self.assertIn("0:00:00.95", events[0])             # 1.0 s word, card leads by CAPTION_LEAD_S
        self.assertEqual(CAPTION_LEAD_S, 0.05)


class SoundLeadTests(unittest.TestCase):
    def test_card_whoosh_peaks_before_the_word_and_quiet_moments_are_silent(self):
        from pathlib import Path

        from reels.plan import sfx
        from reels.plan.inserts import Insert

        if not (Path(__file__).resolve().parents[1] / "sfx" / "crisp" / "kit.lock.json").exists():
            self.skipTest("needs the rendered Earshot kit")
        kit = sfx.load_kit("crisp")
        preset = {"sfx": {"kit": "crisp", "auto": {"card_in": "whoosh.short", "insert_in": "pop"}}}
        card = Insert("k", "inserts/k.mp4", 3.0, 4.0, 0.5, 0.5, 1.0, "r", mode="card")
        cues, _, _ = sfx.resolve({}, [A, B], WORDS, [card], preset, kit)
        self.assertAlmostEqual(cues[0].time, 3.0 - sfx.CARD_LEAD_S, places=3)
        quiet = [mo.Moment("m", "secret", 2.5, 4.5, {"sfx": {"quiet": True}})]
        cues, _, _ = sfx.resolve({}, [A, B], WORDS, [card], preset, kit, quiet)
        self.assertEqual(cues, [])


if __name__ == "__main__":
    unittest.main()


class LookTests(unittest.TestCase):
    def setUp(self):
        import numpy as np

        self.frame = np.full((10, 10, 3), 120, np.uint8)

    def test_brand_purple_when_it_reads_off_brand_only_when_it_cannot(self):
        from reels.look import BRAND_FAMILY, decide

        cream = decide([((228, 218, 194), 0.5), ((153, 100, 77), 0.3)], self.frame, brand=BRAND_FAMILY)
        self.assertTrue(cream["halo"])                                  # white text on a cream shirt needs it
        from reels.look import _hue, _hue_dist, hexrgb

        self.assertLess(min(_hue_dist(_hue(hexrgb(cream["accent"])), _hue(hexrgb(b))) for b in BRAND_FAMILY), 0.03)
        self.assertGreaterEqual(cream["accent_contrast"], 4.5)
        purple_shirt = decide([((110, 60, 170), 0.6), ((150, 100, 80), 0.4)], self.frame, brand=BRAND_FAMILY)
        self.assertGreater(_hue_dist(_hue(hexrgb(purple_shirt["accent"])), _hue(hexrgb("#9F87FF"))), 0.03)

    def test_accent_harmonises_with_the_backdrop_when_no_brand_is_asked(self):
        from reels.look import _hue, hexrgb, decide

        band = [((228, 218, 194), 0.5), ((153, 100, 77), 0.3)]          # cream shirt, skin
        grey_wall = decide(band, self.frame, backdrop=(118, 122, 128))   # cool grey wall (the creator's room)
        h = _hue(hexrgb(grey_wall["accent"])) * 360
        self.assertTrue(h <= 60 or h >= 345, grey_wall["accent"])       # warm accent against a cool wall
        self.assertGreaterEqual(grey_wall["accent_contrast"], 4.5)
        warm_room = decide(band, self.frame, backdrop=(190, 150, 110))
        h2 = _hue(hexrgb(warm_room["accent"])) * 360
        self.assertTrue(150 <= h2 <= 280, warm_room["accent"])          # cool accent in a warm room

    def test_theme_carries_one_hue_and_readable_ink(self):
        from reels.look import _hue, contrast, hexrgb, theme_for

        t = theme_for("#FFB27A", "cool")
        self.assertLess(abs(_hue(hexrgb(t["deep"])) - _hue(hexrgb("#FFB27A"))), 0.03)
        self.assertGreaterEqual(contrast(hexrgb(t["on_deep"]), hexrgb(t["deep"])), 3.0)

    def test_vignette_only_on_flat_light(self):
        import numpy as np

        from reels.look import decide, finish_filter

        flat = np.full((40, 30, 3), 140, np.uint8)
        self.assertTrue(finish_filter(decide([((30, 30, 30), 1.0)], flat)).startswith(",vignette="))
        lit = np.full((40, 30, 3), 40, np.uint8)
        lit[12:28, 9:21] = 200                                          # a lit subject, dark edges
        self.assertEqual(finish_filter(decide([((30, 30, 30), 1.0)], lit)), "")

    def test_grade_is_gentle_and_only_when_needed(self):
        import numpy as np

        from reels.look import decide, grade_filter

        dark = decide([((30, 30, 35), 1.0)], np.full((10, 10, 3), 50, np.uint8))
        self.assertLessEqual(dark["grade"]["brightness"], 0.06)
        self.assertLessEqual(dark["grade"]["gamma"], 1.12)
        self.assertTrue(grade_filter(dark).startswith(",eq="))
        frame = np.zeros((10, 10, 3), np.uint8)
        frame[..., 0], frame[..., 1], frame[..., 2] = 160, 130, 110          # ordinary skin-and-wall footage
        self.assertEqual(grade_filter(decide([((30, 30, 35), 1.0)], frame)), "")

    def test_paper_follows_the_footage_temperature(self):
        import numpy as np

        from reels.look import PAPERS, decide

        warm = np.zeros((10, 10, 3), np.uint8)
        warm[..., 0], warm[..., 1], warm[..., 2] = 200, 150, 100
        self.assertEqual(decide([((30, 30, 30), 1.0)], warm)["paper"], PAPERS["warm"])


class LibraryTests(unittest.TestCase):
    def test_library_parses_without_yaml_boolean_keys(self):
        """YAML 1.1 reads `on:` as true: the first library lost every landing sound that way."""
        lib = mo.library()
        for name, recipe in lib.items():
            for section in ("zoom", "music", "sfx"):
                for key in (recipe.get(section) or {}):
                    self.assertIsInstance(key, str, f"{name}.{section} has a non-text key {key!r}")
        self.assertEqual(lib["reveal"]["sfx"]["land"], "hit")
