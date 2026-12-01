"""Phase 6: SFX cues on word IDs (placed and re-measured within one frame), music licence gate, the mix graph,
full-frame cards with caption suppression, and the new insert templates."""

import csv
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from reels.asr.base import Word
from reels.plan import inserts as ins
from reels.plan import music as mus
from reels.plan import sfx
from reels.plan.schema import Resolved
from reels.render.captions_ass import build_ass
from reels.render.graph import mix_chain

REPO = Path(__file__).resolve().parents[1]
HAS_KIT = (REPO / "sfx" / "crisp" / "kit.lock.json").exists() and shutil.which("ffmpeg") is not None
WORDS = [Word(f"w_{n:04d}", f"word{n}", n * 1.0, n * 1.0 + 0.4, 0.9, "s_001", "a.mp4") for n in range(1, 11)]
SEGS = [Resolved("a", "a.mp4", 1.0, 3.6, 1.0, None, ["w_0001", "w_0002", "w_0003"], "", "", 78),
        Resolved("b", "a.mp4", 7.0, 9.6, 1.12, None, ["w_0007", "w_0008", "w_0009"], "", "", 78)]
PRESET = {"sfx": {"kit": "crisp", "level_db": -4, "auto": {"insert_in": "pop", "card_in": "whoosh.short",
                                                             "punch_in": "none"}}}


@unittest.skipUnless(HAS_KIT, "needs the rendered Earshot kit (earshot kit render sfx/kit.json --out sfx/crisp)")
class SfxTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kit = sfx.load_kit("crisp")

    def chip(self, mode="overlay", start=2.6):
        return ins.Insert("chip", "inserts/c.mov", start, start + 1.0, 0.5, 0.2, 0.4, "r", mode=mode)

    def test_explicit_cues_land_on_word_cut_and_insert(self):
        plan = {"sfx": [{"id": "w", "sound": "pop", "at_word": "w_0002", "reason": "r"},
                        {"id": "c", "sound": "whoosh.short", "at_cut": "b", "reason": "r"},
                        {"id": "i", "sound": "tick.crisp", "at_insert": "chip", "reason": "r"}]}
        cues, errors, _ = sfx.resolve(plan, SEGS, WORDS, [self.chip(start=3.9)], {}, self.kit)
        self.assertEqual(errors, [])
        by = {c.id: c for c in cues}
        self.assertAlmostEqual(by["w"].time, 1.0, places=3)          # w_0002 starts 1.0 s into the reel
        self.assertAlmostEqual(by["c"].time, 2.6, places=3)          # segment b starts after 78 frames
        self.assertEqual(by["c"].align, "peak")                      # whooshes peak on the cut
        self.assertLess(by["c"].start, by["c"].time - 0.1)           # so the take starts before it
        self.assertAlmostEqual(by["i"].time, 3.9, places=3)

    def test_bad_cues_are_errors(self):
        plan = {"sfx": [{"id": "x", "sound": "laser", "at_word": "w_0002", "reason": "r"},
                        {"id": "y", "sound": "pop", "at_word": "w_0005", "reason": "r"},
                        {"id": "z", "sound": "pop", "reason": "r"}]}
        _, errors, _ = sfx.resolve(plan, SEGS, WORDS, [], {}, self.kit)
        self.assertEqual(len(errors), 3)

    def test_auto_rules_sound_every_graphic_but_not_cuts(self):
        card = ins.Insert("card", "inserts/k.mp4", 1.2, 2.2, 0.5, 0.5, 1.0, "r", mode="card")
        cues, _, _ = sfx.resolve({}, SEGS, WORDS, [card, self.chip()], PRESET, self.kit)
        self.assertEqual([c.sound for c in cues], ["whoosh.short", "pop"])

    def test_no_auto_sound_on_the_first_frame(self):
        card = ins.Insert("card", "inserts/k.mp4", 0.0, 1.0, 0.5, 0.5, 1.0, "r", mode="card")
        cues, _, warnings = sfx.resolve({}, SEGS, WORDS, [card], PRESET, self.kit)
        self.assertEqual(cues, [])
        self.assertEqual(warnings, [])

    def test_cues_too_close_collapse(self):
        plan = {"sfx": [{"id": "a", "sound": "pop", "at_word": "w_0002", "reason": "r"},
                        {"id": "b", "sound": "tick", "at_word": "w_0002", "reason": "r"}]}
        cues, _, warnings = sfx.resolve(plan, SEGS, WORDS, [], {}, self.kit)
        self.assertEqual(len(cues), 1)
        self.assertTrue(any("dropped" in w for w in warnings))

    def test_stem_lands_every_cue_within_one_frame(self):
        """The Phase 6 exit test, measured on audio: build the stem, find each sound, compare to its moment."""
        from reels.qa.checks import check_sfx_timing

        plan = {"sfx": [{"id": f"s{k}", "sound": s, "at_word": w, "reason": "r"}
                        for k, (s, w) in enumerate([("pop", "w_0002"), ("whoosh.short", "w_0003"),
                                                    ("tick.crisp", "w_0008"), ("hit", "w_0009")])]}
        cues, errors, _ = sfx.resolve(plan, SEGS, WORDS, [], {}, self.kit)
        self.assertEqual(errors, [])
        work = Path(tempfile.mkdtemp())
        stem = sfx.build_stem(cues, 5.2, work)
        info = {"sfx_stem": str(stem), "sfx": [c.__dict__ for c in cues]}
        f = check_sfx_timing(info)[0]
        self.assertEqual(f.level, "pass", f.message)
        self.assertLessEqual(f.data["worst_ms"], 1000 / 30)


