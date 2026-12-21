"""`framed` layout: a square or landscape clip shown whole as a card, never cropped to 9:16 (first movie clip)."""

from __future__ import annotations

import unittest

from reels.render.graph import Crop, _scale, picture_map
from reels.render.layout import check, resolve, to_output


class FramedTests(unittest.TestCase):
    def test_square_card_keeps_its_shape(self):
        lay = resolve({"mode": "framed", "aspect": 1.0})
        self.assertEqual(lay.src, (0, 420, 1080, 1080))           # the band a square fills in the letterbox
        x, y, w, h = lay.dst
        self.assertEqual((w, h), (864, 864))
        self.assertLessEqual(y + h, 1340)                          # ends above the caption band: captions sit under it
        self.assertGreater(lay.stage[3], 150)                      # room above the card for a title
        self.assertEqual(check({"mode": "framed", "speaker": {"scale": 0.8}}), [])

    def test_landscape_card(self):
        lay = resolve({"mode": "framed", "aspect": 9 / 16})
        self.assertEqual(lay.src[2], 1080)
        self.assertAlmostEqual(lay.dst[3] / lay.dst[2], 9 / 16, places=2)
        self.assertEqual(lay.dst[2], 1014)                         # wide clips expand to 0.94 width instead of 864

    def test_fitted_crop_maps_faces_into_the_letterbox(self):
        c = Crop(720, 720, 0, 0, fit=True)
        kx, ky, ox, oy = picture_map(c)
        self.assertEqual((kx, ky, ox, oy), (1.5, 1.5, 0.0, 420.0))
        self.assertIn("force_original_aspect_ratio=decrease", _scale(c))
        # a face in the middle of the source lands in the middle of the card
        lay = resolve({"mode": "framed", "aspect": 1.0})
        box = to_output(lay, (360 * kx + ox - 10, 360 * ky + oy - 10, 360 * kx + ox + 10, 360 * ky + oy + 10))
        x, y, w, h = lay.dst
        self.assertAlmostEqual((box[0] + box[2]) / 2, x + w / 2, delta=1)
        self.assertAlmostEqual((box[1] + box[3]) / 2, y + h / 2, delta=1)

    def test_filled_crop_is_unchanged(self):
        self.assertEqual(picture_map(Crop(1080, 1920, 0, 0)), (1.0, 1.0, 0.0, 0.0))


if __name__ == "__main__":
    unittest.main()