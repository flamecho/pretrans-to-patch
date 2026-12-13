raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import sys
import json
import struct
import re
from collections import Counter
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK.parent / 'tools')]
from a64_refs import refs
from native_supplements import SUPPLEMENTS
if __name__ == '__main__':
    rows = json.loads((WORK / 'text_audit/native_strings.json').read_text('utf-8'))
    for row in rows:
        if row['source'] in SUPPLEMENTS:
            target = SUPPLEMENTS[row['source']]
            if len(target.encode('utf-8')) > len(row['source'].encode('utf-8')):
                print('TOO LONG', row['source'], target)
    flat = (WORK / 'main.flat').read_bytes()
    nso = (WORK / 'main').read_bytes()
    start, length = struct.unpack_from('<II', nso, 36)
    xrefs = refs(flat, struct.unpack_from('<I', nso, 24)[0])
    by_target = {}
    for address, target in xrefs.items():
        by_target.setdefault(target, []).append(address)
    all_ascii = []
    cursor = start
    while cursor < start + length:
        end = flat.find(0, cursor, start + length)
        if end < 0:
            break
        try:
            value = flat[cursor:end].decode('ascii')
        except UnicodeDecodeError:
            value = ''
        targets = [(t, use) for t, use in by_target.items() if cursor <= t <= end]
        if value and len(value) < 140 and any((2490368 <= addr < 3145728 for _, uses in targets for addr in uses)):
            all_ascii.append({'offset': cursor, 'text': value, 'uses': targets})
        cursor = end + 1
    (WORK / 'text_audit/native_ascii_referenced.json').write_text(json.dumps(all_ascii, ensure_ascii=False, indent=2), encoding='utf-8')
    print('ASCII UI CANDIDATES')
    for r in all_ascii:
        print(f"{r['offset']:08x} {r['text']!r} {[(hex(t), [hex(x) for x in a]) for t, a in r['uses']]}")
    untranslated = []
    for i, row in enumerate(rows):
        if row['changed_by_baseline'] or row['source'] in SUPPLEMENTS:
            continue
        source = row['source']
        if source.startswith(('NSt3', 'ZN4')):
            category = 'C++ runtime type identity; not displayed text'
        elif source.startswith('PARTS/'):
            category = 'Internal texture lookup key; image text excluded'
        elif '\n' in source and any((x in source for x in ('GetVar', 'SetVar', 'Load', 'キャッシュ', 'Texture', 'フォントのテクスチャ', 'MoviePlayer', 'SCRVM', 'layer', 'スタック', 'インデックス', '定義', '==============', '未解放CG', 'ハッシュ'))):
            category = 'Diagnostic/log text; preserve native identifiers'
        elif '無限ループ' in source or re.match('(?:page%d |\\s*\\(行:%d)', source):
            category = 'Diagnostic display/log format'
        elif not re.search('[ぁ-ゖァ-ヺ一-龯]', source) or source in ('紫', '中', '弱', '透明', '不透明', '基本', '下', '黄', '橙', '・', '【人名】', '【地名】') or re.fullmatch('[\\d.]+秒', source):
            category = 'Already valid Simplified Chinese, numeral/unit, or native symbol'
        else:
            category = 'REVIEW_REQUIRED'
        untranslated.append({'offset': row['offset'], 'source': source, 'category': category})
        if category == 'REVIEW_REQUIRED':
            print('REVIEW', i, source)
    print('NATIVE CLASSIFICATION', dict(Counter((r['category'] for r in untranslated))))
    (WORK / 'text_audit/native_exclusions.json').write_text(json.dumps(untranslated, ensure_ascii=False, indent=2), encoding='utf-8')
