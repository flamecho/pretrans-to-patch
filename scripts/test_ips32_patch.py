"""Resource-free IPS32 invariants; no files are created or removed."""

import struct
import unittest

from _lib.ips32_patch import Ips32Record, apply_ips32, parse_ips32


def literal(offset, data):
    return struct.pack(">IH", offset, len(data)) + data


def rle(offset, count, value):
    return struct.pack(">IHHB", offset, 0, count, value)


def patch(*records):
    return b"IPS32" + b"".join(records) + b"EEOF"


class Ips32Tests(unittest.TestCase):
    def test_literal_rle_order_and_immutable_source(self):
        source = b"abcdefghij"
        records = parse_ips32(patch(rle(0x106, 3, ord("!")), literal(0x101, b"XY")))
        self.assertEqual(apply_ips32(source, records, source_offset_bias=0x100), b"aXYdef!!!j")
        self.assertEqual(source, b"abcdefghij")
        self.assertEqual([r.offset for r in records], [0x106, 0x101])

    def test_empty_patch_and_explicit_zero_bias(self):
        self.assertEqual(parse_ips32(patch()), [])
        self.assertEqual(apply_ips32(b"123", parse_ips32(patch(literal(0, b"x"))), source_offset_bias=0), b"x23")

    def test_supports_32_bit_offset(self):
        records = parse_ips32(patch(literal(0x12345678, b"!")))
        self.assertEqual(records[0].offset, 0x12345678)
        self.assertEqual(apply_ips32(b"abc", records, source_offset_bias=0x12345677), b"a!c")

    def test_requires_explicit_bias(self):
        with self.assertRaises(TypeError):
            apply_ips32(b"123", [])
        for bias in (True, None, "0"):
            with self.assertRaises(ValueError):
                apply_ips32(b"123", [], source_offset_bias=bias)

    def test_refuses_bounds_growth_and_wrong_source_type(self):
        for records, bias in [([Ips32Record(1, b"xx")], 2), ([Ips32Record(2, b"xx")], 0)]:
            with self.assertRaises(ValueError):
                apply_ips32(b"123", records, source_offset_bias=bias)
        with self.assertRaises(ValueError):
            apply_ips32(bytearray(b"123"), [], source_offset_bias=0)

    def test_overlap_refused_even_if_bytes_agree(self):
        for blob in [patch(literal(1, b"xx"), literal(2, b"x")), patch(rle(1, 3, 0), literal(2, b"\0"))]:
            with self.assertRaises(ValueError):
                parse_ips32(blob)
        with self.assertRaises(ValueError):
            apply_ips32(b"123", [Ips32Record(1, b"x"), Ips32Record(1, b"x")], source_offset_bias=0)

    def test_rejects_incomplete_headers_payloads_and_trailers(self):
        bad = [b"PATCH" + b"EOF", b"IPS32", b"IPS32\0\0", b"IPS32\0\0\0\0\0",
               b"IPS32" + struct.pack(">IH", 1, 5) + b"ab", b"IPS32" + struct.pack(">IH", 1, 0) + b"\0",
               patch(rle(1, 0, 0)), patch() + b"\0", patch() + b"\0\0\0\0"]
        for blob in bad:
            with self.subTest(blob=blob):
                with self.assertRaises(ValueError):
                    parse_ips32(blob)

    def test_rejects_invalid_programmatic_records(self):
        bad = [Ips32Record(-1, b"x"), Ips32Record(True, b"x"), Ips32Record(0x100000000, b"x"),
               Ips32Record(0xFFFFFFFF, b"xx"), Ips32Record(0, b""), Ips32Record(0, b"x" * 65536),
               Ips32Record(0, bytearray(b"x")), (0, b"x")]
        for record in bad:
            with self.subTest(record=str(record)[:80]):
                with self.assertRaises(ValueError):
                    apply_ips32(b"123", [record], source_offset_bias=0)


if __name__ == "__main__":
    unittest.main()
