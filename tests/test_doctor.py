"""Doctor logic with faked programs, so the tests pass on any machine."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from reels import doctor
from reels.doctor import FAIL, OK, TODO, WARN

FILTERS_WITH_ASS = """Filters:
  T.. = Timeline support
 ... ass               V->V       Render ASS subtitles onto input video using the libass library.
 ... subtitles         V->V       Render text subtitles onto input video using the libass library.
"""


def fake_world(*, ffmpeg=True, nvenc_ok=True, ass=True, node="v22.14.0", gpu=True):
    paths = {"git": "C:/git.exe", "node": "C:/node.exe" if node else None}
    if ffmpeg:
        paths |= {"ffmpeg": "C:/ffmpeg.exe", "ffprobe": "C:/ffprobe.exe"}
    if gpu:
        paths["nvidia-smi"] = "C:/nvidia-smi.exe"

    def which(name):
        return paths.get(name)

    def run(argv):
        prog, args = argv[0], argv[1:]
        if prog.endswith("ffmpeg.exe"):
            if "-version" in args:
                return 0, "ffmpeg version 8.0-full_build-www.gyan.dev\n"
            if "h264_nvenc" in args:
                return (0, "") if nvenc_ok else (1, "Cannot load nvcuda.dll\n")
            if "-filters" in args:
                return 0, FILTERS_WITH_ASS if ass else "Filters:\n"
        if prog.endswith("node.exe"):
            return 0, node + "\n"
        if prog.endswith("nvidia-smi.exe"):
            return 0, "NVIDIA GeForce RTX 3050 6GB Laptop GPU, 6144, 581.95\n"
        if prog.endswith("git.exe"):
            return 0, "git version 2.48.1.windows.1\n"
        return 127, ""

    return run, which


def statuses(report):
    return {c.name: c.status for c in report.checks}


class DoctorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def build(self, **world):
        run, which = fake_world(**world)
        return doctor.build_report(run=run, which=which, root=self.tmp, include_asr=False, include_claude=False)

    def test_healthy_machine_is_ready(self):
        report = self.build()
        s = statuses(report)
        self.assertEqual(s["ffmpeg"], OK)
        self.assertEqual(s["nvenc encoder"], OK)
        self.assertEqual(s["libass captions"], OK)
        self.assertEqual(s["nvidia gpu"], OK)
        self.assertEqual(report.facts["gpu"]["vram_mib"], 6144)
        self.assertFalse(report.failed)

    def test_missing_ffmpeg_fails_with_winget_fix(self):
        report = self.build(ffmpeg=False)
        s = statuses(report)
        self.assertEqual(s["ffmpeg"], FAIL)
        self.assertEqual(s["nvenc encoder"], TODO)
        self.assertTrue(report.failed)
        fix = next(c.fix for c in report.checks if c.name == "ffmpeg")
        self.assertIn("winget install --id Gyan.FFmpeg", fix)

    def test_listed_but_broken_nvenc_is_a_warning_not_a_failure(self):
        report = self.build(nvenc_ok=False)
        self.assertEqual(statuses(report)["nvenc encoder"], WARN)
        self.assertFalse(report.failed)

    def test_missing_libass_fails_because_captions_need_it(self):
        report = self.build(ass=False)
        self.assertEqual(statuses(report)["libass captions"], FAIL)

    def test_old_node_warns(self):
        self.assertEqual(statuses(self.build(node="v18.19.0"))["node"], WARN)

    def test_no_gpu_warns(self):
        self.assertEqual(statuses(self.build(gpu=False))["nvidia gpu"], WARN)

    def test_platform_file_is_utf8_json(self):
        report = self.build()
        path = doctor.write_platform_file(report, self.tmp)
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertTrue(data["ok"])
        self.assertEqual(data["gpu"]["name"], "NVIDIA GeForce RTX 3050 6GB Laptop GPU")
        self.assertIn("checks", data)

    def test_old_driver_nvenc_error_names_the_driver_version(self):
        log = ("[h264_nvenc @ 0x1] Driver does not support the required nvenc API version. Required: 13.1 Found: 13.0\n"
               "[h264_nvenc @ 0x1] The minimum required Nvidia driver for nvenc is 610.00 or newer\n"
               "[out#0/null @ 0x2] Nothing was written into output file\n")
        reason, fix = doctor.explain_nvenc_failure(log, 1)
        self.assertIn("13.0 found, 13.1 needed", reason)
        self.assertIn("610.00 or newer", fix)

    def test_claude_guard_reports_a_missing_config(self):
        chk = doctor.check_claude_config(self.tmp)
        self.assertEqual(chk.status, FAIL)
        self.assertIn("Start Claude Code in", chk.fix)

    def test_parse_version(self):
        self.assertEqual(doctor.parse_version("v22.14.0"), (22, 14, 0))
        self.assertEqual(doctor.parse_version("git version 2.48.1.windows.1"), (2, 48, 1))
        self.assertIsNone(doctor.parse_version("no digits"))


if __name__ == "__main__":
    unittest.main()
