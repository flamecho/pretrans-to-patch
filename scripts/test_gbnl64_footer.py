"""Resource-free regression checks for the guarded footer GBNL codec.

Run with normal Python, never -O. Fixtures are constructed entirely in memory;
no game files, temporary directories or cleanup operations are used.
"""
import struct
import unittest

from _lib import gbnl64_footer


def fixture(*, numeric_only=False):
    if numeric_only:
        rows = struct.pack('<II', 123, 456)
        columns = [(0, 0)]
        descriptors = struct.pack('<HH', *columns[0])
        data = bytearray(rows + descriptors)
        data.extend(b'\0' * (-len(data) % 16))
        header = [int.from_bytes(b'GBNL', 'little'), 1, 16, 4, 0, 0,
                  2, 4, 1, len(rows), 0, 0, 8, 0, 0, 0]
    else:
        columns = [(0, 0), (1, 4), (2, 6), (5, 8), (5, 16)]
        strings = ['resource_key', '原説明', '共通文']
        offsets = []
        pool = bytearray()
        for text in strings:
            offsets.append(len(pool))
            pool.extend(text.encode('utf-8') + b'\0')
        data = bytearray(48)
        for row in range(2):
            struct.pack_into('<IBxHQQ', data, row * 24, 100 + row,
                             10 + row, 500 + row, offsets[0], offsets[row + 1])
        data.extend(b''.join(struct.pack('<HH', *c) for c in columns))
        data.extend(b'\0' * (-len(data) % 16))
        pool_start = len(data)
        data.extend(pool)
        data.extend(b'\0' * (-len(data) % 16))
        header = [int.from_bytes(b'GBNL', 'little'), 1, 16, 4, 0, 0,
                  2, 24, len(columns), 48, len(strings), pool_start,
                  8, 0, 0, 0]
    return bytes(data + struct.pack('<16I', *header))


class FooterGbnlTests(unittest.TestCase):
    def test_no_change_identity(self):
        raw = fixture()
        self.assertEqual(gbnl64_footer.rewrite(raw, {}), raw)
        self.assertEqual(gbnl64_footer.rewrite(raw, {(0, 16): '原説明'}), raw)

    def test_numeric_only_identity(self):
        raw = fixture(numeric_only=True)
        self.assertEqual(gbnl64_footer.read(raw)['values'], [])
        self.assertEqual(gbnl64_footer.rewrite(raw, {}), raw)

    def test_append_preserves_keys_scalars_and_old_pool(self):
        raw = fixture()
        before = gbnl64_footer.read(raw)
        out = gbnl64_footer.rewrite(raw, {(0, 16): '中文𠀀说明'})
        after = gbnl64_footer.read(out)
        values = {(v['row'], v['column']): v['text'] for v in after['values']}
        self.assertEqual(values[(0, 16)], '中文𠀀说明')
        self.assertEqual(values[(1, 16)], '共通文')
        self.assertEqual(values[(0, 8)], 'resource_key')
        self.assertEqual(values[(1, 8)], 'resource_key')
        restored = bytearray(out[:before['pool_end']])
        restored[16:24] = raw[16:24]
        self.assertEqual(bytes(restored), raw[:before['pool_end']])
        self.assertEqual(after['header'][10], before['header'][10] + 1)
        self.assertEqual(after['header'][11], before['header'][11])

    def test_shared_appended_string(self):
        raw = fixture()
        out = gbnl64_footer.rewrite(raw, {(0, 16): '共用译文', (1, 16): '共用译文'})
        parsed = gbnl64_footer.read(out)
        refs = [v['offset'] for v in parsed['values'] if v['column'] == 16]
        self.assertEqual(refs[0], refs[1])
        self.assertEqual(parsed['header'][10], 4)

    def test_empty_string(self):
        out = gbnl64_footer.rewrite(fixture(), {(0, 16): ''})
        self.assertEqual(gbnl64_footer.read(out)['values'][1]['text'], '')

    def test_bad_edit_selectors(self):
        for selector in ((2, 16), (0, 0), (0, 9)):
            with self.subTest(selector=selector), self.assertRaises(ValueError):
                gbnl64_footer.rewrite(fixture(), {selector: '中文'})

    def test_bad_text(self):
        for text in (None, 123, 'a\0b'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                gbnl64_footer.rewrite(fixture(), {(0, 16): text})

    def test_unsupported_footer(self):
        raw = fixture()
        for field, value in ((1, 2), (4, 2), (12, 4), (15, 1)):
            bad = bytearray(raw)
            struct.pack_into('<I', bad, len(bad) - 64 + field * 4, value)
            with self.subTest(field=field), self.assertRaises(ValueError):
                gbnl64_footer.read(bad)
        with self.assertRaises(ValueError):
            gbnl64_footer.read(b'GBNL')

    def test_bad_column_descriptors(self):
        for kind, offset in ((99, 8), (5, 20), (5, 0)):
            bad = bytearray(fixture())
            struct.pack_into('<HH', bad, 48 + 3 * 4, kind, offset)
            with self.subTest(kind=kind, offset=offset), self.assertRaises(ValueError):
                gbnl64_footer.read(bad)

    def test_bad_extents(self):
        for field, value in ((6, 999), (9, 0), (11, 20), (11, 0)):
            bad = bytearray(fixture())
            struct.pack_into('<I', bad, len(bad) - 64 + field * 4, value)
            with self.subTest(field=field), self.assertRaises(ValueError):
                gbnl64_footer.read(bad)

    def test_reference_requires_exact_string_start(self):
        for reference in (1, 2**63):
            bad = bytearray(fixture())
            struct.pack_into('<Q', bad, 8, reference)
            with self.subTest(reference=reference), self.assertRaises(ValueError):
                gbnl64_footer.read(bad)

    def test_pool_encoding_termination_and_padding(self):
        raw = fixture()
        parsed = gbnl64_footer.read(raw)
        bad_utf8 = bytearray(raw)
        bad_utf8[parsed['header'][11]] = 0xff
        with self.assertRaises(UnicodeDecodeError):
            gbnl64_footer.read(bad_utf8)
        no_terminator = bytearray(raw)
        no_terminator[parsed['header'][11]:-64] = b'A' * (len(raw) - 64 - parsed['header'][11])
        with self.assertRaises(ValueError):
            gbnl64_footer.read(no_terminator)
        nonzero_padding = bytearray(raw)
        self.assertLess(parsed['pool_end'], parsed['footer'])
        nonzero_padding[parsed['pool_end']] = 1
        with self.assertRaises(ValueError):
            gbnl64_footer.read(nonzero_padding)


if __name__ == '__main__':
    unittest.main(verbosity=2)
