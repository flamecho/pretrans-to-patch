import unittest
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


if __name__ == '__main__':
    unittest.main()
