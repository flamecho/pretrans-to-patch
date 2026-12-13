import struct
import unittest
from uf_font import Font, palette_from_pair


def fixture():
    header = b'UF'+struct.pack('<HI', 1, 1)+bytes.fromhex('0313190100061800')+struct.pack('<4I', 152, 32, 44, 52)
    ranges = struct.pack('<3I', 0x41, 0x42, 0)
    record = struct.pack('<BBHI', 2, 25, 100, 0)
    return header+ranges+record+b'\x23\0\0\0'*25


class NativeTests(unittest.TestCase):
    def test_native_indices_and_fixed_cell_write(self):
        raw = fixture()
        font = Font(raw)
        self.assertEqual(font.indices('A')[0], [2, 3])
        changed = font.replace_sample({'A': b'\x45\0\0\0'*25})
        self.assertEqual(changed[:52], raw[:52])
        self.assertEqual(Font(changed).indices('A')[0], [4, 5])
        self.assertEqual(font.replace_sample({}), raw)

    def test_other_uf_dialect_and_wrong_cell_rejected(self):
        raw = bytearray(fixture())
        raw[8] = 0
        with self.assertRaises(ValueError):
            Font(raw)
        with self.assertRaises(ValueError):
            Font(fixture()).replace_sample({'A': b'\0'})

    def test_palette_constructor(self):
        palette = palette_from_pair(bytes([255,255,255,127,0,0,0,127]))
        self.assertEqual(len(palette), 16)
        self.assertEqual(palette[-1], (255,255,255,254))
        self.assertEqual(palette[0], (0,0,0,0))


if __name__ == '__main__':
    unittest.main()
