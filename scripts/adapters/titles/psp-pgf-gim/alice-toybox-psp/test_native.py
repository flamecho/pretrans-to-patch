import struct
import tempfile
from pathlib import Path
import unittest
from pgf_native import bits, PGF
from gim_native import GIM


def gim_fixture(swizzled=False):
    header = b'MIG.00.1PSP\0'.ljust(16, b'\0')
    image = bytearray(32)
    width, height, order, pixel = (64,16,1,bytes((i*37+i//128)%256 for i in range(512))) if swizzled else (2,1,0,b'\x21')
    struct.pack_into('<8H', image, 4, 4, order, width, height, 4, 1, 1, 0)
    struct.pack_into('<I', image, 28, 32)
    palette = bytearray(32)
    struct.pack_into('<3H', palette, 4, 3, 0, 16)
    struct.pack_into('<I', palette, 28, 32)
    palette_bytes = b''.join(bytes([i*17, i*17, i*17, 255]) for i in range(16))
    image_size = 48+len(pixel)
    return header+struct.pack('<HHIII', 4, 0, image_size, image_size, 16)+image+pixel+struct.pack('<HHIII', 5,0,112,112,16)+palette+palette_bytes


def pgf_fixture():
    header = bytearray(392)
    header[4:8] = b'PGF0'
    struct.pack_into('<6I', header, 8, 2, 1, 1, 1, 1, 1)
    header[34] = 4
    struct.pack_into('<HH', header, 182, 65, 65)
    header[258:262] = b'\1\1\1\1'
    fields = [(0,14),(2,7),(1,7),(0,7),(0,7),(61,6),(0,7),(0,9),(0,32),(1,4),(15,4)]
    value, shift = 0, 0
    for field, width in fields:
        value |= field << shift
        shift += width
    glyph = value.to_bytes((shift+7)//8, 'little')
    metrics = struct.pack('<2i', 128,64)*4
    return bytes(header)+metrics+b'\0'*8+glyph


class NativeTests(unittest.TestCase):
    def test_pgf_native_metrics_and_rle(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'source.pgf'
            path.write_bytes(pgf_fixture())
            font = PGF(path)
            image, glyph = font.raster('A')
            self.assertEqual(image.size, (2,1))
            self.assertEqual(list(image.getdata()), [255,255])
            self.assertEqual(glyph['advance'], (128,64))
            self.assertEqual(font.raster('B'), (None,None))

    def test_pgf_bit_boundary_and_bad_source(self):
        self.assertEqual(bits(bytes.fromhex('0000008001000000'), 31, 2), 3)
        with self.assertRaises(ValueError):
            bits(b'\0'*4, 31, 2)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'bad.pgf'
            path.write_bytes(b'not PGF')
            with self.assertRaises(ValueError):
                PGF(path)

    def test_pgf_invalid_metric_index_is_not_zero_substituted(self):
        raw = bytearray(pgf_fixture())
        glyph_start = 392+32+8
        # Four metric indices start at glyph bit 64. Only index zero exists.
        for metric in range(4):
            broken = raw.copy()
            broken[glyph_start+8+metric] = 1
            with self.subTest(metric=metric), tempfile.TemporaryDirectory() as folder:
                path = Path(folder)/'invalid-metric.pgf'
                path.write_bytes(broken)
                with self.assertRaisesRegex(ValueError, 'metric index outside table'):
                    PGF(path)

    def test_gim_noop_index_change_and_reopen(self):
        import numpy as np
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'source.gim'
            raw = gim_fixture()
            path.write_bytes(raw)
            gim = GIM(path)
            self.assertEqual(gim.indices.tolist(), [[1, 2]])
            self.assertEqual(gim.encode_indices(gim.indices), raw)
            changed = gim.encode_indices(np.array([[3,4]], dtype=np.uint8))
            self.assertEqual(changed[:gim.pixel_start], raw[:gim.pixel_start])
            self.assertEqual(changed[gim.pixel_start+gim.pixel_size:], raw[gim.pixel_start+gim.pixel_size:])
            target = Path(folder)/'changed.gim'
            target.write_bytes(changed)
            self.assertEqual(GIM(target).indices.tolist(), [[3,4]])

    def test_gim_swizzled_coordinate_and_write(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'swizzled.gim'
            raw = gim_fixture(True)
            path.write_bytes(raw)
            gim = GIM(path)
            self.assertEqual(gim.encode_indices(gim.indices), raw)
            x, y = 39, 11
            byte_x = x//2
            source_at = (y//8)*2*128+(byte_x//16)*128+(y%8)*16+byte_x%16
            expected = raw[gim.pixel_start+source_at] >> 4
            self.assertEqual(int(gim.indices[y,x]), expected)
            values = gim.indices.copy()
            values[y,x] = (expected+1)%16
            changed = gim.encode_indices(values)
            diffs = [i for i,(a,b) in enumerate(zip(raw,changed)) if a!=b]
            self.assertEqual(diffs, [gim.pixel_start+source_at])


if __name__ == '__main__':
    unittest.main()
