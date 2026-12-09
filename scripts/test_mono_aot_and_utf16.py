"""Resource-free invariants; no game, emulator, fixtures, or filesystem writes."""
import struct
import unittest
from _lib.mono_aot_v67 import decode_value, encode_value, read_offset_table
from verify_utf16_line_endings import audit_bytes


class CompressedValues(unittest.TestCase):
    def test_all_forms_roundtrip_and_fixed_width(self):
        for value in [0, 127, 128, 16383, 16384, 0x1fffffff, -1, -(1 << 31), (1 << 31) - 1]:
            encoded = encode_value(value)
            self.assertEqual(decode_value(encoded), (value, len(encoded)))
        self.assertEqual(decode_value(encode_value(12, width=4)), (12, 4))
        with self.assertRaises(ValueError):
            encode_value(128, width=1)
        with self.assertRaises(ValueError):
            encode_value(1 << 31)

    def test_truncation_prefix_and_enclosing_bounds(self):
        for raw in [b'', b'\x80', b'\xc0\x01', b'\xff\0\0\0', b'\xe0\0\0\0']:
            with self.assertRaises(ValueError):
                decode_value(raw)
        with self.assertRaises(ValueError):
            decode_value(b'\x80\x01', limit=1)

    def test_group_deltas_signed_and_indices(self):
        group_a = encode_value(100) + encode_value(10) + encode_value(-3)
        group_b = encode_value(800)
        raw = struct.pack('<4I2H', 4, 3, 2, 2, 0, len(group_a)) + group_a + group_b
        self.assertEqual(read_offset_table(raw, 0, limit=len(raw))['offsets'], [100, 110, 107, 800])
        for bad in [struct.pack('<4I', 0xffffffff, 1, 0xffffffff, 2),
                    struct.pack('<4I', 1, 0, 0, 2),
                    struct.pack('<4IH', 1, 1, 1, 2, 99)]:
            with self.assertRaises(ValueError):
                read_offset_table(bad, 0, limit=len(bad))
        with self.assertRaises(ValueError):
            read_offset_table(raw, 0, limit=len(raw) - 1)


class Utf16Conventions(unittest.TestCase):
    def raw(self, text):
        return b'\xff\xfe' + text.encode('utf-16-le')

    def test_native_newline_and_normalized_identity(self):
        before = audit_bytes(self.raw('//注释\n正文\n末行'), expected='LF')
        after = audit_bytes(self.raw('//注释\r\n正文\r\n末行'), expected='CRLF')
        self.assertEqual(before['status'], after['status'])
        self.assertEqual(before['normalized_utf8_sha256'], after['normalized_utf8_sha256'])
        self.assertNotEqual(before['raw_sha256'], after['raw_sha256'])
        self.assertFalse(after['ends_with_line_break'])
        self.assertEqual(audit_bytes(self.raw('甲\r\n乙\n'), expected='CRLF')['status'], 'FAIL_EOL_CONVENTION')

    def test_wording_eof_bom_and_surrogates(self):
        normal = audit_bytes(self.raw('正文'), expected='CRLF')
        for text in ['正问', '正文\r\n']:
            self.assertNotEqual(normal['normalized_utf8_sha256'], audit_bytes(self.raw(text), expected='CRLF')['normalized_utf8_sha256'])
        for raw in [b'', b'\xfe\xff\0A', b'\xff\xfeA', b'\xff\xfe\0\xd8']:
            with self.assertRaises((ValueError, UnicodeDecodeError)):
                audit_bytes(raw, expected='CRLF')


if __name__ == '__main__':
    unittest.main()
