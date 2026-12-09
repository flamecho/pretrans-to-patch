"""Resource-free invariants for the sparse decoded-raster auditor."""

import unittest
from verify_sparse_raster_patch import AuditError, verify_sparse_raster


class SparseRasterTests(unittest.TestCase):
    def test_nonzero_empty_index_and_row_padding(self):
        before = bytes([255] * 6 + [13, 14]) * 4
        after = bytearray(before)
        after[8 + 2:8 + 4] = bytes([5, 7])
        result = verify_sparse_raster(before, after, 6, 4, 1, [(2, 1, 4, 2)],
                                      row_stride=8, blank_pixel=b"\xff")
        self.assertEqual(result["changed_pixels"], 2)
        self.assertEqual(result["changed_pixels_per_box"], [2])

    def test_rgba_pixel_units_and_adjacent_boxes(self):
        before = bytes(4 * 3 * 2)
        after = bytearray(before)
        after[0:4] = bytes([1, 2, 3, 255])
        after[4:8] = bytes([4, 5, 6, 255])
        result = verify_sparse_raster(before, after, 3, 2, 4,
                                      [(0, 0, 1, 1), (1, 0, 2, 1)], blank_pixel=bytes(4))
        self.assertEqual(result["changed_pixels_per_box"], [1, 1])

    def test_mutated_old_glyph_refused(self):
        with self.assertRaises(AuditError):
            verify_sparse_raster(b"\0" * 8, b"\1" + b"\0" * 7,
                                 4, 2, 1, [(2, 1, 4, 2)])

    def test_mutated_padding_refused(self):
        with self.assertRaises(AuditError):
            verify_sparse_raster(b"\0" * 6, b"\0" * 5 + b"\1",
                                 2, 2, 1, [(0, 0, 2, 2)], row_stride=3)

    def test_occupied_append_slot_refused(self):
        with self.assertRaises(AuditError):
            verify_sparse_raster(b"\1\0", b"\2\0", 2, 1, 1,
                                 [(0, 0, 1, 1)], blank_pixel=b"\0")

    def test_overlap_bounds_and_stride_refused(self):
        for boxes in [[(0, 0, 2, 1), (1, 0, 3, 1)], [(0, 0, 5, 1)], [(0, -1, 1, 1)]]:
            with self.assertRaises(AuditError):
                verify_sparse_raster(bytes(8), bytes(8), 4, 2, 1, boxes)
        with self.assertRaises(AuditError):
            verify_sparse_raster(bytes(8), bytes(8), 4, 2, 1, [], row_stride=3)

    def test_no_change_has_no_false_positive(self):
        result = verify_sparse_raster(b"abcd", b"abcd", 2, 2, 1, [])
        self.assertEqual(result["changed_pixels"], 0)


if __name__ == "__main__":
    unittest.main()
