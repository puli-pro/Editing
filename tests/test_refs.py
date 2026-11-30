"""Reference Intelligence: measurements on a synthetic reel, technique cards, patterns and promotion."""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np
import yaml

from reels.refs import aggregate as agg
from reels.refs import measure as m

REPO = Path(__file__).resolve().parents[1]
HAS_FFMPEG = shutil.which("ffmpeg") is not None


def card(ref_id, case="upper", wpc=2, conf=0.8):
    judged = {k: {"value": "x", "confidence": conf, "evidence": ["0.00s"]} for k in agg.JUDGED}
    judged["typography"] = {"value": {"class": "bold sans", "case": case, "words_per_card": wpc,
                                      "position": "lower third", "animation": "pop"},
                            "confidence": conf, "evidence": ["0.50s"]}
    return "---\n" + yaml.safe_dump({"ref_id": ref_id, "judged": judged}) + "---\n\n# notes\n"


def measured(ref_id, cuts, duration=10.0):
    return {"ref_id": ref_id, "duration_s": duration, "cut_times": cuts, "pacing": m.pacing(cuts, duration),
            "loudness_lufs": -12.0, "tempo": {"bpm": None, "confidence": 0}, "palette": [],
            "captions": {"band": [0.62, 0.70], "confidence": 0.5}}


@unittest.skipUnless(HAS_FFMPEG, "needs ffmpeg")
class MeasureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = Path(tempfile.mkdtemp())
        cls.video = cls.dir / "ref.mp4"
        # Consecutive colours differ in brightness: the scene score misses cuts between equally bright frames.
        colours = ["black", "white", "blue", "yellow", "red", "white"]
        inputs = [a for c in colours for a in ("-f", "lavfi", "-i", f"color={c}:s=360x640:d=1:r=30")]
        clicks = "aevalsrc='if(lt(mod(t\\,0.5)\\,0.02)\\,0.8*sin(2*PI*1000*t)\\,0)':s=22050:d=6"
        graph = "".join(f"[{i}:v]" for i in range(6)) + "concat=n=6:v=1:a=0[v]"
        subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs, "-f", "lavfi", "-i", clicks,
                        "-filter_complex", graph, "-map", "[v]", "-map", "6:a", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-shortest", str(cls.video)], check=True)

    def test_hard_cuts_found_at_each_second(self):
        cuts = m.detect_cuts(self.video)
        self.assertEqual(len(cuts), 5)
        for got, want in zip(cuts, [1, 2, 3, 4, 5]):
            self.assertAlmostEqual(got, want, delta=0.05)

    def test_pacing_numbers(self):
        p = m.pacing([1, 2, 3, 4, 5], 6.0)
        self.assertEqual(p["shot_median_s"], 1.0)
        self.assertEqual(p["cuts_first_3s"], 2)

    def test_tempo_finds_120_bpm_with_confidence(self):
        t = m.tempo(m.audio_samples(self.video))
        self.assertGreaterEqual(t["confidence"], 3)
        self.assertTrue(abs(t["bpm"] - 120) < 3 or abs(t["bpm"] - 60) < 2, t["bpm"])

    def test_palette_has_the_six_colours_dominant(self):
        frames = m.sample_frames(self.video, 6.0, 12, 36, 64)
        hexes = [p["hex"] for p in m.palette(frames, k=6)]
        self.assertEqual(len(hexes), 6)


class CaptionRowTests(unittest.TestCase):
    def test_changing_text_rows_are_found(self):
        rng = np.random.default_rng(1)
        frames = np.full((8, 192, 108, 3), 90, dtype=np.uint8)
        for k in range(8):                                    # text-like noise that changes, rows 120-135
            frames[k, 120:136, 10:98] = (rng.random((16, 88, 1)) > 0.5) * 255
        band = m.caption_rows(frames)["band"]
        self.assertLessEqual(band[0], 120 / 192 + 0.02)
        self.assertGreaterEqual(band[1], 135 / 192 - 0.02)

    def test_no_text_reports_no_band(self):
        rng = np.random.default_rng(2)
        frames = np.clip(90 + rng.normal(0, 3, (8, 192, 108, 3)), 0, 255).astype(np.uint8)   # grain, no text
        self.assertIsNone(m.caption_rows(frames)["band"])


