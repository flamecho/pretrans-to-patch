"""Run with python -B test_director_xmed.py. Fixtures are synthetic and in memory."""
import struct
import unittest

from director_xmed_runs import cast_text
from director_score_v13 import channel_spans
from dual_reading import interleave


def text_run(payload, logical):
    field = b'\0%X,' % len(payload) + payload + b'\x03'
    return b'\x030002%08X%08X' % (len(field), logical) + field


def synthetic_cast(body, parent=2):
    keys = bytes(8) + struct.pack('<III4s', 1, 3, 2, b'DEMX')
    chunks = [(b'*YEK', keys), (b'*SAC', struct.pack('>I', parent)),
              (b'tSAC', bytes(38) + b'\x04TEST'), (b'DEMX', body)]
    table = 32
    data = bytearray(table + 20 + len(chunks) * 12)
    struct.pack_into('<4sI4s', data, 0, b'XFIR', 0, b'39VM')
    struct.pack_into('<I', data, 24, table)
    struct.pack_into('<4sIHHII', data, table, b'pamm', 60, 12, 12, 4, 4)
    for index, (tag, payload) in enumerate(chunks):
        struct.pack_into('<4sII', data, table + 20 + index * 12, tag, len(payload), len(data))
        data.extend(struct.pack('<4sI', tag, len(payload)) + payload)
    struct.pack_into('<I', data, 4, len(data) - 8)
    return bytes(data)


def synthetic_score(changes):
    frames = bytearray()
    for offset, payload in changes:
        delta = struct.pack('>HH', len(payload), offset) + payload if payload else b''
        frames.extend(struct.pack('>H', 2 + len(delta)) + delta)
    return bytes(24) + struct.pack('>IIIHHHH', 20 + len(frames), 20, len(changes), 13, 48, 0, 2) + frames


class DirectorTests(unittest.TestCase):
    def test_score_inheritance_and_reappearance(self):
        offset = 6 * 48 + 4
        member = struct.pack('>HH', 1, 7)
        data = synthetic_score([(offset, member), (0, b''), (offset + 3, b'\x08'),
                                (offset, b'\0\x02'), (offset, bytes(4)), (offset, member)])
        self.assertEqual(channel_spans(data, 1), [(1, 2, 1, 7), (3, 3, 1, 8), (4, 4, 2, 8),
                                                  (5, 5, 0, 0), (6, 6, 1, 7)])
        self.assertEqual(channel_spans(data, 2), [(1, 6, 0, 0)])

    def test_score_bad_bounds(self):
        data = synthetic_score([(0, b'xy')])
        for invalid in (data[:-1], data[:44] + b'\0\x03' + data[46:], synthetic_score([(383, b'xy')])):
            with self.assertRaises(ValueError):
                channel_spans(invalid, 1)
        with self.assertRaises(ValueError):
            channel_spans(data, 3)

    def test_split_character_and_tail(self):
        text = '星『あ』\r@n\r｢声」'
        payload = text.encode('cp932')
        data = synthetic_cast(text_run(payload[:1], 0) + text_run(payload[1:], 1))
        (slot, name, child, runs, actual), = list(cast_text(data))
        self.assertEqual((slot, name, child, actual), (1, 'TEST', 3, text))
        self.assertEqual(len(runs), 2)
        self.assertEqual(b''.join(data[start:start+size] for start, size in runs), payload)

    def test_bad_offset_and_unlisted_member(self):
        with self.assertRaises(ValueError):
            list(cast_text(synthetic_cast(text_run(b'a', 0) + text_run(b'b', 2))))
        with self.assertRaises(ValueError):
            list(cast_text(synthetic_cast(text_run(b'a', 0), parent=0)))

    def test_original_marks_and_separate_waits(self):
        lines, layout = interleave([['星『空』'], ['｢月」'], ['｢月」'], ['【花', '風」']])
        self.assertEqual(lines, ['星『空』', '｢月」', '｢月」', '【花', '風」', '【花風」'])
        self.assertEqual(layout['pages'], [{'segments': [4, 5], 'merged': 6}])


if __name__ == '__main__':
    unittest.main()
