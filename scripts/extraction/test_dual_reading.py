import unittest

from dual_reading import interleave


class DualReadingTests(unittest.TestCase):
    def test_name_and_quote_once_per_complete_page(self):
        groups = [['話者「前半', '後半」'], ['地の文'], ['進む'], ['戻る']]
        lines, layout = interleave(groups)
        self.assertEqual(lines, ['話者「前半', '後半」', '話者「前半後半」', '地の文', '進む', '戻る'])
        self.assertEqual(layout, {'pages': [{'segments': [1, 2], 'merged': 3}]})
        merged_lines = {page['merged'] for page in layout['pages']}
        segment_lines = {index for page in layout['pages'] for index in page['segments']}
        clicks = [text for index, text in enumerate(lines, 1) if index not in merged_lines]
        complete = [text for index, text in enumerate(lines, 1) if index not in segment_lines]
        self.assertEqual(clicks, ['話者「前半', '後半」', '地の文', '進む', '戻る'])
        self.assertEqual(complete, ['話者「前半後半」', '地の文', '進む', '戻る'])
        self.assertEqual(groups, [['話者「前半', '後半」'], ['地の文'], ['進む'], ['戻る']])

    def test_distinct_pages_keep_identical_words(self):
        lines, layout = interleave([['同じ', '言葉'], ['同じ', '言葉'], ['同じ']])
        self.assertEqual(lines, ['同じ', '言葉', '同じ言葉', '同じ', '言葉', '同じ言葉', '同じ'])
        self.assertEqual(layout['pages'], [
            {'segments': [1, 2], 'merged': 3},
            {'segments': [4, 5], 'merged': 6},
        ])

    def test_single_pages_and_choices_do_not_add_merged_rows(self):
        self.assertEqual(interleave([['本文'], ['選択甲'], ['選択乙']]),
                         (['本文', '選択甲', '選択乙'], {'pages': []}))

    def test_invalid_groups_are_rejected(self):
        for group in ([], [''], ['　'], ['改\n行'], ['復\r帰']):
            with self.subTest(group=group):
                with self.assertRaises(ValueError):
                    interleave([group])
        with self.assertRaises(TypeError):
            interleave(['一行をグループとして誤指定'])


if __name__ == '__main__':
    unittest.main()
