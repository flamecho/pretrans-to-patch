"""Resource-free checks for native palette ordering and quantized edge overflow."""
import unittest
import numpy as np
from _lib.palette_coverage import quantize_grayscale_masks, assert_quantized_contour_inside, QuantizedContourError


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.palette = [(255, 255, 255, 255), (0, 0, 0, 255), (0, 0, 0, 0), (0, 0, 0, 8), (255, 255, 255, 128)]

    def test_nonzero_transparency_and_premultiplication(self):
        fill = np.array([[0, 255, 0, 128]], dtype=np.uint8)
        edge = np.array([[0, 255, 255, 128]], dtype=np.uint8)
        result = quantize_grayscale_masks(fill, edge, self.palette, 2)
        np.testing.assert_array_equal(result, [[2, 0, 1, 4]])

    def test_faint_quantized_fringe_is_not_cropped(self):
        fill = np.zeros((5, 5), dtype=np.uint8)
        edge = fill.copy()
        edge[2, 0] = 8
        edge[2, 2] = 255
        result = quantize_grayscale_masks(fill, edge, self.palette, 2)
        self.assertEqual(result[2, 0], 3)
        with self.assertRaises(QuantizedContourError) as caught:
            assert_quantized_contour_inside(result, self.palette, (1, 1, 4, 4))
        self.assertEqual(caught.exception.bounds, (0, 2, 3, 3))
        self.assertEqual(edge[2, 0], 8)

    def test_complete_bounds_and_blank(self):
        values = np.full((5, 5), 2, dtype=np.uint8)
        self.assertIsNone(assert_quantized_contour_inside(values, self.palette, (1, 1, 4, 4)))
        values[1:4, 1:4] = 0
        self.assertEqual(assert_quantized_contour_inside(values, self.palette, (1, 1, 4, 4)), (1, 1, 4, 4))

    def test_rejects_wrong_palette_and_shapes(self):
        mask = np.zeros((2, 2), dtype=np.uint8)
        with self.assertRaises(ValueError):
            quantize_grayscale_masks(mask, mask, [(255, 0, 0, 255), (0, 0, 0, 0)], 1)
        with self.assertRaises(ValueError):
            quantize_grayscale_masks(mask, mask, self.palette, 0)
        with self.assertRaises(ValueError):
            quantize_grayscale_masks(mask, mask[:1], self.palette, 2)
        with self.assertRaises(ValueError):
            assert_quantized_contour_inside(np.array([[99]], dtype=np.uint8), self.palette, (0, 0, 1, 1))


if __name__ == '__main__':
    unittest.main()
