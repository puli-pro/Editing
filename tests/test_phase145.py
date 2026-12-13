"""Phase 14.5: insert cache, free-space guard, readcheck, framecheck. No HyperFrames, no video renders."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from reels import diskguard
from reels.project import ProjectError
from reels.qa import framecheck, readcheck
from reels.render import insert_cache as ic


def inputs(**over):
    base = {"hyperframes": {"pin": "0.10.2", "installed": "0.10.2"},
            "source": {"template": "t1", "fonts": "f1", "page_code": "c1"},
            "insert": {"template": "ui-steps", "text": "Pay", "data": {"a": 1}, "number": "", "emph": None,
                       "accent": "#FFD400", "compact": False, "pip": False},
            "look": {"DEEP": "#112233", "THEME_ACCENT": "#FFD400"},
            "render": {"duration": 3.8, "fps": 30, "size": [1200, 300], "mode": "overlay", "format": "mov"},
            "clip": None, "page": "p1"}
    base.update(over)
    return base


class CacheKeyTests(unittest.TestCase):
    def test_same_inputs_same_key_regardless_of_dict_order(self):
        a = inputs()
        b = {k: a[k] for k in reversed(list(a))}
        self.assertEqual(ic.make_key(a), ic.make_key(b))

    def test_every_dependency_changes_the_key(self):
        base = ic.make_key(inputs())
        changed = {
            "engine version": inputs(hyperframes={"pin": "0.10.2", "installed": "0.10.31"}),
            "template source": inputs(source={"template": "t2", "fonts": "f1", "page_code": "c1"}),
            "fonts": inputs(source={"template": "t1", "fonts": "f2", "page_code": "c1"}),
            "page code": inputs(source={"template": "t1", "fonts": "f1", "page_code": "c2"}),
            "insert data": inputs(insert={**inputs()["insert"], "data": {"a": 2}}),
            "insert text": inputs(insert={**inputs()["insert"], "text": "Pay now"}),
            "look token": inputs(look={"DEEP": "#112234", "THEME_ACCENT": "#FFD400"}),
            "duration": inputs(render={**inputs()["render"], "duration": 3.9}),
            "fps": inputs(render={**inputs()["render"], "fps": 25}),
            "clip": inputs(clip={"win": {"frames": 90}, "source": {"size": 1}}),
            "page": inputs(page="p2"),
        }
        for name, other in changed.items():
            self.assertNotEqual(base, ic.make_key(other), name)

    def test_template_tree_hash_covers_shared_files(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "index.html").write_text("<p>x</p>", encoding="utf-8")
            one = ic.hash_tree(root)
            (root / "shared.css").write_text("p{color:red}", encoding="utf-8")
            two = ic.hash_tree(root)
            (root / "shared.css").write_text("p{color:blue}", encoding="utf-8")
            self.assertEqual(len({one, two, ic.hash_tree(root)}), 3)

    def test_hyperframes_version_reads_pin_and_installed(self):
        with tempfile.TemporaryDirectory() as d:
            hf = Path(d) / "hyperframes"
            (hf / "node_modules" / "hyperframes").mkdir(parents=True)
            (hf / "package.json").write_text(json.dumps({"dependencies": {"hyperframes": "0.10.2"}}), encoding="utf-8")
            (hf / "node_modules" / "hyperframes" / "package.json").write_text(json.dumps({"version": "0.10.9"}), encoding="utf-8")
            self.assertEqual(ic.hyperframes_version(Path(d)), {"pin": "0.10.2", "installed": "0.10.9"})
            self.assertEqual(ic.hyperframes_version(Path(d) / "nowhere"), {"pin": None, "installed": None})


class CacheStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "inserts").mkdir()
        self.out = self.root / "inserts" / "a.mov"
        self.calls = 0

    def tearDown(self):
        self.tmp.cleanup()

    def render(self, payload=b"MOV"):
        def go():
            self.calls += 1
            self.out.write_bytes(payload)
        return go

    def test_miss_renders_then_hit_skips_the_render(self):
        self.assertFalse(ic.render_cached(self.root, inputs(), "mov", self.out, self.render()))
        self.assertEqual(self.calls, 1)
        self.out.unlink()
        guard = mock.Mock()
        self.assertTrue(ic.render_cached(self.root, inputs(), "mov", self.out, self.render(), before_render=guard))
        self.assertEqual(self.calls, 1)
        guard.assert_not_called()                      # no disk guard on a hit: nothing is rendered
        self.assertEqual(self.out.read_bytes(), b"MOV")

    def test_changed_input_misses(self):
        ic.render_cached(self.root, inputs(), "mov", self.out, self.render())
        ic.render_cached(self.root, inputs(page="other"), "mov", self.out, self.render(b"NEW"))
        self.assertEqual(self.calls, 2)
        self.assertEqual(self.out.read_bytes(), b"NEW")

    def test_no_cache_always_renders_and_stores_nothing(self):
        ic.render_cached(self.root, inputs(), "mov", self.out, self.render(), use_cache=False)
        ic.render_cached(self.root, inputs(), "mov", self.out, self.render(), use_cache=False)
        self.assertEqual(self.calls, 2)
        self.assertFalse(ic.cache_dir(self.root).exists())

    def test_failed_render_is_not_cached(self):
        def boom():
            raise ProjectError("render failed")
        with self.assertRaises(ProjectError):
            ic.render_cached(self.root, inputs(), "mov", self.out, boom)
        self.assertIsNone(ic.lookup(self.root, ic.make_key(inputs()), "mov"))

    def test_guard_runs_before_a_miss_and_can_stop_it(self):
        def stop():
            raise ProjectError("disk full")
        with self.assertRaises(ProjectError):
            ic.render_cached(self.root, inputs(), "mov", self.out, self.render(), before_render=stop)
        self.assertEqual(self.calls, 0)

    def test_entry_records_its_inputs(self):
        ic.render_cached(self.root, inputs(), "mov", self.out, self.render())
        meta = json.loads((ic.cache_dir(self.root) / f"{ic.make_key(inputs())}.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["insert"]["template"], "ui-steps")

    def test_prune_drops_least_recently_used(self):
        d = ic.cache_dir(self.root)
        d.mkdir(parents=True)
        for n, age in (("old", 300), ("mid", 200), ("new", 100)):
            f = d / f"{n}.mov"
            f.write_bytes(b"x" * 10)
            (d / f"{n}.json").write_text("{}", encoding="utf-8")
            os.utime(f, (1_000_000 - age, 1_000_000 - age))
        gone = ic.prune(self.root, max_files=2)
        self.assertEqual([p.stem for p in gone], ["old"])
        self.assertFalse((d / "old.json").exists())

    def test_clear_empties_the_cache(self):
        ic.render_cached(self.root, inputs(), "mov", self.out, self.render())
        n, freed = ic.clear(self.root)
        self.assertEqual((n, freed > 0), (1, True))
        self.assertEqual(list(ic.cache_dir(self.root).iterdir()), [])


class DiskGuardTests(unittest.TestCase):
    def test_short_drive_is_named_and_blocks(self):
        with mock.patch.object(diskguard, "free_gb", return_value=0.5):
            with self.assertRaises(ProjectError) as cm:
                diskguard.free_space_guard([Path("."), Path(tempfile.gettempdir())], 2.0, "insert render")
        self.assertIn("insert render", str(cm.exception))
        self.assertIn("0.5 GB free", str(cm.exception))

    def test_enough_space_passes(self):
        with mock.patch.object(diskguard, "free_gb", return_value=50.0):
            diskguard.free_space_guard([Path(".")], 2.0)

    def test_one_drive_is_checked_once(self):
        with mock.patch.object(diskguard, "free_gb", return_value=0.1):
            self.assertEqual(len(diskguard.short_drives([Path("."), Path("."), Path("..")], 1.0)), 1)


class ReadcheckTests(unittest.TestCase):
    def test_need_follows_the_rule(self):
        self.assertAlmostEqual(readcheck.need_seconds(3), 1.55)       # 0.35 * 3 + 0.5
        self.assertEqual(readcheck.need_seconds(2), 1.4)              # floor for a short card
        self.assertEqual(readcheck.need_seconds(1), 1.0)
        self.assertAlmostEqual(readcheck.need_seconds(8), 3.3)
        self.assertEqual(readcheck.need_seconds(0), 0.0)

    def info(self, start, end, mode="overlay"):
        return {"inserts": [{"id": "c", "start": start, "end": end, "mode": mode}]}

    def test_hold_levels(self):
        plan = [{"id": "c", "text": "Pay on credit"}]               # 3 words, needs 1.55 s
        self.assertEqual(readcheck.check_reading_hold(self.info(0, 2.0), plan)[0].level, "pass")
        self.assertEqual(readcheck.check_reading_hold(self.info(0, 1.3), plan)[0].level, "warn")
        self.assertEqual(readcheck.check_reading_hold(self.info(0, 0.8), plan)[0].level, "fail")

    def test_primary_text_ignores_ui_rows_and_word_ids(self):
        entry = {"text": "", "data": {"label": "Pay on credit", "screens": [{"rows": ["a b c d e f g"]}], "at": "w_0001"}}
        self.assertEqual(readcheck.count_words(readcheck.primary_text(entry)), 3)

    def test_behind_and_untexted_inserts_are_skipped(self):
        self.assertEqual(readcheck.check_reading_hold(self.info(0, 0.3, "behind"), [{"id": "c", "text": "MONO"}]), [])
        self.assertEqual(readcheck.check_reading_hold(self.info(0, 0.3), [{"id": "c", "data": {"rows": ["x"]}}]), [])

    def test_blank_frame(self):
        black = np.zeros((20, 20, 3), np.uint8)
        white = np.full((20, 20, 3), 255, np.uint8)
        noise = np.random.default_rng(1).integers(0, 255, (20, 20, 3), dtype=np.uint8)
        self.assertTrue(readcheck.is_blank(*readcheck.frame_stats(black)))
        self.assertTrue(readcheck.is_blank(*readcheck.frame_stats(white)))
        self.assertFalse(readcheck.is_blank(*readcheck.frame_stats(noise)))
        self.assertFalse(readcheck.is_blank(*readcheck.frame_stats(np.full((20, 20, 3), 90, np.uint8))))

    def test_edge_pixels_detect_clipping_only_on_the_border(self):
        a = np.zeros((40, 80), np.uint8)
        a[15:25, 20:60] = 255                                        # a pill well inside the canvas
        self.assertEqual(readcheck.edge_pixels(a), 0)
        a[15:25, 0:30] = 255                                         # text running off the left edge
        self.assertGreaterEqual(readcheck.edge_pixels(a), readcheck.EDGE_MIN_PIXELS)


class FramecheckTests(unittest.TestCase):
    def clip(self, n=30):
        rng = np.random.default_rng(3)
        base = rng.integers(60, 70, (24, 14), dtype=np.uint8)
        return np.stack([base] * n)

    def test_one_frame_flash_is_flagged(self):
        g = self.clip()
        g[12] = 230
        self.assertEqual(framecheck.flicker_frames(g), [12])

    def test_a_cut_is_not_flicker(self):
        g = self.clip()
        g[15:] = 200
        self.assertEqual(framecheck.flicker_frames(g), [])

    def test_a_two_frame_change_is_not_flicker(self):
        g = self.clip()
        g[12:14] = 230
        self.assertEqual(framecheck.flicker_frames(g), [])

    def test_planned_flash_window_is_ignored(self):
        g = self.clip()
        g[12] = 230
        self.assertEqual(framecheck.flicker_frames(g, ignore=[(0.4, 0.4)]), [])
        self.assertEqual(framecheck.flicker_frames(g, ignore=[(5.0, 5.0)]), [12])

    def test_flash_windows_from_segments(self):
        info = {"segments": [{"start": 0, "end": 2, "transition": "ease"}, {"start": 5, "end": 8, "transition": "flash"},
                             {"start": 9, "end": 10, "transition": "ease"}]}
        self.assertEqual(framecheck.flash_windows(info), [(2.0, 2.0)])      # the cut into the flash segment, once


@unittest.skipUnless(subprocess.run(["ffmpeg", "-version"], capture_output=True).returncode == 0, "ffmpeg missing")
class FramecheckOnAFileTests(unittest.TestCase):
    """A 2 s test pattern encoded by ffmpeg (a fixture, not a pipeline render): clean, then with one flashed frame."""

    def make(self, path, flash=False):
        vf = "format=yuv420p"
        if flash:
            vf = "drawbox=x=0:y=0:w=iw:h=ih:color=white@1:t=fill:enable='eq(n,20)',format=yuv420p"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=270x480:r=30:d=2", "-vf", vf,
                        "-c:v", "libx264", "-g", "15", "-pix_fmt", "yuv420p", str(path)], check=True)

    def test_clean_file_passes_and_flash_fails(self):
        with tempfile.TemporaryDirectory() as d:
            clean, flash = Path(d) / "c.mp4", Path(d) / "f.mp4"
            self.make(clean)
            self.make(flash, flash=True)
            levels = {f.check: f.level for f in framecheck.check_frames(clean, {})}
            self.assertEqual(levels, {"flicker": "pass", "seek determinism": "pass", "flash safety": "pass"})
            levels = {f.check: f.level for f in framecheck.check_frames(flash, {})}
            self.assertEqual(levels["flicker"], "fail")


class BuildInsertCacheTests(unittest.TestCase):
    """build_insert end to end with HyperFrames replaced by a fake: the second identical call must not render."""

    def setUp(self):
        from reels.project import Project

        self.tmp = tempfile.TemporaryDirectory()
        self.proj = Project("cache-test", Path(self.tmp.name))
        (self.proj.root / "inserts").mkdir()
        self.renders = 0
        self.patches = [
            mock.patch.object(Project, "open", return_value=self.proj),
            mock.patch("reels.render.insert.subprocess.run", side_effect=self.fake_render),
            mock.patch("reels.ff.ffprobe_json", return_value={"streams": [
                {"codec_type": "video", "width": 1200, "height": 300, "pix_fmt": "yuva444p12le"}]}),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def fake_render(self, argv, **kw):
        self.renders += 1
        Path(argv[argv.index("--output") + 1]).write_bytes(b"FAKE-MOV" * 10)
        return subprocess.CompletedProcess(argv, 0, "", "")

    def build(self, **kw):
        from reels.render.insert import build_insert

        args = {"template": "follow-cta", "text": "FOLLOW", "duration": 2.0, "log": lambda *_: None, **kw}
        return build_insert("cache-test", "chip", **args)

    def test_identical_second_build_is_a_cache_hit(self):
        first = self.build()
        first.unlink()
        self.build()
        self.assertEqual(self.renders, 1)
        self.assertTrue(first.exists())

    def test_changed_text_duration_or_no_cache_renders_again(self):
        self.build()
        self.build(text="SUBSCRIBE")
        self.assertEqual(self.renders, 2)
        self.build(duration=3.0)
        self.assertEqual(self.renders, 3)
        self.build(use_cache=False)
        self.assertEqual(self.renders, 4)

    def test_a_changed_look_token_renders_again(self):
        self.build()
        (self.proj.root / "analysis").mkdir()
        (self.proj.root / "analysis" / "look.json").write_text(json.dumps({"accent": "#00AAFF"}), encoding="utf-8")
        self.build()
        self.assertEqual(self.renders, 2)


class HyperframesEnvTests(unittest.TestCase):
    def test_opt_outs_are_set_and_secrets_are_dropped(self):
        from reels.render.insert import OPT_OUTS, hyperframes_env

        env = hyperframes_env({"PATH": "p", "SystemRoot": "r", "GEMINI_API_KEY": "x", "HF_TOKEN": "y", "MY_SECRET": "z",
                               "OPENAI_APIKEY": "q", "AWS_CREDENTIALS": "c", "KEYBOARD_LAYOUT": "us"})
        self.assertEqual({k for k in env if k not in OPT_OUTS}, {"PATH", "SystemRoot", "KEYBOARD_LAYOUT"})
        for name in ("HYPERFRAMES_NO_TELEMETRY", "DO_NOT_TRACK", "HYPERFRAMES_NO_UPDATE_CHECK",
                     "HYPERFRAMES_NO_AUTO_INSTALL", "HYPERFRAMES_SKIP_SKILLS"):
            self.assertEqual(env[name], "1")

    def test_pin_matches_the_lockfile(self):
        repo = Path(__file__).resolve().parents[1] / "hyperframes"
        pin = json.loads((repo / "package.json").read_text(encoding="utf-8"))["dependencies"]["hyperframes"]
        lock = json.loads((repo / "package-lock.json").read_text(encoding="utf-8"))
        self.assertRegex(pin, r"^\d+\.\d+\.\d+$")                       # exact, never a range
        self.assertEqual(lock["packages"]["node_modules/hyperframes"]["version"], pin)


class SeekRoundingTests(unittest.TestCase):
    def test_every_frame_matches_by_seek_even_where_the_time_rounds_up(self):
        import subprocess
        from reels.ff import tool
        from reels.qa import framecheck
        with tempfile.TemporaryDirectory() as d:
            clip = Path(d) / "c.mp4"
            subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=96x96:d=50:r=30",
                            "-pix_fmt", "yuv420p", "-g", "30", str(clip)], check=True)
            self.assertEqual(framecheck.seek_mismatches(clip, 1500), [])
            for idx in (1292, 1291, 1293, 777, 1499):     # 1292/30 = 43.06667 prints as 43.0667: one frame late before the fix
                import numpy as np
                a, b = framecheck._frame_at(clip, idx, True), framecheck._frame_at(clip, idx, False)
                self.assertEqual(float(np.abs(a.astype(np.float32) - b.astype(np.float32)).mean()), 0.0, idx)


if __name__ == "__main__":
    unittest.main()
