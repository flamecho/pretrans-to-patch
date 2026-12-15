import io
import itertools
import struct
import unittest

from afs_vmc import afs_directory, pk_entries
from baranoki_vmc import PATTERN, SUBMIT, display


class ArchiveTests(unittest.TestCase):
    def test_truncated_cp932_name_keeps_index(self):
        name = b'a' * 31 + b'\x82'
        directory = struct.pack('<4s5I', b'AFS\0', 1, 24, 4, 28, 48)
        data = directory + b'data' + name + bytes(16)
        self.assertEqual(list(afs_directory(io.BytesIO(data), 0, len(data))), [(0, name, 24, 4)])

    def test_last_member_is_read_once(self):
        first = struct.pack('<3I', 20, 3, 3) + b'one\0abc\0'
        last = struct.pack('<3I', 0, 4, 4) + b'two\0defg'
        entries = itertools.islice(pk_entries(first + last), 3)
        self.assertEqual(list(entries), [('one', 0, b'abc'), ('two', 20, b'defg')])

    def test_reject_invalid_stride_and_padding(self):
        for stride, tail in [(4, b'\0'), (24, b'\0'), (0, b'!'), (20, b'\0')]:
            with self.subTest(stride=stride, tail=tail), self.assertRaises(ValueError):
                list(itertools.islice(pk_entries(struct.pack('<3I', stride, 3, 3) + b'one\0abc' + tail), 2))


class MessageTests(unittest.TestCase):
    def test_named_continuations(self):
        for indent in ('', ' ', '　'):
            with self.subTest(indent=indent):
                raw = f'甲\r\n「朝の\r\n{indent}光」\r\n'.encode('cp932')
                self.assertEqual(display(raw), ('甲', '甲「朝の光」'))

    def test_blank_speaker_and_alignment(self):
        raw = '　\r\n　　宛名\r\n　　　署名\r\n'.encode('cp932')
        self.assertEqual(display(raw), ('', '　　宛名　　　署名'))

    def test_two_submissions_sharing_a_pointer(self):
        stream = b''.join(struct.pack('<16I', 3, 18, 0, 3, number, 0, 3, 42, 2, 18, 3, *SUBMIT)
                          for number in (9, 3))
        hits = [(match.start(), int.from_bytes(match[1], 'little')) for match in PATTERN.finditer(stream)]
        self.assertEqual(hits, [(0, 9), (64, 3)])
        self.assertEqual(len(list(PATTERN.finditer(stream[:-4]))), 1)
