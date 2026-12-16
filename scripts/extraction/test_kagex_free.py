import unittest
from kagex_free import project


class FreeMode(unittest.TestCase):
    def test_alias_and_branch(self):
        lines = ['【甲/友】', '前[名][名]', '[font size=15]後', '@次 target=*end',
                 '*other', '【乙/　】', ';note', '文', '', '[選択追加 text="北"]', '[select]']
        rows = list(project(lines, {'名': '空'}))
        self.assertEqual([(row['boundary'], row['text']) for row in rows],
                         [('branch', '友前空空後'), ('blank', '文'), ('seladd', '北')])

    def test_unknown_wait(self):
        for tag in ['[l]', '@p', '文[unknown]', '[linemode mode=page]']:
            with self.assertRaises(ValueError):
                list(project([tag], {}))


if __name__ == '__main__':
    unittest.main()
