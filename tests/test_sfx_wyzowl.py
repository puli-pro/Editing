"""wyzowl/sfx-kit (CC0) as an SFX kit: aliases, sync placement, opt-in under-voice level, installer checks."""

import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from reels.asr.base import Word
from reels.plan import sfx
from reels.plan import sfx_wyzowl as wz
from reels.plan.schema import Resolved

REPO = Path(__file__).resolve().parents[1]
CATALOG = REPO / "sfx" / "wyzowl" / "sounds.json"
WORDS = [Word(f"w_{n:04d}", f"word{n}", n * 1.0, n * 1.0 + 0.4, 0.9, "s_001", "a.mp4") for n in range(1, 11)]
SEGS = [Resolved("a", "a.mp4", 1.0, 3.6, 1.0, None, ["w_0001", "w_0002", "w_0003"], "", "", 78)]


def fake_catalog():
    return {"license": "CC0-1.0", "version": "1.0.0", "sounds": [
        {"id": "whoosh-fast-soft", "file": "sounds/whooshes/whoosh-fast-soft.wav", "duration": 0.3, "sync": {"at": 0.1, "meets": "move-peak"},
         "level": {"lufs": -17}, "under_voiceover_db": -4, "fits_seconds": [0.1, 0.4]},
        {"id": "pop-small-in", "file": "sounds/pops/pop-small-in.wav", "duration": 0.1, "sync": {"at": 0.01, "meets": "instant"},
         "level": {"lufs": -18}, "under_voiceover_db": None, "fits_seconds": None}]}


class CatalogTests(unittest.TestCase):
    @unittest.skipUnless(CATALOG.exists(), "sfx/wyzowl/sounds.json not installed")
    def test_every_alias_points_at_a_real_sound(self):
        ids = {s["id"] for s in json.loads(CATALOG.read_text(encoding="utf-8"))["sounds"]}
        self.assertEqual(sorted(a for a, t in wz.ALIASES.items() if t not in ids), [])

    @unittest.skipUnless(CATALOG.exists(), "sfx/wyzowl/sounds.json not installed")
    def test_every_crisp_role_has_an_alias(self):
        crisp = json.loads((REPO / "sfx" / "crisp" / "kit.lock.json").read_text(encoding="utf-8"))["roles"]
        self.assertEqual(sorted(set(crisp) - set(wz.ALIASES)), [])

    def test_sync_meets_decides_alignment(self):
        peak = wz.role_from_sound(fake_catalog()["sounds"][0])
        onset = wz.role_from_sound(fake_catalog()["sounds"][1])
        self.assertEqual((peak["align"], onset["align"]), ("peak", "onset"))
        self.assertEqual(peak["takes"][0]["peak_s"], 0.1)

    def test_aliases_and_ids_are_both_roles(self):
        roles = wz.build_roles(fake_catalog(), {"whoosh.short": "whoosh-fast-soft", "gone": "nope"})
        self.assertIn("whoosh.short", roles)
        self.assertIn("pop-small-in", roles)
        self.assertNotIn("gone", roles)


class LoadAndPlaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name) / "sfx" / "wyzowl"
        for s in fake_catalog()["sounds"]:
            (base / s["file"]).parent.mkdir(parents=True, exist_ok=True)
            (base / s["file"]).write_bytes(b"RIFF")
        (base / "sounds.json").write_text(json.dumps(fake_catalog()), encoding="utf-8")
        (base / "kit.lock.json").write_text(json.dumps({"kit": "wyzowl", "catalog": "sounds.json",
                                                        "aliases": {"whoosh.short": "whoosh-fast-soft", "pop": "pop-small-in"}}), encoding="utf-8")
        self.repo = Path(self.tmp.name)
        self.kit = sfx.load_kit("wyzowl", self.repo)

    def tearDown(self):
        self.tmp.cleanup()

    def test_loader_returns_the_kit_shape(self):
        self.assertEqual(set(self.kit["roles"]), {"whoosh-fast-soft", "pop-small-in", "whoosh.short", "pop"})

    def test_missing_wav_is_reported(self):
        (self.repo / "sfx" / "wyzowl" / "sounds" / "pops" / "pop-small-in.wav").unlink()
        with self.assertRaises(FileNotFoundError):
            sfx.load_kit("wyzowl", self.repo)

    def test_cue_lands_on_the_sync_point(self):
        import reels.plan.sfx as s
        original = s.find_repo_root
        s.find_repo_root = lambda: self.repo
        try:
            plan = {"sfx": [{"id": "w", "sound": "whoosh.short", "at_word": "w_0002", "reason": "r"},
                            {"id": "p", "sound": "pop", "at_word": "w_0003", "reason": "r"}]}
            cues, errors, _ = sfx.resolve(plan, SEGS, WORDS, [], {}, self.kit)
        finally:
            s.find_repo_root = original
        self.assertEqual(errors, [])
        by = {c.id: c for c in cues}
        self.assertAlmostEqual(by["w"].start, by["w"].time - 0.1, places=3)    # take starts sync.at before the moment
        self.assertEqual(by["w"].align, "peak")
        self.assertAlmostEqual(by["p"].start, by["p"].time - 0.01, places=3)
        self.assertEqual(by["p"].align, "onset")

    def test_under_voice_is_opt_in(self):
        import reels.plan.sfx as s
        original = s.find_repo_root
        s.find_repo_root = lambda: self.repo
        plan = {"sfx": [{"id": "w", "sound": "whoosh.short", "at_word": "w_0002", "reason": "r"}]}
        try:
            off, _, _ = sfx.resolve(plan, SEGS, WORDS, [], {"sfx": {"level_db": 0}}, self.kit)
            on, _, _ = sfx.resolve(plan, SEGS, WORDS, [], {"sfx": {"level_db": 0, "under_voice": True}}, self.kit)
        finally:
            s.find_repo_root = original
        self.assertEqual(off[0].gain_db, 0.0)
        self.assertEqual(on[0].gain_db, -4.0)        # the whoosh overlaps a spoken word


class InstallTests(unittest.TestCase):
    def make_clone(self, root: Path, license_id="CC0-1.0", corrupt=False):
        cat = fake_catalog()
        cat["license"] = license_id
        for s in cat["sounds"]:
            f = root / s["file"]
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b"RIFFdata-" + s["id"].encode())
            s["sha256"] = hashlib.sha256(f.read_bytes()).hexdigest()
        if corrupt:
            cat["sounds"][0]["sha256"] = "0" * 64
        (root / "sounds.json").write_text(json.dumps(cat), encoding="utf-8")
        (root / "LICENSE").write_text("CC0", encoding="utf-8")

    def test_install_copies_verifies_and_writes_the_lock(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            self.make_clone(Path(a))
            dest = wz.install(Path(a), Path(b), commit="abc", log=lambda *_: None)
            lock = json.loads((dest / "kit.lock.json").read_text(encoding="utf-8"))
            self.assertEqual((lock["kit"], lock["source_commit"], lock["sounds"]), ("wyzowl", "abc", 2))
            self.assertTrue((dest / "sounds" / "pops" / "pop-small-in.wav").exists())

    def test_install_refuses_a_bad_hash_or_a_non_cc0_catalogue(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            self.make_clone(Path(a), corrupt=True)
            with self.assertRaises(ValueError):
                wz.install(Path(a), Path(b), log=lambda *_: None)
            self.assertFalse((Path(b) / "sfx" / "wyzowl").exists())
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            self.make_clone(Path(a), license_id="CC-BY-NC-4.0")
            with self.assertRaises(ValueError):
                wz.install(Path(a), Path(b), log=lambda *_: None)


@unittest.skipUnless((REPO / "sfx" / "wyzowl" / "kit.lock.json").exists(), "wyzowl kit not installed")
class InstalledKitTests(unittest.TestCase):
    def test_installed_kit_loads_with_all_files_and_the_alias_roles(self):
        kit = sfx.load_kit("wyzowl")
        self.assertGreaterEqual(len(kit["roles"]), 320)
        self.assertEqual(kit["roles"]["whoosh.short"]["align"], "peak")


if __name__ == "__main__":
    unittest.main()