class MusicGateTests(unittest.TestCase):
    def setUp(self):
        self.repo = Path(tempfile.mkdtemp())
        (self.repo / "music").mkdir()
        (self.repo / "music" / "bed.mp3").write_bytes(b"x")
        self.plan = {"platform": "reels", "music": {"file": "music/bed.mp3", "gain_db": -18}}

    def row(self, **kw):
        r = {"file": "bed.mp3", "source_url": "u", "licence": "CC0", "commercial_use": "yes",
             "platforms_allowed": "all", "attribution_required": "no", "added": "2026-12-01"}
        r.update(kw)
        with (self.repo / "music" / "LICENSES.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(r))
            w.writeheader()
            w.writerow(r)

    def test_track_without_a_licence_row_blocks_export(self):
        m, errors, _ = mus.resolve(self.plan, {"platform": "reels"}, 30, self.repo)
        self.assertIsNone(m)
        self.assertTrue(any("no row" in e for e in errors))

    def test_not_commercial_or_wrong_platform_blocks(self):
        self.row(commercial_use="no")
        self.assertTrue(mus.resolve(self.plan, {"platform": "reels"}, 30, self.repo)[1])
        self.row(platforms_allowed="shorts")
        self.assertTrue(any("not licensed for reels" in e for e in mus.resolve(self.plan, {"platform": "reels"}, 30, self.repo)[1]))

    def test_licensed_track_passes_and_long_short_warns(self):
        self.row()
        m, errors, _ = mus.resolve(self.plan, {"platform": "reels"}, 30, self.repo)
        self.assertEqual(errors, [])
        self.assertEqual(m["gain_db"], -18)
        _, _, warnings = mus.resolve({**self.plan, "platform": "shorts"}, {"platform": "shorts",
                                     "length_seconds": {"warn_music_over": 60}}, 64, self.repo)
        self.assertTrue(warnings)


class MixGraphTests(unittest.TestCase):
    def test_voice_only_is_untouched(self):
        self.assertEqual(mix_chain(10.0), ([], "acat"))

    def test_music_is_levelled_18_under_the_voice_and_ducked(self):
        chains, label = mix_chain(10.0, sfx_idx=5, music={"idx": 6, "gain_db": -18, "duck": True})
        g = ";".join(chains)
        self.assertEqual(label, "amix")
        self.assertIn("loudnorm=I=-32.0", g)
        self.assertIn("sidechaincompress", g)
        self.assertIn("amix=inputs=3:normalize=0", g)


class CardTests(unittest.TestCase):
    def test_card_mode_skips_placement_and_the_face_rule(self):
        plan = {"inserts": [{"id": "hook", "file": "inserts/hook.mp4", "mode": "card", "from_word": "w_0001",
                             "to_word": "w_0002", "reason": "hook title"}]}
        out, errors, _ = ins.resolve(plan, SEGS, WORDS, 5.2)
        self.assertEqual(errors, [])
        self.assertEqual(out[0].mode, "card")
        self.assertEqual(ins.face_hits(out, [(0.5, (0, 0, 1080, 1920))]), [])

    def test_captions_are_quiet_during_cards(self):
        words = [Word("w_0001", "hello", 0.1, 0.4, 0.9, "s", "a"), Word("w_0002", "world", 1.5, 1.9, 0.9, "s", "a")]
        seg = [Resolved("a", "a", 0.0, 2.0, 1.0, None, ["w_0001", "w_0002"], "", "", 60)]
        loud = build_ass(seg, words, {}, {}, {})
        quiet = build_ass(seg, words, {}, {}, {}, quiet=[(0.0, 1.0)])
        self.assertIn("HELLO", loud)
        self.assertNotIn("HELLO", quiet)
        self.assertIn("WORLD", quiet)


class TemplateTests(unittest.TestCase):
    def test_every_template_fills_completely(self):
        from reels.render.insert import BRAND, fill, template_meta, word_spans

        for d in sorted(p for p in (REPO / "hyperframes" / "templates").iterdir() if p.is_dir()):
            meta = template_meta(d / "template.json")
            values = {**BRAND, "TEXT": "MONO AUDIO", "ACCENT": "#9F87FF", "WIDTH": str(meta["size"][0]),
                      "HEIGHT": str(meta["size"][1]), "WORDS_HTML": word_spans("look the same", "same"), "STEPS_HTML": "x", "FRAME": "f.png", "TOP_PX": "300",
                      "FADE": "top: 0;", "PIP_HTML": "", "PIP_CLASS": "",
                      "NUMBER": "01", "FIT_PX": "300", "DURATION": "2", "TAP_AT": "0.9", "LEAVE_AT": "1.7", "DOT": "grid",
                      "PADDING": "0", "BODY_HTML": "", "DEVICE_CSS": "", "THEME_ACCENT": "#FF9F40", "DEEP": "#E0750B",
                      "DEEP_2": "#B26900", "ON_DEEP": "#FFFFFF", "PANEL": "#FBF8F3"}
            html = fill((d / "index.html").read_text(encoding="utf-8").replace("{{PIP_CSS}}", ""), values)
            import re
            self.assertEqual(re.findall(r"\{\{[A-Z_]+\}\}", html), [], d.name)
            self.assertIn(meta["mode"], ("overlay", "card", "behind", "cover"))

    def test_emphasis_word_gets_the_serif(self):
        from reels.render.insert import word_spans

        html = word_spans("look the same.", "same")
        self.assertEqual(html.count('class="w emph"'), 1)
        self.assertIn("animation-delay:0.32s", html)


if __name__ == "__main__":
    unittest.main()
