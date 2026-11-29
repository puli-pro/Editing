"""Speaker framing: crop on the face that is talking, not the biggest one."""

from __future__ import annotations

import unittest

from reels.ingest.faces import speaker_center, tiles


def sample(t, faces):
    return {"t": t, "faces": [{"cx": cx, "cy": 0.4, "w": w, "h": w, "jaw": jaw} for cx, w, jaw in faces]}


class SpeakerTests(unittest.TestCase):
    def test_talking_face_beats_bigger_silent_face(self):
        # Left: small face, jaw moving (talking). Right: bigger face, jaw still (listening).
        info = {"center": {"cx": 0.7, "cy": 0.4}, "samples": [
            sample(t, [(0.72, 0.20, 0.05), (0.30, 0.12, jaw)])
            for t, jaw in zip([0.0, 0.33, 0.66, 1.0, 1.33], [0.05, 0.45, 0.10, 0.50, 0.08])]}
        center, how = speaker_center(info, 0.0, 1.5)
        self.assertAlmostEqual(center["cx"], 0.30)
        self.assertEqual(how, "speaker (jaw movement)")

    def test_nobody_talking_falls_back_to_largest_face(self):
        info = {"center": None, "samples": [sample(t, [(0.72, 0.20, 0.05), (0.30, 0.12, 0.06)])
                                            for t in (0.0, 0.33, 0.66, 1.0)]}
        center, how = speaker_center(info, 0.0, 1.5)
        self.assertAlmostEqual(center["cx"], 0.72)
        self.assertEqual(how, "largest face")

    def test_too_few_samples_uses_take_median(self):
        info = {"center": {"cx": 0.5, "cy": 0.4}, "samples": [sample(5.0, [(0.3, 0.1, 0.2)])]}
        self.assertEqual(speaker_center(info, 0.0, 1.0), ({"cx": 0.5, "cy": 0.4}, "take median"))

    def test_old_single_face_samples_still_work(self):
        info = {"center": None, "samples": [{"t": t, "cx": 0.6, "cy": 0.4, "w": 0.2, "h": 0.2} for t in (0, 0.5, 1)]}
        center, _ = speaker_center(info, 0.0, 1.0)
        self.assertAlmostEqual(center["cx"], 0.6)


class TileTests(unittest.TestCase):
    def test_wide_frames_get_overlapping_square_tiles(self):
        t = tiles(960, 540)
        self.assertGreaterEqual(len(t), 2)
        self.assertTrue(all(w == h == 540 for _, _, w, h in t))
        self.assertEqual(t[0][0], 0)
        self.assertEqual(t[-1][0] + 540, 960)            # last tile reaches the right edge

    def test_portrait_frames_use_the_whole_frame(self):
        # A top-only square would miss faces in the lower part of a phone video.
        self.assertEqual(tiles(540, 960), [(0, 0, 540, 960)])


if __name__ == "__main__":
    unittest.main()
