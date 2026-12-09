"""Resource-free regressions for the conditional mirrored-ELF reader audit."""
import struct
import unittest

from read_vita_fself import decode_fself
from test_stcm2l_helpers import fself_fixture
from verify_vita_fself_dump_view import audit


def fixture():
    raw, elf = fself_fixture()
    data = bytearray(raw)
    header_length = 0x300
    data.extend(elf[:116])
    struct.pack_into('<I', data, 4, 3)
    struct.pack_into('<H', data, 10, 1)
    struct.pack_into('<3Q', data, 16, header_length, len(elf), len(data))
    return data


class DumpView(unittest.TestCase):
    def test_nonmonotonic_segment_order_and_valid_mirror(self):
        result = audit(fixture())
        self.assertEqual(result['status'], 'PASS_STATIC_DUMP_VIEW')
        self.assertEqual([r['dump_destination_offset'] for r in result['pt_load']], [0x200, 0x100])
        self.assertFalse(result['bootability_verified'])

    def test_decode_can_pass_with_corrupt_dump_copy_length(self):
        raw = fixture()
        before = decode_fself(raw)[0]
        struct.pack_into('<I', raw, 0x300 + 52 + 16, 0x90000000)
        self.assertEqual(decode_fself(raw)[0], before)
        result = audit(raw)
        self.assertEqual(result['status'], 'FAIL_DUMP_VIEW')
        self.assertFalse(result['pt_load'][0]['source_within_loaded_file'])
        self.assertFalse(result['pt_load'][0]['destination_within_elf'])

    def test_wrong_magic_even_when_copy_bounds_are_valid(self):
        raw = fixture()
        raw[0x300] = 0
        result = audit(raw)
        self.assertEqual(result['status'], 'FAIL_DUMP_VIEW')
        self.assertFalse(result['mirrored_header_matches'])

    def test_destination_and_header_size_are_not_trusted(self):
        raw = fixture()
        struct.pack_into('<I', raw, 0x300 + 52 + 4, 0xFFFFFFFF)
        self.assertEqual(audit(raw)['status'], 'FAIL_DUMP_VIEW')
        struct.pack_into('<Q', raw, 16, 0xFFFFFFFFFFFFFFFF)
        with self.assertRaises(ValueError):
            audit(raw)

    def test_wrong_declared_elf_size_rejected(self):
        raw = fixture()
        struct.pack_into('<Q', raw, 24, 0x100000000)
        with self.assertRaises(ValueError):
            audit(raw)


if __name__ == '__main__':
    unittest.main()
