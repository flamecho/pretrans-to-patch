"""Resource-free checks; writes no temporary files and launches no games."""
from __future__ import annotations

import math
import unittest

from _lib.tmp_sdf_metrics import align_symbol, f32, ink_position, measure_ink, round_symbol


class MetricTests(unittest.TestCase):
    def setUp(self):
        self.metrics = {"m_Width": 40.0, "m_Height": 20.0,
                        "m_HorizontalBearingX": 3.0,
                        "m_HorizontalBearingY": 14.0,
                        "m_HorizontalAdvance": 42.0, "unrelated": 17}

    def test_pixel_centres_not_pixel_corners(self):
        ink = measure_ink(bytes([0, 0, 0, 255, 255, 0, 0, 0]), 4, 2,
                          threshold=128, high_is_ink=True)
        self.assertEqual(ink.ink_pixels, 2)
        self.assertEqual(ink.centre_x_fraction, 0.5)
        self.assertEqual(ink.centre_y_fraction, 0.5)
        self.assertEqual(ink.ink_aspect, 2.0)

    def test_polarity_and_threshold_are_explicit(self):
        bright = measure_ink(bytes([0, 128, 255]), 3, 1, threshold=128, high_is_ink=True)
        dark = measure_ink(bytes([0, 128, 255]), 3, 1, threshold=128, high_is_ink=False)
        self.assertAlmostEqual(bright.centre_x_fraction, 5 / 6)
        self.assertAlmostEqual(dark.centre_x_fraction, 1 / 6)

    def test_rounding_preserves_position_advance_and_other_fields(self):
        ink = measure_ink(bytes([0, 255, 255, 0, 0, 0, 0, 0]), 4, 2, threshold=128, high_is_ink=True)
        old = self.metrics.copy()
        result = round_symbol(old, ink)
        self.assertEqual(old, self.metrics)
        self.assertEqual(result["m_HorizontalAdvance"], old["m_HorizontalAdvance"])
        self.assertEqual(result["m_Height"], old["m_Height"])
        self.assertEqual(result["m_HorizontalBearingY"], old["m_HorizontalBearingY"])
        self.assertEqual(result["unrelated"], old["unrelated"])
        ratio = result["m_Width"] / result["m_Height"] * ink.rect_height / ink.rect_width * ink.ink_aspect
        self.assertAlmostEqual(ratio, 1.0, places=6)
        for left, right in zip(ink_position(old, ink), ink_position(result, ink)):
            self.assertAlmostEqual(left, right, places=5)

    def test_only_requested_bearings_change(self):
        ink = measure_ink(bytes([255, 0, 0, 0]), 2, 2, threshold=128, high_is_ink=True)
        result = align_symbol(self.metrics, ink, target_y=-11.25, centre_in_advance=True)
        x, y = ink_position(result, ink)
        self.assertAlmostEqual(x, self.metrics["m_HorizontalAdvance"] / 2)
        self.assertAlmostEqual(y, -11.25)
        self.assertEqual({k: v for k, v in result.items() if "Bearing" not in k}, {k: v for k, v in self.metrics.items() if "Bearing" not in k})

    def test_no_implicit_alignment(self):
        ink = measure_ink(bytes([255]), 1, 1, threshold=128, high_is_ink=True)
        self.assertEqual(align_symbol(self.metrics, ink, target_y=None, centre_in_advance=False), self.metrics)

    def test_blank_and_malformed_planes_refused(self):
        for raw, width, height in ((b"", 1, 1), (b"\0", 1, 1), (b"\xff", 0, 1), (b"\xff", True, 1)):
            with self.assertRaises(ValueError):
                measure_ink(raw, width, height, threshold=128, high_is_ink=True)

    def test_nonfinite_and_unsupported_metrics_refused(self):
        for value in (math.nan, math.inf, -math.inf, 1e100):
            with self.assertRaises(ValueError):
                f32(value)
        ink = measure_ink(b"\xff", 1, 1, threshold=128, high_is_ink=True)
        with self.assertRaises(ValueError):
            round_symbol({**self.metrics, "m_Height": 0}, ink)
        with self.assertRaises(ValueError):
            align_symbol(self.metrics, ink, target_y=math.nan, centre_in_advance=False)


if __name__ == "__main__":
    unittest.main()
