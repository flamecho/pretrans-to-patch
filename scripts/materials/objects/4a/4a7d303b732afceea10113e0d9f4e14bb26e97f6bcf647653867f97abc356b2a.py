"""Run the original lexer/tree/message consumer with captured draw submissions."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from hyakki_intake import REPORT, save_json
from hyakki_native_cpu import NativeCPU

def main():
    source = '[message window="heroine"]\r\n甲[br]乙\r\n丙[f size="150"]丁[/f]戊\r\n[/message]\r\n'.encode('cp932')
    cpu = NativeCPU()
    parsed = cpu.parse(source)
    calls = cpu.collect_message_calls()
    joined = ''.join((row['text_cp932'] for row in calls))
    assert joined == '甲乙\n丙丁戊', (calls, joined)
    assert [row['size_selector'] for row in calls] == [1, 1, 2, 1], calls
    result = {'parser_counters': parsed['counters'], 'calls': calls, 'joined': joined, 'native_functions_executed': ['0x21C24 KS lexer/tree', '0x35580 MESSAGE display consumer'], 'captured_boundary': '0x47894 text submission; GPU/draw not executed', 'br_command_ignored': True, 'physical_newline_preserved': True, 'font_selectors': {'1': 14, '2': 21, '3': 28}, 'runtime_tested': False}
    save_json(REPORT / 'native_message_consumer_cpu_proof.json', result)
    print(result)
if __name__ == '__main__':
    main()
