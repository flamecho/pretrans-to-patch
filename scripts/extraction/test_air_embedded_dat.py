import struct
import unittest
import zlib
from _lib.air_embedded_dat import read_index, inflate_exact


def deflate(data):
    d = zlib.compressobj(wbits=-15)
    return d.compress(data) + d.flush()


def fixture(offset=4, size=3, suffix=b"", key=b"a"):
    index = b"\x0a\x0b\x01" + bytes([len(key)*2+1]) + key
    index += b"\x09\x05\x01\x04" + bytes([offset]) + b"\x04" + bytes([size]) + b"\x01" + suffix
    return struct.pack(">I", 7) + b"abc" + deflate(index)


class EmbeddedDatTests(unittest.TestCase):
    def test_exact_extent(self):
        at, _, entries = read_index(fixture(key="日本".encode("utf-8")))
        self.assertEqual((at, entries), (7, {"日本": (4, 3)}))

    def test_truncation_and_unconsumed_data(self):
        blob = fixture()
        for bad in (blob[:3], blob[:-1], blob+b"x", fixture(suffix=b"x")):
            with self.subTest(blob=bad):
                with self.assertRaises((ValueError, zlib.error)):
                    read_index(bad)

    def test_gaps_overlaps_and_overruns(self):
        for offset, size in ((3, 3), (5, 2), (4, 4), (4, 2), (4, 0)):
            with self.subTest(offset=offset, size=size):
                with self.assertRaises(ValueError):
                    read_index(fixture(offset=offset, size=size))

    def test_references_rejected(self):
        raw_index = b"\x0a\x0b\x01\x00"
        with self.assertRaisesRegex(ValueError, "references"):
            read_index(struct.pack(">I", 4) + deflate(raw_index))

    def test_member_inflate_exact(self):
        self.assertEqual(inflate_exact(deflate(b"payload")), b"payload")
        with self.assertRaises(ValueError):
            inflate_exact(deflate(b"payload") + b"tail")


if __name__ == "__main__":
    unittest.main()
