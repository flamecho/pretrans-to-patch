raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter, defaultdict
import json, re
from project import *
strings = json.loads((WORK / 'managed_ldstr.json').read_text('utf-8'))
japanese = [r for r in strings if re.search('[ぁ-ヿ一-鿿]', r['operand'] or '')]
counts = Counter((r['type'] + '::' + r['method'] for r in japanese))
print('Japanese references', len(japanese), 'unique', len({r['operand'] for r in japanese}), flush=True)
for key, count in counts.most_common(35):
    print(count, key, flush=True)
save(WORK / 'managed_japanese_strings.json', japanese)
for word in ('チヒ', 'ちひ', '辞書001', 'このまま', 'セーブ', 'Font', 'フォント'):
    matches = [r for r in strings if word in (r['operand'] or '')]
    print(word, len(matches), json.dumps(matches[:3], ensure_ascii=False), flush=True)
print('Object loader call references:', flush=True)
types = json.loads((WORK / 'managed_full/Assembly-CSharp.dll.json').read_text('utf-8-sig'))
for typ in types:
    if any((word in typ['type'] for word in ('ObjectLoader', 'TextLoader', 'LayoutObject', 'Controls.Text', 'IO.FileLoader'))):
        print(typ['type'], [m['name'] for m in typ['methods']], flush=True)
