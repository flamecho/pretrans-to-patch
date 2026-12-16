import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dual_reading import interleave
from lm_event_segments import segments
from reading_projection import project_utterance


class LiveMakerEventSegmentsTests(unittest.TestCase):
    def test_empty_waits_do_not_emit_rows_and_empty_pages_advance_identity(self):
        events = [
            ['PAUSE', ''], ['Char', '甲'], ['PAUSE', ''], ['PAUSE', ''],
            ['Char', '乙'], ['PAUSE', ''], ['PG', ''], ['PG', ''],
            ['Char', '丙'], ['PG', ''], ['MESEND', ''],
        ]
        rows = list(segments(events, {}))
        self.assertEqual(
            [(row['text'], row['page'], row['boundary']) for row in rows],
            [('甲', 1, 'PAUSE'), ('乙', 1, 'PAUSE'), ('丙', 3, 'PG')],
        )
        self.assertEqual([row['end'] for row in rows], [2, 5, 9])

    def test_layout_audio_and_timed_waits_do_not_split_text(self):
        events = [
            ['LINE', ''], ['LINE', ''], ['Char', '前'],
            ['LINE', ''], ['WAIT', '500 CLICK SKIP'],
            ['PAUSEMEDIA', ''], ['Char', '後'], ['PG', ''],
        ]
        rows = list(segments(events, {}))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['text'], '前後')
        self.assertEqual(rows[0]['page'], 1)

    def test_default_variable_name_edges_and_dual_projections(self):
        events = [
            ['Var', 'player'], ['Char', 'へ。'], ['PAUSE', ''],
            ['Char', '続き。'], ['PG', ''], ['MESEND', ''],
        ]
        rows = list(segments(events, {'player': '既定名'}))
        projection = project_utterance(
            [row['text'] for row in rows],
            kind='dialogue', name='話者', add_dialogue_quotes=True,
        )
        self.assertEqual(projection['segments'], ['話者「既定名へ。', '続き。」'])
        lines, layout = interleave([projection['segments'], ['別頁']])
        self.assertEqual(lines, [
            '話者「既定名へ。', '続き。」', '話者「既定名へ。続き。」', '別頁',
        ])
        self.assertEqual(layout, {'pages': [{'segments': [1, 2], 'merged': 3}]})
        merged_positions = {
            page['merged'] for page in layout['pages']
        }
        segment_positions = {
            position for page in layout['pages'] for position in page['segments']
        }
        self.assertEqual(
            [line for position, line in enumerate(lines, 1)
             if position not in merged_positions],
            projection['segments'] + ['別頁'],
        )
        self.assertEqual(
            [line for position, line in enumerate(lines, 1)
             if position not in segment_positions],
            [projection['merged'], '別頁'],
        )

    def test_unresolved_events_variables_and_tail_are_rejected(self):
        with self.assertRaises(ValueError):
            list(segments([['UNKNOWN', '']], {}))
        with self.assertRaises(KeyError):
            list(segments([['Var', 'missing'], ['PG', '']], {}))
        with self.assertRaises(ValueError):
            list(segments([['Char', '未結算']], {}))


if __name__ == '__main__':
    unittest.main()
