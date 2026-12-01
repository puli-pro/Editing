"""Phase 7: text behind the head. Window rules, graph composition, pre-roll mapping, visibility, QA, the GPL
boundary, and (where the models and GPU exist) real worker runs on synthetic frames: frame parity and VRAM refusal."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np

from reels.asr.base import Word
from reels.cutout import run as cut
from reels.cutout.setup import model_path
from reels.plan import inserts as ins
from reels.plan.schema import Resolved
from reels.qa.checks import check_behind, check_insert_faces
from reels.render.graph import Crop, filtergraph

REPO = Path(__file__).resolve().parents[1]
WORDS = [Word(f"w_{n:04d}", f"word{n}", n * 1.0, n * 1.0 + 0.6, 0.9, "s_001", "a.mp4") for n in range(1, 12)]
SEGS = [Resolved("a", "a.mp4", 1.0, 5.8, 1.0, None, [f"w_{n:04d}" for n in range(1, 6)], "", "", 144),
        Resolved("b", "a.mp4", 7.0, 11.8, 1.1, None, [f"w_{n:04d}" for n in range(7, 12)], "", "", 144)]


def behind(**kw):
    item = {"id": "big", "file": "inserts/big.mov", "mode": "behind", "from_word": "w_0002", "to_word": "w_0004",
            "reason": "the claim, behind the head"}
    item.update(kw)
    return {"inserts": [item]}


class WindowTests(unittest.TestCase):
    def test_window_inside_one_shot_is_frame_aligned(self):
        out, errors, _ = ins.resolve(behind(), SEGS, WORDS, 9.6)
        self.assertEqual(errors, [])
        b = out[0]
        self.assertEqual((b.mode, b.segment, b.engine), ("behind", 0, "rvm"))
        self.assertAlmostEqual(b.start * 30, round(b.start * 30), places=6)
        self.assertAlmostEqual(b.end * 30, round(b.end * 30), places=6)

    def test_window_across_a_cut_is_refused(self):
        _, errors, _ = ins.resolve(behind(from_word="w_0004", to_word="w_0008"), SEGS, WORDS, 9.6)
        self.assertTrue(any("one shot" in e for e in errors))

    def test_too_short_or_long_is_refused(self):
        _, errors, _ = ins.resolve(behind(from_word="w_0002", to_word="w_0002"), SEGS, WORDS, 9.6)
        self.assertTrue(any("keep it" in e for e in errors))

    def test_behind_skips_the_face_rule_but_qa_measures_visibility(self):
        out, _, _ = ins.resolve(behind(), SEGS, WORDS, 9.6)
        self.assertEqual(ins.face_hits(out, [(1.5, (0, 0, 1080, 1920))]), [])
        info = {"inserts": [{"id": "big", "start": 1, "end": 3, "box": [0, 0, 1080, 1920], "mode": "behind"}]}
        self.assertEqual(check_insert_faces(info, [(1.5, (300, 500, 700, 900))]), [])
        self.assertEqual(check_behind({"behind": [{"id": "big", "visible": 0.82, "parity": "60 == 60"}]})[0].level, "pass")
        self.assertEqual(check_behind({"behind": [{"id": "big", "visible": 0.55}]})[0].level, "fail")


class GraphTests(unittest.TestCase):
    def test_person_goes_over_text_before_overlays_and_captions(self):
        out, _, _ = ins.resolve(behind(), SEGS, WORDS, 9.6)
        chip = ins.Insert("chip", "inserts/c.mov", 6.0, 7.0, 0.5, 0.2, 0.4, "r", 800, 220)
        g = filtergraph(SEGS, [Crop(1080, 1920, 0, 0)] * 2, "captions.ass", "fonts", "anull", out + [chip],
                        mattes={"big": 4})
        self.assertIn("[4:v]format=gray", g)                          # the matte input
        self.assertIn("alphamerge", g)
        self.assertLess(g.index("alphamerge"), g.index("[3:v]format=yuva420p,scale="))   # behind before the chip
        self.assertLess(g.index("alphamerge"), g.index("ass=filename"))                  # captions last
        self.assertIn(f"trim=start={out[0].start:.4f}:end={out[0].end:.4f}", g)


class PrerollTests(unittest.TestCase):
    def test_preroll_is_one_second_and_capped_at_file_start(self):
        crop = Crop(1080, 1920, 0, 0)
        w = cut.source_window(SEGS[0], crop, 1.0, 1.0, 3.0, 0.0)      # window 1-3 s into segment a (source 2-4 s)
        self.assertEqual((w["src_start"], w["pre_frames"], w["frames"]), (1.0, 30, 60))
        early = cut.source_window(Resolved("x", "a.mp4", 0.2, 3.0, 1.0, None, [], "", "", 84), crop, 1.0, 0.0, 2.0, 0.0)
        self.assertEqual((early["src_start"], early["pre_frames"]), (0.0, 6))   # only 0.2 s exists before

    def test_visible_share(self):
        text = np.zeros((10, 10), np.uint8)
        text[:, :] = 255
        matte = np.zeros((10, 10), np.uint8)
        matte[:, :3] = 255                                            # the speaker covers 30%
        self.assertAlmostEqual(cut.visible_share(text, matte), 0.7, places=3)


class TightShotTests(unittest.TestCase):
    def test_tight_shot_warns(self):
        tight = [Resolved("a", "a.mp4", 1.0, 5.8, 1.12, None, [f"w_{n:04d}" for n in range(1, 6)], "", "", 144)]
        _, errors, warnings = ins.resolve(behind(), tight, WORDS, 4.8)
        self.assertEqual(errors, [])
        self.assertTrue(any("1.0x shot" in w for w in warnings))


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class CompositeTests(unittest.TestCase):
    """Runs the real behind_chains graph on synthetic layers (no reel render): timing and layer order."""

    def test_speaker_covers_text_only_inside_the_window(self):
        from reels.render.graph import behind_chains

        d = Path(tempfile.mkdtemp())
        # text: full-frame alpha with a white bar on rows 300-600; matte: the "person" is columns 400-680
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                        "color=c=black@0.0:s=1080x1920:r=30:d=1,format=yuva444p10le,"
                        "drawbox=x=0:y=300:w=1080:h=300:color=white@1.0:t=fill:replace=1",
                        "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", str(d / "text.mov")], check=True)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                        "color=c=black:s=1080x1920:r=30:d=1,format=gray,drawbox=x=400:y=0:w=280:h=1920:color=white:t=fill",
                        "-frames:v", "30", "-c:v", "ffv1", "-pix_fmt", "gray", str(d / "matte.mkv")], check=True)
        chains, out = behind_chains(0, "base", 1, 2, 1.0, 2.0)
        graph = ";".join(["[0:v]format=yuv420p[base]", *chains])
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=0x2040C0:s=1080x1920:r=30:d=3",
                        "-i", str(d / "text.mov"), "-i", str(d / "matte.mkv"), "-filter_complex", graph,
                        "-map", f"[{out}]", "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p", str(d / "out.mp4")],
                       check=True)

        def px(t, x, y):
            raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(d / "out.mp4"), "-frames:v", "1",
                                  "-vf", f"crop=8:8:{x}:{y},scale=1:1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                 capture_output=True).stdout
            return tuple(raw[:3])

        beside, on_person, outside = px(1.5, 100, 450), px(1.5, 540, 450), px(0.5, 100, 450)
        self.assertGreater(min(beside), 200)                      # text visible beside the person
        self.assertLess(on_person[0], 100)                        # the person (blue picture) covers it
        self.assertLess(outside[0], 100)                          # no text outside the window
        self.assertEqual(cut.frame_count(d / "out.mp4"), 90)      # the picture keeps every frame


class LicenceTests(unittest.TestCase):
    def test_gpl_weights_are_ignored_and_never_tracked(self):
        rel = "models/rvm/rvm_mobilenetv3_fp16.onnx"
        ignored = subprocess.run(["git", "check-ignore", rel], cwd=REPO, capture_output=True, text=True)
        self.assertEqual(ignored.returncode, 0)
        tracked = subprocess.run(["git", "ls-files", "models"], cwd=REPO, capture_output=True, text=True).stdout
        self.assertEqual(tracked.strip(), "")


HAS_GPU_STACK = (model_path("rvm").exists() and shutil.which("uv") and shutil.which("nvidia-smi")
                 and shutil.which("ffmpeg"))


def synthetic_clip(path: Path, frames: int) -> None:
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=s=1080x1920:r=30:d={frames / 30}",
                    "-frames:v", str(frames), "-pix_fmt", "yuv420p", str(path)], check=True)


@unittest.skipUnless(HAS_GPU_STACK, "needs reels setup --cutout, uv, an NVIDIA GPU and ffmpeg")
class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.clip = self.dir / "clip.mp4"
        synthetic_clip(self.clip, 30)

    def test_rvm_writes_exactly_the_window_after_preroll(self):
        win = {"pre_frames": 10, "frames": 20}
        report = cut.matte_rvm(self.clip, self.dir / "m.mkv", win)
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["provider"], "CUDAExecutionProvider")
        self.assertEqual(cut.frame_count(self.dir / "m.mkv"), 20)

    def test_worker_refuses_when_vram_is_short(self):
        cmd = cut.worker_command(model_path("rvm"), self.clip, self.dir / "x.mkv", {"pre_frames": 0, "frames": 5})
        env = {**os.environ, "REELS_MIN_FREE_MIB": "999999"}
        p = subprocess.run(cmd, capture_output=True, text=True, env=env)
        self.assertEqual(p.returncode, 3)
        self.assertIn("free on the GPU", p.stdout)


@unittest.skipUnless(model_path("mediapipe").exists() and shutil.which("ffmpeg"), "needs reels setup --cutout")
class FallbackTests(unittest.TestCase):
    def test_mediapipe_matte_has_parity(self):
        d = Path(tempfile.mkdtemp())
        synthetic_clip(d / "clip.mp4", 15)
        report = cut.matte_mediapipe(d / "clip.mp4", d / "m.mkv", {"pre_frames": 5, "frames": 10})
        self.assertTrue(report["ok"], report)
        self.assertEqual(cut.frame_count(d / "m.mkv"), 10)


if __name__ == "__main__":
    unittest.main()
