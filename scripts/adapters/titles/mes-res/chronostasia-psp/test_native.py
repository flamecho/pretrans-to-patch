import struct
import unittest
from chronostasia_format import parse_mes, read_mes_archive, read_res_archive, read_cached_archive_index


class NativeTests(unittest.TestCase):
    def test_mes_records_and_address_guard(self):
        source = struct.pack('<IIH', 1, 3, 7) + b'\x71\x08\0\x32' + '世界'.encode('cp932') + b'\0\0'
        parsed = parse_mes(source)
        self.assertEqual(parsed['commands'][0].text, '世界')
        self.assertEqual(parsed['commands'][0].raw, source[13:-1])
        broken = bytearray(source)
        struct.pack_into('<I', broken, 4, 4)
        with self.assertRaises(ValueError):
            parse_mes(broken)

    def test_shifted_operand(self):
        encoded = bytes((b-32) & 255 for b in '時間'.encode('cp932'))
        source = struct.pack('<IIH', 1, 3, 1) + b'\x71\x08\0\x4d' + encoded + b'\0\0'
        self.assertEqual(parse_mes(source)['commands'][0].text, '時間')

    def test_archive_indices(self):
        mes = struct.pack('<III', 1, 76, 1) + b'a.mes\0'.ljust(64, b'\0') + b'X'
        self.assertEqual(read_mes_archive(mes), [('a.mes', 76, 1)])
        cached = struct.pack('<I', 1) + b'a.mes\0'.ljust(56, b'\0') + struct.pack('<II', 76, 1)
        self.assertEqual(read_cached_archive_index(cached), [('a.mes', 76, 1)])
        res = struct.pack('<I', 65) + b'a.bin\0'.ljust(24, b'\0') + struct.pack('<II', 64, 1) + b'\0'*32 + b'X'
        self.assertEqual(read_res_archive(res), [('a.bin', 68, 1, 4)])

    def test_truncation(self):
        for fn in (parse_mes, read_mes_archive, read_res_archive, read_cached_archive_index):
            with self.subTest(fn=fn.__name__), self.assertRaises((ValueError, struct.error)):
                fn(b'')


if __name__ == '__main__':
    unittest.main()
