from pathlib import Path
import sys
import json
import re
from collections import Counter
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK.parent / 'tools')]
from audit_yamiiro import pak, instructions
if __name__ == '__main__':
    rows = json.loads((WORK / 'text_audit/baseline_fields.json').read_text('utf-8'))
    messages = [r for r in rows if r['kind'] == 'message']
    print('OTHER CONTROLS', Counter((c for r in messages for c in re.findall('\\$[a-zA-Z]|\\$\\([^)]*\\)|\\$\\[|\\$\\]', r['text']))))
    print('ALL DOLLAR B', [r for r in messages if '$b' in r['text']])
    print('LONG ROWS', sorted(messages, key=lambda r: len(r['text']), reverse=True)[:5])
    raw = (WORK / 'resources/SCRIPT.PAK').read_bytes()
    directory = pak(raw)
    for name, (start, length) in zip(directory['names'], directory['entries']):
        if name.startswith('_'):
            continue
        data = raw[start:start + length]
        commands = list(instructions(data))
        for i, (pos, size, op, flag) in enumerate(commands):
            if (op, flag) == (36, 3):
                continue
            if name == 'main_sec1' and i < 38:
                print(name, i, hex(pos), hex(op), flag, data[pos:pos + min(size, 160)].hex())
    native = json.loads((WORK / 'text_audit/native_strings.json').read_text('utf-8'))
    print('NAME ENTRY', [r for r in native if '呼び名を入力' in r['source']])
