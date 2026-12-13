"""Finish the source-preserving reading projection and audit every output row.

No game code is executed. Existing derivatives are archived before replacement.
Run after extract_luckydog_badegg.py; native_records.json remains unchanged.
"""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
WORK = Path(__file__).resolve().parent
BASE = WORK.parent
REPORT = BASE / '解析报告' / '[JP]Luckydog1+badegg_提取记录_20261211'
TXT = BASE / '提取结果' / '[JP]Luckydog1+badegg.txt'
PROJECTION = 'luckydog-badegg-reading/1.1-callsite'

def load(name):
    return json.loads((REPORT / name).read_text(encoding='utf-8'))

def packed(value):
    return (json.dumps(value, ensure_ascii=False, separators=(',', ':')) + '\n').encode('utf-8')

def new(path, data):
    if path.exists():
        assert path.read_bytes() == data, f'Existing evidence differs: {path}'
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

def replace_derived(path, data):
    if path.read_bytes() == data:
        return
    archive = REPORT / '20261211_调整调用顺序前' / path.name
    new(archive, path.read_bytes())
    path.write_bytes(data)

def main():
    native = load('native_records.json')
    coverage = load('source_coverage.json')
    initial_map = REPORT / '20261211_调整调用顺序前' / 'reading_map.json'
    old_map = json.loads(initial_map.read_text(encoding='utf-8')) if initial_map.exists() else load('reading_map.json')
    raw = (REPORT / '源字段' / 'scriptDatas.bin').read_bytes()
    points = load('源字段/scriptPoints.bin')
    source_lines = {}
    for scene, (start, end) in points.items():
        at = start
        for number, part in enumerate(raw[start:end].split(b'\n'), 1):
            source_lines[scene, number] = (at, part.decode('utf-8', 'strict'))
            at += len(part) + 1
    records = native['records']
    by_id = {record['id']: record for record in records}
    assert len(by_id) == len(records) == 55802
    notes = {(x['scene'], x['line'], x['key']): x for x in load('note_macro_resolutions.json')}
    events = defaultdict(list)
    for rec in records:
        if rec['kind'] != 'name':
            events[rec['scene']].append((rec['offset'], 0, 'record', rec))
    for cmd in coverage['native_commands']:
        if cmd['command'] in ('call', 'select', 'selectlabel', 'endselect'):
            events[cmd['scene']].append((cmd['offset'], 1, 'command', cmd))
    for seq in events.values():
        seq.sort(key=lambda x: x[:2])
    rows = []
    visited = set()
    seen_records = set()
    traversal = []

    def walk(scene, parent=None, call_offset=None, mode='root'):
        if scene in visited:
            return
        assert scene in points
        visited.add(scene)
        traversal.append({'scene': scene, 'parent': parent, 'call_offset': call_offset, 'mode': mode, 'next_output_line': len(rows) + 1})
        selects = []
        for _, _, typ, value in events[scene]:
            if typ == 'record':
                rec = value
                assert rec['id'] not in seen_records
                seen_records.add(rec['id'])
                variants = rec.get('display_variants', [rec['display_text']])
                for variant, text in enumerate(variants):
                    row = {'line': len(rows) + 1, 'id': f"reading:{rec['id']}:{variant}", 'kind': rec['kind'], 'text': text, 'record_ids': [rec['id']], 'scene': scene, 'display_variant': variant, 'source_offset': rec['offset'], 'source_end': rec['end'], 'page_id': rec['page_id'], 'click_id': rec['click_id']}
                    if rec.get('speaker_record_id'):
                        row['speaker_record_id'] = rec['speaker_record_id']
                    rows.append(row)
            else:
                cmd, args = (value['command'], value['args'])
                if cmd == 'call':
                    walk(args['id'], scene, value['offset'], 'inline' if args.get('clearAfter', True) is False else 'runtime_call')
                elif cmd == 'select':
                    selects.append([])
                elif cmd == 'selectlabel':
                    assert selects
                    if args.get('call'):
                        selects[-1].append((args['call'], value['offset']))
                elif cmd == 'endselect':
                    for target, offset in selects.pop():
                        walk(target, scene, offset, 'selection_alternative')
        assert not selects
    for root in coverage['roots']:
        walk(root)
    assert visited == set(points)
    assert Counter(((r['id'], r['text']) for r in rows)) == Counter(((r['id'], r['text']) for r in old_map['rows']))
    old_position = {row['id']: row['line'] for row in old_map['rows']}
    moved = sum((old_position[row['id']] != row['line'] for row in rows))
    refs = Counter()
    names = Counter()
    kinds = Counter()
    for row in rows:
        assert len(row['record_ids']) == 1
        rec = by_id[row['record_ids'][0]]
        span = raw[rec['offset']:rec['end']]
        assert sha256(span).hexdigest() == rec['raw_sha256']
        text = span.decode('utf-8', 'strict')
        assert rec['scene'] == row['scene'] and row['source_offset'] == rec['offset'] and (row['source_end'] == rec['end'])
        if rec['kind'] in ('dialogue', 'narration'):
            chunks = text.splitlines(keepends=True)
            if rec['explicit_command']:
                first = chunks.pop(0).removesuffix('\n')
                assert first.startswith('@@message')
                args = json.loads(first[len('@@message'):])
            else:
                args = {}
            assert chunks and all((chunk.startswith('\t') for chunk in chunks))
            native_text = ''.join((chunk[1:].removesuffix('\n') + '\n' for chunk in chunks))
            assert native_text == rec['raw_text'] == rec['text']
            speaker = args.get('label', '')
            assert speaker == rec['speaker']
            expected = speaker + native_text.replace('\n', '')
            if speaker:
                nr = by_id[row['speaker_record_id']]
                assert nr['kind'] == 'name' and nr['text'] == speaker and (nr['scene'] == rec['scene'])
                assert nr['page_id'] == row['page_id'] == row['click_id']
                assert sha256(raw[nr['offset']:nr['end']]).hexdigest() == nr['raw_sha256']
                names[nr['id']] += 1
            else:
                assert 'speaker_record_id' not in row
        elif rec['kind'] == 'choice':
            assert text.startswith('@@selectlabel')
            args = json.loads(text[len('@@selectlabel'):])
            expected = args['label']
            assert expected == rec['raw_text']
        elif rec['kind'] == 'glossary':
            assert text.startswith('@@params')
            args = json.loads(text[len('@@params'):])
            key = rec['field_path'].removeprefix('params.parameter.')
            value = args['parameter'][key]
            assert value == rec['raw_text']
            note = notes[rec['scene'], rec['source_line'], key]
            if '${' in value:
                day, action = note['states'][row['display_variant']]
                expected = value.replace('${DayPrison}', day).replace('${ActionPrison}', action)
            else:
                expected = value
        else:
            raise AssertionError(rec['kind'])
        assert expected == rec['display_variants'][row['display_variant']] if 'display_variants' in rec else expected == rec['display_text']
        assert expected == row['text'] and (not any((c in expected for c in '\n\r\x00')))
        refs[rec['id']] += 1
        kinds[rec['kind']] += 1
    assert set(refs) == {x['id'] for x in records if x['kind'] != 'name'}
    assert set(names) == {x['id'] for x in records if x['kind'] == 'name'}
    assert all((n == 1 for n in names.values()))
    assert sorted(refs.values()).count(2) == 1 and max(refs.values()) == 2
    assert all((refs[x['id']] == len(x.get('display_variants', [x['display_text']])) for x in records if x['kind'] != 'name'))
    intervals = sorted(((x['offset'], x['end']) for key in ('source_lines', 'scene_headers_and_separators') for x in coverage[key] if x['end'] > x['offset']))
    cursor = 0
    for start, end in intervals:
        assert start == cursor
        cursor = end
    assert cursor == len(raw) == 10903535
    data = b'\xef\xbb\xbf' + ('\n'.join((row['text'] for row in rows)) + '\n').encode('utf-8')
    assert len(rows) == 36373 and len(data) == 4525459
    digest = sha256(data).hexdigest()
    result_map = {'encoding': 'utf-8-sig', 'newline': 'LF', 'layout': 'single', 'projection_id': PROJECTION, 'order': 'call-site traversal; select labels precede their alternative targets; each native field once', 'text_sha256': digest, 'rows': rows}
    replace_derived(TXT, data)
    replace_derived(REPORT / 'reading_map.json', packed(result_map))
    assert TXT.read_bytes() == data
    assert [x['text'] for x in load('reading_map.json')['rows']] == TXT.read_text(encoding='utf-8-sig').splitlines()
    metrics = load('metrics.json')
    metrics.update(output_sha256=digest, projection_id=PROJECTION, reading_order=result_map['order'])
    replace_derived(REPORT / 'metrics.json', (json.dumps(metrics, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    chars = Counter(''.join((row['text'] for row in rows)))

    def cjk(ch):
        n = ord(ch)
        return 12352 <= n <= 12543 or 13312 <= n <= 40959 or 12288 <= n <= 12351 or (65281 <= n <= 65376) or (65504 <= n <= 65518)
    special = {ch for ch in chars if not cjk(ch)}
    ledger = ['# 非日文字符台账；已核对源字段、原生名札及 NOTE；每行首字符生效。', '#@evidence: character_audit.json + reading_projection_validation.json；2026-12-11']
    audit = []
    for ch in sorted(special, key=ord):
        examples = [{'line': x['line'], 'scene': x['scene'], 'source_offset': x['source_offset'], 'record_ids': x['record_ids'], 'text': x['text']} for x in rows if ch in x['text']][:4]
        audit.append({'character': ch, 'codepoint': f'U+{ord(ch):04X}', 'count': chars[ch], 'examples': examples})
        ledger.append(f"{ch}\tU+{ord(ch):04X}\t{chars[ch]}\tTXT L{examples[0]['line']}；已按映射回源")
    assert len(audit) == 51
    replace_derived(REPORT / 'character_audit.json', (json.dumps(audit, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    new(BASE / '解析报告' / 'allow' / '[JP]Luckydog1+badegg.charset', ('\n'.join(ledger) + '\n').encode('utf-8'))
    validation = {'status': 'PASS', 'projection_id': PROJECTION, 'text_sha256': digest, 'text_bytes': len(data), 'rows_verified': len(rows), 'native_records': len(records), 'native_nonname_records_covered': len(refs), 'associated_name_records_covered': len(names), 'row_kinds': dict(kinds), 'source_bytes_partitioned': cursor, 'scenes_visited': len(visited), 'note_source_fields': len(notes), 'note_display_rows': kinds['glossary'], 'moved_line_count_from_initial_projection': moved, 'original_and_revised_row_identity_text_multisets_equal': True, 'raw_span_and_source_field_reprojection': True, 'runtime_executed': False}
    new(REPORT / 'reading_projection_validation.json', (json.dumps(validation, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    new(REPORT / 'reading_traversal.json', packed(traversal))
    script_copy = REPORT / Path(__file__).name
    if script_copy.exists():
        replace_derived(script_copy, Path(__file__).read_bytes())
    else:
        new(script_copy, Path(__file__).read_bytes())
    print(json.dumps(validation, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
