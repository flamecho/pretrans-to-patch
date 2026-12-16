import io
import unittest
import zlib
from xp3_audit_extract import XP3Archive, XP3Error


class IndexRanges(unittest.TestCase):
    def test_ranges(self):
        archive = object.__new__(XP3Archive)
        archive.file_size = 120
        archive.index_blocks = [dict(offset=23, end=32, flags=128), dict(offset=100, end=120, flags=1)]
        segment = dict(offset=40, stored_size=60, flags=0)
        archive.entries = [dict(name='sample.ks', segments=[segment])]
        archive._validate_ranges()
        for offset in (22, 31, 39, 41):
            with self.subTest(offset=offset), self.assertRaises(XP3Error):
                segment['offset'] = offset
                archive._validate_ranges()
        archive.index_blocks.pop(0)
        segment['offset'] = 19
        archive._validate_ranges()


class AdlerLowByteXor(unittest.TestCase):
    def test_transform_is_opt_in_and_precedes_adler_validation(self):
        payload = b"synthetic cp932 bytes: \x82\xa0"
        checksum = zlib.adler32(payload) & 0xFFFFFFFF
        key = checksum & 0xFF
        encoded = bytes(byte ^ key for byte in payload)

        class MemoryPath:
            def open(self, _mode):
                return io.BytesIO(encoded)

        archive = object.__new__(XP3Archive)
        archive.path = MemoryPath()
        archive.by_name = {
            "sample.ks": {
                "name": "sample.ks",
                "segments": [{"offset": 0, "stored_size": len(encoded), "original_size": len(encoded), "flags": 0}],
                "original_size": len(encoded),
                "adler32": checksum,
            }
        }
        with self.assertRaisesRegex(XP3Error, "Adler-32 mismatch"):
            archive.read_member("sample.ks")
        self.assertEqual(archive.read_member("sample.ks", adlr_xor=True), payload)


if __name__ == '__main__':
    unittest.main()
