"""Synthetic coverage and rejection tests for the current NNN dialect."""
from pathlib import Path
import struct
import tempfile
import unittest
from reader import read

def fixture():
    data = bytearray(128)

    def words(*values):
        data.extend(struct.pack('<' + 'I' * len(values), *values))
    words(6, 1717960710, 572653569, 0, 1, 0)
    words(3, 1717960706, 1431699463)
    words(5, 1717960705, 1431633922, 1145307139, 32)
    labelbase = len(data) // 4 - 1
    words(6, 1717960705, 1431633922, 1145307139, 0, 1)

    def pool(values, signature):
        begin = len(data)
        words(0, 1717960705, 1431633922, signature)
        base = len(data) // 4
        words(*[0] * len(values))
        for i, text in enumerate(values):
            struct.pack_into('<I', data, (base + i) * 4, len(data) // 4)
            data.extend(text.encode('cp932') + b'\x00')
            data.extend(b'\x9a' * (-len(data) % 4))
        struct.pack_into('<I', data, begin, (len(data) - begin) // 4)
        return base
    message = pool(['\u3000本文\r\n\u3000次行'], 1145307138)
    misc = pool(['選ぶ', '戻る'], 1145307137)
    words(5, 1717960705, 1431633922, 1145307141, 1)
    struct.pack_into('<12I', data, 0, 32, 1717960705, 1431633921, 0, 1, message, 2, misc, 1, labelbase, 1, 0)
    data[48:64] = b'SPTHEADER0     \x00'
    return data

class ReaderTests(unittest.TestCase):

    def parse(self, data):
        with tempfile.TemporaryDirectory(prefix='nnn32_test_') as directory:
            path = Path(directory) / 'synthetic.spt'
            path.write_bytes(bytes((v ^ 255 for v in data)))
            return read(path)

    def test_unterminated_prose_and_typed_auxiliary_partition(self):
        data = fixture()
        parsed = self.parse(data)
        self.assertEqual(parsed['messages'][0]['text'], '\u3000本文\r\n\u3000次行')
        self.assertEqual(sum((x['length'] for x in parsed['regions'])), len(data))
        self.assertEqual([v['values'] for v in parsed['auxiliary_tables']], [[0, 1], [1]])
        self.assertNotIn('\x9a', parsed['messages'][0]['text'])

    def test_reject_overlapping_string(self):
        data = fixture()
        base = struct.unpack_from('<I', data, 28)[0]
        struct.pack_into('<I', data, (base + 1) * 4, struct.unpack_from('<I', data, base * 4)[0])
        with self.assertRaises(AssertionError):
            self.parse(data)

    def test_reject_header_command_overrun_and_unknown_gap(self):
        for offset, value in [(0, 16), (128, 65536), (184 + 12, 1145307289)]:
            data = fixture()
            struct.pack_into('<I', data, offset, value)
            with self.assertRaises(AssertionError):
                self.parse(data)
if __name__ == '__main__':
    unittest.main(verbosity=2)
