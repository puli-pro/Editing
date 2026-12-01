"""Phase 8 hardening and follow-ups: lock drift, golden fingerprints, pacing that sees inserts, the cover's frame
and text placement, breadcrumb steps, and the doctor's skills check."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from reels import golden, lockfile
from reels.plan.inserts import Insert
from reels.plan.load import drop_holds_broken_by_inserts
from reels.plan.schema import Resolved
from reels.render.cover import best_moment, text_band
from reels.render.graph import Crop
from reels.render.insert import step_spans

REPO = Path(__file__).resolve().parents[1]


class LockTests(unittest.TestCase):
    def test_changed_or_missing_asset_is_drift(self):
        repo = Path(tempfile.mkdtemp())
        (repo / "fonts").mkdir()
        font = repo / "fonts" / "A.ttf"
        font.write_bytes(b"one")
        lockfile.write(repo)
        self.assertEqual([d for d in lockfile.drift(repo) if "A.ttf" in d], [])
        font.write_bytes(b"two")
        self.assertIn("fonts/A.ttf: changed", lockfile.drift(repo))
        font.unlink()
        self.assertIn("fonts/A.ttf: missing", lockfile.drift(repo))

    def test_no_lock_is_reported_not_crashed(self):
        self.assertIsNone(lockfile.drift(Path(tempfile.mkdtemp())))


class GoldenTests(unittest.TestCase):
    def test_check_names_the_parts_that_changed(self):
        base = {"slug": "x", "duration": 10.0, "cuts": "a", "captions": "b", "graph": "c", "inserts": "d",
                "sfx": "e", "music": "f"}
        d = Path(tempfile.mkdtemp())
        with mock.patch.object(golden, "path", lambda slug: d / f"{slug}.json"):
            (d / "x.json").write_text(json.dumps(base), encoding="utf-8")
            with mock.patch.object(golden, "fingerprint", lambda slug: base):
                self.assertEqual(golden.check("x"), [])
            with mock.patch.object(golden, "fingerprint", lambda slug: {**base, "captions": "B", "duration": 9.5}):
                self.assertEqual(golden.check("x"), ["captions: changed", "duration: 10.0 -> 9.5 s"])


class PacingTests(unittest.TestCase):
    SEGS = [Resolved("a", "s", 0, 9, 1.0, None, [], "", "", 270)]

    def test_hold_broken_by_an_insert_is_dropped(self):
        w = ["pacing: a holds one frame for 9.0 s (limit 6 s); split at a sentence break and alternate zoom"]
        card = Insert("c", "inserts/c.mp4", 4.0, 5.0, 0.5, 0.5, 1.0, "r", mode="card")
        self.assertEqual(drop_holds_broken_by_inserts(w, self.SEGS, [card]), [])

    def test_hold_not_broken_enough_is_kept(self):
        w = ["pacing: a holds one frame for 9.0 s (limit 6 s); split at a sentence break and alternate zoom"]
        late = Insert("c", "inserts/c.mp4", 7.5, 8.5, 0.5, 0.5, 1.0, "r", mode="card")
        self.assertEqual(drop_holds_broken_by_inserts(w, self.SEGS, [late]), w)   # 0-7.5 s still unchanged


class CoverTests(unittest.TestCase):
    def test_mouth_must_stay_closed_across_neighbours(self):
        seg = [Resolved("a", "v", 0.0, 4.0, 1.0, None, [], "", "", 120)]

        def face(jaw, w=0.3):
            return {"faces": [{"cx": 0.5, "cy": 0.4, "w": w, "h": 0.2, "jaw": jaw}]}
        samples = [{"t": 1.0, **face(0.5)}, {"t": 1.33, **face(0.0)}, {"t": 1.67, **face(0.6)},   # a lone closed sample
                   {"t": 2.67, **face(0.02)}, {"t": 3.0, **face(0.01)}, {"t": 3.33, **face(0.03)}]
        k, t, _ = best_moment(seg, {"v": {"samples": samples}})
        self.assertIn(t, (2.67, 3.0, 3.33))                            # inside the steadily closed stretch
        self.assertNotEqual(t, 1.33)                                   # not the lone closed sample between open ones

    def test_text_goes_above_the_head_when_there_is_room_else_below(self):
        crop = Crop(1080, 1920, 0, 0)
        low_head = {"cx": 0.5, "cy": 0.55, "w": 0.3, "h": 0.12}       # head well down the frame
        top, size = text_band(low_head, crop, 1080, 1920, 2)
        self.assertGreaterEqual(top, 270)
        self.assertLessEqual(top + 2 * size, (0.55 - 0.06) * 1920 - 0.8 * 0.12 * 1920)
        high_head = {"cx": 0.5, "cy": 0.3, "w": 0.3, "h": 0.17}
        top2, _ = text_band(high_head, crop, 1080, 1920, 2)
        self.assertGreater(top2, (0.3 + 0.085) * 1920)                 # below the chin


class TemplateAndDoctorTests(unittest.TestCase):
    def test_breadcrumb_steps(self):
        html = step_spans("Settings > Accessibility › Mono audio")
        self.assertEqual(html.count('class="step"'), 3)
        self.assertEqual(html.count('class="chev"'), 2)

    def test_doctor_skills_check_passes_on_the_repo(self):
        from reels.doctor import OK, check_skills

        self.assertEqual(check_skills(REPO).status, OK)


if __name__ == "__main__":
    unittest.main()
