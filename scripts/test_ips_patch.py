"""Resource-free failure and coordinate checks for the guarded IPS reader."""

from __future__ import annotations

import unittest

from _lib.ips_patch import IpsRecord, apply_ips, parse_ips


def literal(offset: int, data: bytes) -> bytes:
    return offset.to_bytes(3, "big") + len(data).to_bytes(2, "big") + data


class IpsPatchTests(unittest.TestCase):
    def test_literal_and_rle_with_explicit_source_mapping(self) -> None:
        blob = b"PATCH" + literal(0x101, b"AB") + b"\x00\x01\x04\x00\x00\x00\x02Z" + b"EOF"
        records = parse_ips(blob)
        original = b"01234567"
        self.assertEqual(apply_ips(original, records, source_offset_bias=0x100), b"0AB3ZZ67")
        self.assertEqual(original, b"01234567")
        self.assertEqual(records[1], IpsRecord(0x104, b"ZZ"))

    def test_unsorted_adjacent_records_are_unambiguous(self) -> None:
        records = parse_ips(b"PATCH" + literal(2, b"CD") + literal(0, b"AB") + b"EOF")
        self.assertEqual(apply_ips(b"0000", records, source_offset_bias=0), b"ABCD")

    def test_empty_patch_preserves_source(self) -> None:
        self.assertEqual(apply_ips(b"xyz", parse_ips(b"PATCHEOF"), source_offset_bias=0), b"xyz")

    def test_bad_headers_missing_eof_and_trailers_are_refused(self) -> None:
        for blob in (b"IPS32EEOF", b"PATCH", b"PATCH\x00", b"PATCHEOF\x00\x00\x01"):
            with self.subTest(blob=blob), self.assertRaises(ValueError):
                parse_ips(blob)

    def test_truncated_literal_and_rle_are_refused(self) -> None:
        for tail in (
            b"\x00\x00\x00\x00",
            b"\x00\x00\x00\x00\x04AB",
            b"\x00\x00\x00\x00\x00\x00\x02",
            b"\x00\x00\x00\x00\x00\x00\x00ZEOF",
        ):
            with self.subTest(tail=tail), self.assertRaises(ValueError):
                parse_ips(b"PATCH" + tail)

    def test_duplicate_and_partial_overlap_are_refused(self) -> None:
        for first, second in ((literal(1, b"AB"), literal(1, b"C")), (literal(1, b"ABC"), literal(3, b"D"))):
            with self.subTest(second=second), self.assertRaises(ValueError):
                parse_ips(b"PATCH" + first + second + b"EOF")

    def test_negative_source_index_and_growth_are_refused(self) -> None:
        for records, bias in (([IpsRecord(1, b"A")], 2), ([IpsRecord(2, b"AB")], 0)):
            with self.subTest(records=records), self.assertRaises(ValueError):
                apply_ips(b"000", records, source_offset_bias=bias)

    def test_manual_records_get_same_overlap_and_range_guards(self) -> None:
        for records in (
            [IpsRecord(-1, b"A")],
            [IpsRecord(0, b"")],
            [IpsRecord(0x1000000, b"A")],
            [IpsRecord(0, b"A" * 65536)],
            [IpsRecord(1, b"ABC"), IpsRecord(2, b"D")],
        ):
            with self.subTest(records=records[:1]), self.assertRaises(ValueError):
                apply_ips(b"0000", records, source_offset_bias=0)

    def test_bias_is_required_and_not_a_boolean(self) -> None:
        with self.assertRaises(TypeError):
            apply_ips(b"x", [])  # type: ignore[call-arg]
        with self.assertRaises(ValueError):
            apply_ips(b"x", [], source_offset_bias=True)


if __name__ == "__main__":
    unittest.main()
