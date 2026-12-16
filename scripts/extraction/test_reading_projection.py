import unittest

from dual_reading import interleave
from reading_projection import has_complete_wrapper, project_utterance


class ReadingProjectionTests(unittest.TestCase):
    def test_native_wrappers_are_preserved(self):
        for text in ('「本文」', '『本文』', '（心の声）', '(心の声)', '｢本文｣', '「『引用』の話」'):
            with self.subTest(text=text):
                result = project_utterance(
                    [text], kind='dialogue', name='話者', add_dialogue_quotes=True,
                )
                self.assertEqual(result['segments'], ['話者' + text])
                self.assertFalse(result['transform']['added_dialogue_quotes'])

    def test_initial_citation_is_not_an_outer_wrapper(self):
        for text in ('『引用』の話。', '「引用」って言った。', '「前半」「後半」'):
            with self.subTest(text=text):
                self.assertFalse(has_complete_wrapper(text))
                result = project_utterance(
                    [text], kind='dialogue', name='話者', add_dialogue_quotes=True,
                )
                self.assertEqual(result['merged'], '話者「' + text + '」')

    def test_name_and_quotes_only_at_utterance_edges(self):
        parts = ['前半', '中間', '後半']
        result = project_utterance(parts, kind='dialogue', name='話 者', add_dialogue_quotes=True)
        self.assertEqual(result['segments'], ['話 者「前半', '中間', '後半」'])
        self.assertEqual(result['merged'], '話 者「前半中間後半」')
        self.assertEqual(parts, ['前半', '中間', '後半'])

    def test_native_wrapper_can_span_clicks(self):
        result = project_utterance(
            ['『前半', '後半』'], kind='dialogue', name='話者', add_dialogue_quotes=True,
        )
        self.assertEqual(result['segments'], ['話者『前半', '後半』'])

    def test_unapproved_quotes_are_never_added(self):
        result = project_utterance(['前半', '後半'], kind='dialogue', name='話者')
        self.assertEqual(result['segments'], ['話者前半', '後半'])

    def test_thought_narration_and_choice_are_not_dialogue(self):
        for kind, name in (('thought', '話者'), ('narration', ''), ('choice', '')):
            with self.subTest(kind=kind):
                result = project_utterance(
                    ['原文'], kind=kind, name=name, add_dialogue_quotes=True,
                )
                self.assertEqual(result['segments'], [name + '原文'])

    def test_source_whitespace_is_preserved(self):
        result = project_utterance(['　前半 ', ' 後半　'], kind='narration')
        self.assertEqual(result['segments'], ['　前半 ', ' 後半　'])

    def test_dual_projections_keep_click_identity(self):
        result = project_utterance(
            ['『引用』の', '続き。'], kind='dialogue', name='話者', add_dialogue_quotes=True,
        )
        lines, layout = interleave([result['segments'], ['選択肢']])
        self.assertEqual(lines, [
            '話者「『引用』の', '続き。」', '話者「『引用』の続き。」', '選択肢',
        ])
        self.assertEqual(layout, {'pages': [{'segments': [1, 2], 'merged': 3}]})

    def test_invalid_inputs_are_rejected(self):
        for parts in ([], [''], ['　'], ['改\n行'], ['復\r帰'], [None]):
            with self.subTest(parts=parts):
                with self.assertRaises(ValueError):
                    project_utterance(parts, kind='dialogue')
        with self.assertRaises(TypeError):
            project_utterance('本文', kind='dialogue')
        with self.assertRaises(ValueError):
            project_utterance(['本文'], kind='unknown')
        for kind in ('narration', 'choice'):
            with self.assertRaises(ValueError):
                project_utterance(['本文'], kind=kind, name='話者')
        with self.assertRaises(TypeError):
            project_utterance(['本文'], kind='dialogue', add_dialogue_quotes='yes')
        for name in ('　', '改\n行', None):
            with self.assertRaises(ValueError):
                project_utterance(['本文'], kind='dialogue', name=name)


if __name__ == '__main__':
    unittest.main()
