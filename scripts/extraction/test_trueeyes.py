import unittest
from export_trueeyes import library, project


class TrueEyes(unittest.TestCase):
    def test_reader(self):
        reader = library()['Reader'](b'\x03abc')
        self.assertEqual(reader.string(), 'abc')
        reader.finish()

    def test_pages(self):
        raw = '\\h[000]\r\n「あ」\r\n\r\n\\iい\r\n　\\r[よみ]字'
        command = dict(op=29, attrs=[dict(t=3, v=raw)])
        self.assertEqual(project('map/Map_010.sgr', 828, command),
                         ('message', [(1, 'アトリ「あ」'), (2, 'い字')]))

    def test_choice_identity(self):
        command = dict(op=30, offset=2113, attrs=[dict(t=1, v=1), dict(t=3, v='進む')])
        self.assertEqual(project('map/Map_013.sgr', 872, command)[1], [(1, '進む')])
        self.assertEqual(project('map/Map_012.sgr', 872, command)[1], [])

    def test_caption(self):
        command = dict(op=44, attrs=[dict(t=3, v='声\r\n声')])
        self.assertEqual(project('map/Map_032.sgr', 1492, command)[1], [(1, '声声')])
        self.assertEqual(project('map/Map_022.sgr', 1117, command)[1], [])
