"""Reopen source fields and audit final reading rows independently of display_text."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
W = Path(__file__).resolve().parent
R = W.parent / '解析报告' / '[JP]ジャンのためなら世界を壊す_提取记录_20261211'
TXT = W.parent / '提取结果' / '[JP]ジャンのためなら世界を壊す.txt'

def main():
    native = json.loads((R / 'native_records.json').read_text(encoding='utf-8'))
    reading = json.loads((R / 'reading_map.json').read_text(encoding='utf-8'))
    coverage = json.loads((R / 'source_coverage.json').read_text(encoding='utf-8'))
    by_id = {x['id']: x for x in native['records']}
    raw = {name: (R / '源字段' / name).read_bytes() for name in native['source_members']}
    config = json.loads((R / '源字段' / 'system_config.json').read_bytes())
    labels = {v['id']: v['label'] for v in config['textLayer']}
    data = TXT.read_bytes()
    assert data.startswith(b'\xef\xbb\xbf') and b'\r' not in data
    lines = data.decode('utf-8-sig', 'strict').splitlines()
    assert len(lines) == len(reading['rows']) == 4048
    refs = Counter()
    names = Counter()
    for i, (line, row) in enumerate(zip(lines, reading['rows']), 1):
        assert i == row['line'] and row['text'] == line and line.strip()
        assert len(row['record_ids']) == 1
        rec = by_id[row['record_ids'][0]]
        member = raw[rec['source_member']]
        span = member[rec['offset']:rec['end']]
        assert sha256(span).hexdigest() == rec['raw_sha256']
        pieces = span.decode('utf-8', 'strict').splitlines(keepends=True)
        if rec['explicit_command']:
            command = pieces.pop(0).removesuffix('\n')
            assert command.startswith('@@message')
            args = json.loads(command[len('@@message'):])
        else:
            args = {}
        assert pieces and all((x.startswith('\t') for x in pieces))
        body = ''.join((x[1:].removesuffix('\n') + '\n' for x in pieces))
        assert body == rec['raw_text'] == rec['text']
        target = args.get('target', config['textLayer'][0]['id'])
        label = args.get('label', '')
        geometry = labels[target]
        visible = bool(label) and geometry['width'] > 0 and (geometry['height'] > 0) and (geometry['fontSize'] > 0)
        assert visible == rec['name_visible'] == row['name_visible']
        assert row['window'] == rec['window'] == target
        projected = (label if visible else '') + body.replace('\n', '')
        assert line == projected and '${' not in line
        assert rec['page_id'] == rec['click_id'] == row['page_id'] == row['click_id']
        if label:
            name = by_id[row['speaker_record_id']]
            assert name['text'] == label and name['visible'] == visible
            assert name['page_id'] == rec['page_id'] and name['scene'] == rec['scene']
            assert sha256(member[name['offset']:name['end']]).hexdigest() == name['raw_sha256']
            names[name['id']] += 1
        else:
            assert row['speaker_record_id'] is None
        refs[rec['id']] += 1
    assert set(refs) == {x['id'] for x in native['records'] if x['kind'] != 'name'}
    assert set(names) == {x['id'] for x in native['records'] if x['kind'] == 'name'}
    assert all((v == 1 for v in [*refs.values(), *names.values()]))
    for member, blob in raw.items():
        at = 0
        for x in sorted((x for x in coverage['source_lines'] if x['member'] == member), key=lambda x: x['offset']):
            assert x['offset'] == at
            assert blob[x['offset']:x['end']].decode('utf-8').removesuffix('\n') == x['text']
            at = x['end']
        assert at == len(blob)
    counter = Counter(''.join(lines))

    def cjk(ch):
        n = ord(ch)
        return 12352 <= n <= 12543 or 13312 <= n <= 40959 or 12288 <= n <= 12351 or (65281 <= n <= 65376) or (65504 <= n <= 65518)
    chars = []
    for ch in sorted((c for c in counter if not cjk(c)), key=ord):
        examples = [dict(line=x['line'], text=x['text'], scene=x['scene'], source_member=x['source_member'], source_offset=x['source_offset'], record_ids=x['record_ids']) for x in reading['rows'] if ch in x['text']][:4]
        chars.append({'character': ch, 'codepoint': f'U+{ord(ch):04X}', 'count': counter[ch], 'examples': examples})
    (R / 'character_audit.json').write_text(json.dumps(chars, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    ledger = ['# 非日文字符台账；已逐项查阅源文本及原始字段回查证据；2026-12-11', '#@evidence: character_audit.json / reading_source_validation.json']
    for item in chars:
        ledger.append(f"{item['character']}\t{item['codepoint']}\t{item['count']}\tTXT L{item['examples'][0]['line']}；原生正文，未改写")
    allow_dir = W.parent / '解析报告' / 'allow'
    allow_dir.mkdir(exist_ok=True)
    ledger_path = allow_dir / '[JP]ジャンのためなら世界を壊す.charset'
    ledger_data = ('\n'.join(ledger) + '\n').encode('utf-8')
    if ledger_path.exists():
        assert ledger_path.read_bytes() == ledger_data
    else:
        ledger_path.write_bytes(ledger_data)
    validation = {'status': 'PASS', 'parser_id': native['parser_id'], 'txt_sha256': sha256(data).hexdigest(), 'rows_verified': len(lines), 'source_members_reopened': len(raw), 'source_bytes_partitioned': sum(map(len, raw.values())), 'message_records_covered_once': len(refs), 'stored_name_records_associated_once': len(names), 'visible_name_rows': sum((x['name_visible'] for x in reading['rows'])), 'hidden_name_rows_preserved_in_records': sum((bool(x['speaker_record_id']) and (not x['name_visible']) for x in reading['rows'])), 'character_ledger_count': len(chars), 'raw_field_reprojection': True, 'runtime_executed': False}
    (R / 'reading_source_validation.json').write_text(json.dumps(validation, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(validation, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
