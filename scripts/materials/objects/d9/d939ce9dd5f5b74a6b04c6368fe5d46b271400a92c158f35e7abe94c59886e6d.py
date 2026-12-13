"""Synthetic behavior checks for Taskforce2 text tokens, not game payloads."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import unittest
from _lib.taskforce_text import parse, reading_text

class TaskforceTextTests(unittest.TestCase):

    def test_soft_lines_and_two_controls_do_not_create_extra_messages(self):
        data = '@background\r\n○案内人,v001\r\n「一行目。＠\r\n\u3000二行目。」＠\r\n\r\n地の文。＠\r\n'.encode('cp932')
        ledger, records = parse(data, name_mark='○', commands=[])
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0].voice_key, 'v001')
        self.assertEqual(records[0].line_start, 2)
        self.assertEqual(reading_text(records[0], remove_control='＠'), '案内人「一行目。\u3000二行目。」')
        self.assertEqual(sum((len(x.raw) for x in ledger)), len(data))
        span = records[0]
        self.assertEqual(data[span.offset:span.offset + span.length].decode('cp932'), '○案内人,v001\r\n「一行目。＠\r\n\u3000二行目。」＠\r\n')

    def test_comment_and_command_prefix_does_not_become_body(self):
        data = '// prefix\nWAIT 30\nvalue=2\n ○別名\n（心の声）\t\n\n'.encode('cp932')
        lines, records = parse(data, name_mark='○', commands=['wait'])
        self.assertEqual([x.role for x in lines], ['comment', 'command', 'assignment', 'speaker', 'body', 'blank'])
        self.assertEqual(reading_text(records[0], aliases=_ptp_config.value('text_mapping_9ff064cd74'), remove_control='＠'), '表示名（心の声）\t')

    def test_reject_unproved_command_and_mid_token_statement(self):
        for data in [b'Unknown 1\n', '地の文。\nWAIT 1\n'.encode('cp932'), '○人物\n\n'.encode('cp932'), b'\x81\x00']:
            with self.assertRaises((ValueError, UnicodeDecodeError)):
                parse(data, name_mark='○', commands=['wait'])
if __name__ == '__main__':
    unittest.main()
