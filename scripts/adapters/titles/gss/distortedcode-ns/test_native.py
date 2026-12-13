import struct
import unittest
from font_mapping import FontMapping


class NativeTests(unittest.TestCase):
    def make_font(self):
        native = bytearray(0x85310)
        for i in range(23):
            struct.pack_into('<HHH', native, 0x85278+i*6, 0x8140+i, 0x8140+i, i)
        struct.pack_into('<HH', native, 0x85308, 0x9874, 0)
        return FontMapping(native)

    def test_native_cases_and_geometry(self):
        font = self.make_font()
        self.assertEqual(font.glyph_index(0x20), 0)
        self.assertEqual(font.glyph_index(0xA1), 0x61)
        self.assertEqual(font.glyph_index(0x8141), 1)
        self.assertEqual(font.glyph_index(0x9874), 0xEC0)
        self.assertIsNone(font.glyph_index(0x9875))
        self.assertEqual(font.glyph_box(0xEC0), [2400, 2200, 2450, 2250])

    def test_wrong_native_and_index_rejected(self):
        with self.assertRaises(ValueError):
            FontMapping(b'not a flat native image')
        with self.assertRaises(ValueError):
            FontMapping.glyph_box(7168)


if __name__ == '__main__':
    unittest.main()
