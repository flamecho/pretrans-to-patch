import io
import unittest

from export_gekka_sp import extent, project_message, read_image


class SpecialEdition(unittest.TestCase):
    def test_sector_boundary(self):
        header = b'\0'+b'\xff'*10+b'\0'*4+b'\1'
        raw = b''.join(header+bytes([value])*2048+bytes(288) for value in (1, 2))
        self.assertEqual(extent(io.BytesIO(raw), 0, 2049), b'\1'*2048+b'\2')

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            extent(io.BytesIO(bytes(2352)), 0, 1)
        with self.assertRaises(ValueError):
            extent(io.BytesIO(), 53692*2048, 1)
        with self.assertRaises(ValueError):
            read_image(io.BytesIO(b'wrong version'))

    def test_independent_messages(self):
        self.assertEqual(project_message('名\r', '「あ\r　い」\r　'), '名「あい」')
        self.assertEqual([project_message('', '…'*count) for count in (2, 4, 6)],
                         ['……', '…………', '………………'])
