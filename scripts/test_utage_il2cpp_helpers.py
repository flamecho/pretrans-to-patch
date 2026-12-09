"""Synthetic regression checks. No games, keys, translation data or Unity needed."""
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import il2cpp_literals as literals
from _lib import utage_book as book


def u32(*values):
    return struct.pack(f"<{len(values)}I", *values)


def cells(values):
    return u32(len(values)) + b"".join(book.encode_string(v) for v in values)


def sample_book():
    rows = [["# header"], ["Command", "Text", "Japanese"], ["", "甲😀", "甲😀"]]
    length = sum(book.utf16_length(c) for row in rows for c in row)
    sheet = u32(len(rows))
    for i, row in enumerate(rows):
        sheet += u32(i * 3) + cells(row) + u32(0, int(i == 0))
    sheet += book.encode_string("sheet") + u32(2, length, 1)
    sheet += u32(2, 10, 11, 2) + cells(["Cache", "保持😀"]) + cells(["Tail"])
    return bytes(range(28)) + book.encode_string("sample") + u32(1, 1) + sheet


def sample_metadata(schema):
    version, count, stride, di = literals.SCHEMAS[schema]
    values = ["", "日本語", "same", "😀"]
    encoded = [s.encode("utf-8") for s in values]
    offsets = [0]
    for data in encoded:
        offsets.append(offsets[-1] + len(data))
    table = (b"".join(u32(len(data), offsets[i]) for i, data in enumerate(encoded))
             if stride == 2 else u32(*offsets))
    header = [0] * count
    header[:2] = [0xFAB11BAF, version]
    header[2:4] = [count * 4, len(table)]
    if stride == 3:
        header[4] = len(offsets)
        header[7] = len(values)
    start = count * 4 + len(table)
    payload = b"".join(encoded)
    padded = payload + bytes(-len(payload) % 4)
    header[di:di + 2] = [start, len(payload)]
    header[di + stride:di + stride + 2] = [start + len(padded), 8]
    if stride == 3:
        header[di + stride + 2] = 2
    return u32(*header) + table + padded + b"METHODS!" + b"tail"


class Books(unittest.TestCase):
    def test_exact_change_and_inverse(self):
        raw = sample_book()
        edits = {(0, 2, 1): ("甲😀", "乙😀中文"), (0, 2, 2): ("甲😀", "乙😀中文")}
        output, proof = book.patch_cells(raw, edits)
        after = book.parse(output)
        self.assertEqual(after["sheets"][0]["header_row"], 1)
        self.assertEqual(after["sheets"][0]["rows"][2]["cells"], ["", "乙😀中文", "乙😀中文"])
        self.assertEqual(after["sheets"][0]["cache_bytes"], book.parse(raw)["sheets"][0]["cache_bytes"])
        self.assertTrue(proof["exact_inverse"])
        restored, _ = book.patch_cells(output, {k: (b, a) for k, (a, b) in edits.items()})
        self.assertEqual(restored, raw)
        self.assertEqual(book.patch_cells(raw, {})[0], raw)

    def test_refuse_unsupported_or_wrong_source(self):
        raw = sample_book()
        for bad in (raw[:-1], raw + b"\0\0\0\0"):
            with self.assertRaises(ValueError):
                book.parse(bad)
        with self.assertRaises(ValueError):
            book.patch_cells(raw, {(0, 2, 1): ("wrong", "中文")})
        bad = bytearray(raw)
        at = book.parse(raw)["sheets"][0]["length_offset"]
        struct.pack_into("<I", bad, at, 1)
        with self.assertRaises(ValueError):
            book.parse(bad)


class Metadata(unittest.TestCase):
    def test_both_literal_representations(self):
        for schema in literals.SCHEMAS:
            with self.subTest(schema=schema):
                raw = sample_metadata(schema)
                output, proof = literals.rewrite(
                    raw, {1: ("日本語", "简体中文很长"), 3: ("😀", "")}, schema=schema)
                self.assertEqual(literals.read(output, schema), ["", "简体中文很长", "same", ""])
                self.assertTrue(proof["nonliteral_sections_identical"])
                restored, _ = literals.rewrite(
                    output, {1: ("简体中文很长", "日本語"), 3: ("", "😀")}, schema=schema)
                self.assertEqual(restored, raw)
                self.assertEqual(literals.rewrite(raw, {}, schema=schema)[0], raw)

    def test_reject_wrong_schema_source_and_index(self):
        raw = sample_metadata("metadata31-pairs")
        for schema in ("unknown", "metadata39-triples"):
            with self.assertRaises(ValueError):
                literals.read(raw, schema)
        for edits in ({1: ("wrong", "中文")}, {100: ("", "中文")}):
            with self.assertRaises(ValueError):
                literals.rewrite(raw, edits, schema="metadata31-pairs")
        with self.assertRaises(ValueError):
            literals.read(raw[:100], "metadata31-pairs")


if __name__ == "__main__":
    unittest.main()