class CardTests(unittest.TestCase):
    def setUp(self):
        self.repo = Path(tempfile.mkdtemp())
        (self.repo / "library" / "refs").mkdir(parents=True)
        (self.repo / "presets").mkdir()
        shutil.copy2(REPO / "presets" / "clean-punch.yaml", self.repo / "presets" / "clean-punch.yaml")
        shutil.copy2(REPO / "presets" / "editorial.yaml", self.repo / "presets" / "editorial.yaml")

    def add(self, rid, cuts, **kw):
        (self.repo / "refs" / rid).mkdir(parents=True)
        (self.repo / "refs" / rid / "measured.json").write_text(json.dumps(measured(rid, cuts)), encoding="utf-8")
        (self.repo / "library" / "refs" / f"{rid}.md").write_text(card(rid, **kw), encoding="utf-8")

    def test_card_without_evidence_is_skipped(self):
        self.add("a", [1, 2])
        meta = yaml.safe_load(card("b").split("---")[1])
        meta["judged"]["hook"]["evidence"] = []               # a claim with no frame behind it
        (self.repo / "library" / "refs" / "b.md").write_text("---\n" + yaml.safe_dump(meta) + "---\n",
                                                              encoding="utf-8")
        refs, skipped = agg.load_all(self.repo)
        self.assertEqual([r["id"] for r in refs], ["a"])
        self.assertTrue(any("evidence" in s for s in skipped))

    def test_cannot_tell_at_low_confidence_needs_no_evidence(self):
        self.add("a", [1, 2])
        meta = yaml.safe_load(card("b").split("---")[1])
        meta["judged"]["sfx_music"] = {"value": "can't tell from frames", "confidence": 0.2, "evidence": []}
        (self.repo / "refs" / "b").mkdir(parents=True)
        (self.repo / "refs" / "b" / "measured.json").write_text(json.dumps(measured("b", [1])), encoding="utf-8")
        (self.repo / "library" / "refs" / "b.md").write_text("---\n" + yaml.safe_dump(meta) + "---\n",
                                                              encoding="utf-8")
        refs, skipped = agg.load_all(self.repo)
        self.assertEqual(sorted(r["id"] for r in refs), ["a", "b"])

    def test_three_agreeing_refs_make_a_shared_pattern(self):
        for rid in ("a", "b", "c"):
            self.add(rid, [1.5, 3.0, 4.5, 6.0])
        self.add("d", [5.0], case="as-spoken")
        p = agg.patterns(agg.load_all(self.repo)[0])
        self.assertTrue(p["votes"]["typography.case"]["shared"])
        self.assertEqual(p["votes"]["typography.case"]["value"], "upper")
        out, _ = agg.write_patterns(self.repo)
        self.assertIn("typography.case", out.read_text(encoding="utf-8").split("## Seen")[0])

    def test_two_refs_are_not_shared(self):
        for rid in ("a", "b"):
            self.add(rid, [1, 2])
        p = agg.patterns(agg.load_all(self.repo)[0])
        self.assertFalse(p["votes"]["typography.case"]["shared"])

    def test_promote_writes_a_draft_and_never_overwrites(self):
        self.add("a", [1.5, 3.0, 4.5, 6.0, 7.5], case="as-spoken", wpc=3)
        out = agg.promote("a", "talky", self.repo)
        preset = yaml.safe_load(out.read_text(encoding="utf-8"))
        self.assertEqual(preset["status"], "draft")
        self.assertEqual(preset["captions"]["case"], "as-spoken")
        self.assertEqual(preset["captions"]["words_per_card"], [1, 3])
        self.assertEqual(preset["pacing"]["visual_change_every_s"], [1.5, 2.0])
        with self.assertRaises(FileExistsError):
            agg.promote("a", "talky", self.repo)

    def test_low_confidence_typography_is_not_promoted(self):
        self.add("a", [2.0, 4.0], case="upper", conf=0.3)
        preset = yaml.safe_load(agg.promote("a", "guess", self.repo).read_text(encoding="utf-8"))
        self.assertEqual(preset["captions"]["case"], "as-spoken")  # base (editorial) kept, not the guess
        self.assertEqual(preset["captions"]["font_latin"]["file"], "Inter-SemiBold.ttf")


if __name__ == "__main__":
    unittest.main()
