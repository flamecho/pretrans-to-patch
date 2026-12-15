"""Run in-memory checks for the PS2 reader without any game or delivery files."""
from struct import pack, pack_into
import unittest
from unittest.mock import patch

import disc
import export
import verify


def sample_block():
    block = bytearray(40) + b'CODE_START_\0'
    for opcode, value in [(334, ''), (296, ''), (282, '例'), (280, '「あ'), (280, 'い」'), (281, ''), (275, '１．例')]:
        if not value:
            block.extend(pack('<4I', 0, opcode, 0, 16))
            continue
        encoded = value.encode('cp932') + b'\0'
        encoded += bytes(-len(encoded) % 4)
        count = 1 if opcode == 280 else 2
        header = 16 + count * 12
        pointer = len(block) + header
        block.extend(pack('<4I', 0, opcode, count, header + 16 + len(encoded)))
        block.extend(pack('<3I', pointer, 0, 0) + bytes(12 * (count - 1)))
        block.extend(pack('<4I', 0, len(encoded) // 4, 1, len(encoded)) + encoded)
    block.extend(b'EXPORT_DATA\0')
    pack_into('<2I', block, 32, len(block), 1)
    block.extend(pack('<I32sI', 0, b'entry', 52))
    return block


class SyntheticReader(unittest.TestCase):
    def test_disc_endianness(self):
        self.assertEqual(disc.both(pack('<I', 77) + pack('>I', 77), 0), (77, 77))
        with self.assertRaises(ValueError):
            disc.both(pack('<I', 77) + pack('>I', 78), 0)

    def test_fields_and_boundaries(self):
        block = sample_block()
        info = {}
        rows = export.instructions(block, info)
        self.assertEqual([row['op'] for row in rows], [334, 296, 282, 280, 280, 281, 275])
        self.assertEqual(info['exports'], [[0, 'entry', 52]])
        fields = [verify.text_field(block, row['offset'], row['op'], len(row['args']), row['size'])
                  for row in rows if 'raw' in row]
        self.assertEqual(fields, ['例', '「あ', 'い」', '１．例'])
        self.assertEqual([row['raw'] for row in rows if 'raw' in row], fields)

    def test_bad_padding_and_export(self):
        block = sample_block()
        record = export.instructions(block, {})[2]
        block[record['data_offset'] + record['capacity'] - 1] = 7
        with self.assertRaises(ValueError):
            export.instructions(block, {})
        with self.assertRaises(ValueError):
            verify.text_field(block, record['offset'], 282, 2, record['size'])
        block = sample_block()
        pack_into('<I', block, len(block) - 4, 53)
        with self.assertRaises(ValueError):
            export.instructions(block, {})

    def test_reject_wrong_edition_totals(self):
        with patch.object(export, 'members', return_value=[(101, sample_block(), {})]):
            with self.assertRaisesRegex(ValueError, 'Counter'):
                export.extract(None)


if __name__ == '__main__':
    unittest.main()
