"""Optional Demucs separation (reels.audio.separate): never a dependency, original audio always the fallback."""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from reels.audio import separate as S


def W(text, start, end, source="a.mp4"):
    return SimpleNamespace(text=text, start=start, end=end, source=source)


class Proj(SimpleNamespace):
    pass


def project(d: str) -> Proj:
    root = Path(d)
    (root / "analysis").mkdir(parents=True, exist_ok=True)
    return Proj(root=root, analysis=root / "analysis", raw=root / "raw", slug="clip")


def fake_stems(p, source="a.mp4", **meta):
    d = S.stem_dir(p, source)
    d.mkdir(parents=True, exist_ok=True)
    (d / "voice.wav").write_bytes(b"v")
    (d / "music.wav").write_bytes(b"m")
    (d / "stems.json").write_text(json.dumps({"ok": True, "key": "k1", **meta}), encoding="utf-8")


class ControlTests(unittest.TestCase):
    def test_defaults_off_and_clamped(self):
        self.assertFalse(S.controls(None)["use"])
        self.assertFalse(S.controls({})["use"])
        c = S.controls({"separation": {"use": True, "music_db": -200, "duck_db": 99, "voice_db": 3, "junk": 1}})
        self.assertTrue(c["use"])
        self.assertEqual((c["music_db"], c["duck_db"], c["voice_db"]), (-60.0, 30.0, 3.0))
        self.assertNotIn("junk", c)
        self.assertTrue(S.controls({"separation": True})["use"])

    def test_speech_regions_merge_close_words_per_take(self):
        words = [W("a", 1.0, 1.2), W("b", 1.4, 1.6), W("c", 3.0, 3.5), W("x", 0.0, 9.0, "b.mp4")]
        self.assertEqual(S.speech_regions(words, "a.mp4", 0.35), [[1.0, 1.6], [3.0, 3.5]])

    def test_duck_expression(self):
        self.assertIsNone(S.duck_expr([], 10, 100, 400))
        self.assertIsNone(S.duck_expr([[1, 2]], 0, 100, 400))
        e = S.duck_expr([[1.0, 2.0], [4.0, 5.0], [7.0, 8.0]], 10.0, 100, 400)
        self.assertTrue(e.startswith("1-0.68377*"))          # -10 dB = 0.316 gain
        self.assertEqual(e.count("clip("), 3)
        self.assertEqual(e.count("max("), 2)
        self.assertIn("(t-0.900)/0.100", e)                  # the ramp starts attack_ms before the first word
        self.assertIn("(2.400-t)/0.400", e)                  # and recovers over release_ms after the last

    def test_duck_expression_evaluates_in_ffmpeg(self):
        from reels.ff import tool

        e = S.duck_expr([[0.5, 1.0]], 12.0, 100, 300)
        out = subprocess.run([tool("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "sine=f=440:d=2:r=8000",
                              "-af", f"volume='{e}':eval=frame,astats=metadata=1:reset=0", "-f", "null", "-"],
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)


class WorkerIsolationTests(unittest.TestCase):
    def test_worker_runs_isolated_with_pinned_versions(self):
        cmd = S.worker_command(Path("in.wav"), Path("out"), "auto", None, None)
        self.assertIn("--isolated", cmd)
        self.assertIn("--no-project", cmd)
        self.assertIn(S.DEMUCS, cmd)
        self.assertIn(S.TORCH, cmd)
        self.assertIn(S.CUDA_INDEX, cmd)
        cpu = S.worker_command(Path("in.wav"), Path("out"), "cpu", None, None)
        self.assertNotIn(S.CUDA_INDEX, cpu)                    # CPU-only machines never fetch the CUDA build

    def test_reels_never_imports_torch_or_demucs(self):
        src = Path(S.__file__).read_text(encoding="utf-8")
        self.assertNotIn("import torch", src)
        self.assertNotIn("import demucs", src)

    def test_weights_go_to_gitignored_models(self):
        env = S.worker_env(Path("/repo"))
        self.assertTrue(env["HF_HUB_CACHE"].replace("\\", "/").endswith("models/demucs/hf"))
        self.assertTrue(env["TORCH_HOME"].replace("\\", "/").endswith("models/demucs/torch"))


class CheckTests(unittest.TestCase):
    def test_drift_and_length_are_problems(self):
        good = {"samples": {"input": 10, "voice": 10, "music": 10}, "sync": [{"lag_samples": 0, "lag_ms": 0, "corr": 0.99, "at_s": 5}],
                "quality": {"reconstruction_snr_db": 60}}
        self.assertEqual(S.check(good), [])
        bad = {"samples": {"input": 10, "voice": 9, "music": 10}, "sync": [{"lag_samples": 441, "lag_ms": 10.0, "corr": 0.9, "at_s": 5}, {"lag_samples": 21, "lag_ms": 0.48, "corr": 0.9, "at_s": 9}],
               "quality": {"reconstruction_snr_db": 12}}
        self.assertEqual(len(S.check(bad)), 3)


class RenderChoiceTests(unittest.TestCase):
    def test_original_unless_asked(self):
        with tempfile.TemporaryDirectory() as d:
            p = project(d)
            fake_stems(p)
            self.assertIsNone(S.for_render(p, {}, [], ["a.mp4"], None, False, log=lambda m: None))
            self.assertIsNone(S.for_render(p, {"audio": {"separation": {"use": True}}}, [], ["a.mp4"], "original",
                                           False, log=lambda m: None))

    def test_missing_stems_fall_back_on_a_draft_and_stop_a_final(self):
        with tempfile.TemporaryDirectory() as d:
            p = project(d)
            plan = {"audio": {"separation": {"use": True}}}
            notes = []
            self.assertIsNone(S.for_render(p, plan, [], ["a.mp4"], None, False, log=notes.append))
            self.assertIn("keeps the original audio", notes[0])
            with self.assertRaises(S.SeparationError):
                S.for_render(p, plan, [], ["a.mp4"], None, True, log=notes.append)

    def test_final_refuses_stems_that_failed_their_checks(self):
        with tempfile.TemporaryDirectory() as d:
            p = project(d)
            fake_stems(p, sync=[{"lag_samples": 441, "lag_ms": 10.0, "corr": 0.9, "at_s": 5}])
            with self.assertRaises(S.SeparationError):
                S.for_render(p, {"audio": {"separation": {"use": True}}}, [], ["a.mp4"], None, True, log=lambda m: None)

    def test_remix_key_follows_controls(self):
        meta = {"key": "k1"}
        a = S.remix_key(meta, [[1, 2]], S.controls({"separation": {"music_db": -6}}))
        b = S.remix_key(meta, [[1, 2]], S.controls({"separation": {"music_db": -9}}))
        self.assertNotEqual(a, b)
        self.assertEqual(a, S.remix_key(meta, [[1, 2]], S.controls({"separation": {"music_db": -6, "use": True}})))


class GraphTests(unittest.TestCase):
    def test_segment_sound_can_come_from_another_input(self):
        from reels.render.graph import audio_only_graph

        segs = [SimpleNamespace(duration=2.0), SimpleNamespace(duration=3.0)]
        plain, _ = audio_only_graph(segs)
        self.assertIn("[0:a]", plain)
        sep, _ = audio_only_graph(segs, audio_idx=[5, 6])
        self.assertIn("[5:a]", sep)
        self.assertIn("[6:a]", sep)
        self.assertNotIn("[0:a]", sep)

    def test_approval_covers_stems_only_when_used(self):
        from reels.plan import fingerprints as F

        with tempfile.TemporaryDirectory() as d:
            p = project(d)
            fake_stems(p)
            p.words_path = p.analysis / "words.json"
            p.brief = lambda: {}
            base = F.render_inputs(p, {})
            used = F.render_inputs(p, {"audio": {"separation": {"use": True}}})
            self.assertFalse(any(k.startswith("stems ") for k in base))
            self.assertIn("stems a/voice.wav", used)
            self.assertIn("stems a/music.wav", used)


class VerdictTests(unittest.TestCase):
    def test_measured_music_or_none(self):
        self.assertIn("no music bed", S.verdict({"quality": {"voice_over_music_db": 48.0}}))
        self.assertIn("music under the voice", S.verdict({"quality": {"voice_over_music_db": 12.0}}))
        self.assertIn("unknown", S.verdict({"quality": {}}))


if __name__ == "__main__":
    unittest.main()
