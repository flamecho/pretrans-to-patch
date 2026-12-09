"""Resource-free invariants; no game files, launches, writes or deletions."""
import struct
import unittest

from _lib import il2cpp_pair_pool_append as pool
from _lib import legacy_bitmap_metrics as metrics


def fixture():
    strings = ["", "日本語", "shared", "shared", "😀"]
    data = b"".join(s.encode("utf-8") for s in strings)
    pos, rows = 0, []
    for value in strings:
        raw = value.encode("utf-8")
        rows.append(struct.pack("<II", len(raw), pos))
        pos += len(raw)
    table = b"".join(rows)
    header = [0] * 64
    header[:6] = [0xFAB11BAF, 29, 256, len(table), 256 + len(table), len(data)]
    header[6:8] = [256 + len(table) + len(data), 8]
    return struct.pack("<64I", *header) + table + data + b"METHODS!" + b"unaligned-tail"


class PoolTests(unittest.TestCase):
    def test_append_nonbmp_empty_duplicate_and_inverse(self):
        raw = fixture()
        output, proof = pool.rewrite(raw, {1: ("日本語", "简体中文😀"), 2: ("shared", ""),
                                         4: ("😀", "末尾")}, schema=pool.SCHEMA)
        header, text = pool.read(output, schema=pool.SCHEMA)
        self.assertEqual(text, ["", "简体中文😀", "", "shared", "末尾"])
        self.assertEqual(header[4] % 16, 0)
        self.assertTrue(proof["exact_inverse"])
        self.assertEqual(pool.rewrite(raw, {}, schema=pool.SCHEMA)[0], raw)
        self.assertEqual(pool.rewrite(raw, {1: ("日本語", "日本語")}, schema=pool.SCHEMA)[0], raw)
        original_header, _ = pool.read(raw, schema=pool.SCHEMA)
        inverse = bytearray(output[:len(raw)])
        inverse[16:24] = raw[16:24]
        for index in proof["changed_indices"]:
            pos = original_header[2] + index * 8
            inverse[pos:pos + 8] = raw[pos:pos + 8]
        self.assertEqual(bytes(inverse), raw)

    def test_refuse_schema_extent_overlap_index_source(self):
        raw = fixture()
        for edits in ({True: ("日本語", "中")}, {-1: ("", "中")}, {99: ("", "中")},
                      {1: ("wrong", "中")}, {1: ("日本語", None)}):
            with self.assertRaises(ValueError):
                pool.rewrite(raw, edits, schema=pool.SCHEMA)
        for bad in (raw[:100], raw[:-20]):
            with self.assertRaises(ValueError):
                pool.read(bad, schema=pool.SCHEMA)
        bad = bytearray(raw)
        struct.pack_into("<I", bad, 24, 256)  # declared nonliteral section overlaps literal rows
        with self.assertRaises(ValueError):
            pool.read(bad, schema=pool.SCHEMA)
        with self.assertRaises(ValueError):
            pool.read(raw, schema="guess-from-version")
        bad = bytearray(raw)
        struct.pack_into("<I", bad, 260, 0xFFFFFFFF)
        with self.assertRaises(ValueError):
            pool.read(bad, schema=pool.SCHEMA)


class MetricsTests(unittest.TestCase):
    def setUp(self):
        self.glyphs = {ord("中"): {"advance": 28, "vert": dict(x=-2, y=25, width=33, height=-29)},
                       ord("1"): {"advance": 14, "vert": dict(x=2, y=21, width=11, height=-22)},
                       ord(" "): {"advance": 14, "vert": dict(x=0, y=0, width=0, height=0)}}

    def test_advance_overhang_height_and_halfwidth(self):
        r = metrics.measure_line("中", self.glyphs, scale=2)
        self.assertEqual(r["advance_width"], 56)
        self.assertEqual(r["right_extent_from_pen_origin"], 62)
        self.assertEqual(r["left_overhang"], -4)
        self.assertEqual(metrics.measure_line("11", self.glyphs, scale=2)["advance_width"], 56)
        r = metrics.measure_rows(["中", "1", "中"], self.glyphs, scale=2, line_pitch=60)
        self.assertEqual(r["ink_height_span"], 178)
        self.assertEqual(metrics.measure_rows([" "], self.glyphs, scale=1, line_pitch=30)["ink_height_span"], 0)

    def test_refuse_unknown_control_and_nonfinite(self):
        for text in ("缺", "中\n1"):
            with self.assertRaises(ValueError):
                metrics.measure_line(text, self.glyphs, scale=1)
        for scale in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                metrics.measure_line("中", self.glyphs, scale=scale)
        self.glyphs[ord("1")]["advance"] = -1
        with self.assertRaises(ValueError):
            metrics.measure_line("1", self.glyphs, scale=1)


if __name__ == "__main__":
    unittest.main()
