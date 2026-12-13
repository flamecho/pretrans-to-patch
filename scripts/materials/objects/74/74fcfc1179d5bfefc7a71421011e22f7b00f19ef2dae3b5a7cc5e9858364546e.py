"""Synthetic early-NNN source tests; no game execution or game payload."""
from pathlib import Path
import struct
import tempfile
import unittest
from reader import read

def fixture():
    data = bytearray(64)

    def words(*values):
        data.extend(struct.pack('<' + 'I' * len(values), *values))
    words(5, 1717960710, 572653569, 0, 1)
    words(7, 1717960710, 572653574, 2, 0, 1, 0)
    words(3, 1717960706, 1431699463)
    words(5, 1717960705, 1431633922, 1145307139, 16)
    labelbase = len(data) // 4 - 1

    def pool(values, sig):
        begin = len(data)
        words(0, 1717960705, 1431633922, sig)
        base = len(data) // 4
        words(*[0] * len(values))
        for i, value in enumerate(values):
            struct.pack_into('<I', data, (base + i) * 4, len(data) // 4)
            data.extend(value.encode('cp932') + b'\x00')
            data.extend(b'\x9a' * (-len(data) % 4))
        struct.pack_into('<I', data, begin, (len(data) - begin) // 4)
        return base
    messages = pool(['要\r\n「本文」'], 1145307138)
    misc = pool(['一人目の視点で読む', '二人目の視点で読む'], 1145307137)
    struct.pack_into('<12I', data, 0, 16, 1717960705, 1431633921, 0, 1, messages, 2, misc, 1, labelbase, 1, 0)
    data[48:64] = b'SPTHEADER0     \x00'
    return data

class EarlyReader(unittest.TestCase):

    def run_data(self, data):
        with tempfile.TemporaryDirectory(prefix='early_nnn_') as tmp:
            path = Path(tmp) / 'synthetic.spt'
            path.write_bytes(bytes((x ^ 255 for x in data)))
            return read(path)

    def test_unterminated_message_padding_and_exact_coverage(self):
        data = fixture()
        s = self.run_data(data)
        self.assertEqual(s['messages'][0]['text'], '要\r\n「本文」')
        self.assertEqual(len(s['commands']), 3)
        self.assertEqual(s['commands'][1]['words'][4:6], (0, 1))
        self.assertEqual(sum((r['length'] for r in s['regions'])), len(data))
        self.assertNotIn('\x9a', s['messages'][0]['text'])

    def test_reject_noncontiguous_or_overlapping_string_slot(self):
        data = fixture()
        base = struct.unpack_from('<I', data, 7 * 4)[0]
        struct.pack_into('<I', data, (base + 1) * 4, struct.unpack_from('<I', data, base * 4)[0])
        with self.assertRaises(AssertionError):
            self.run_data(data)

    def test_reject_wrong_header_and_truncated_command(self):
        for offset, value in [(0, 32), (64, 65536)]:
            data = fixture()
            struct.pack_into('<I', data, offset, value)
            with self.assertRaises(AssertionError):
                self.run_data(data)
if __name__ == '__main__':
    unittest.main(verbosity=2)
