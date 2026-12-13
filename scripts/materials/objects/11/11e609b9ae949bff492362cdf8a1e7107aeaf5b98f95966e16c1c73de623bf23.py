"""Freeze Chinese wording separately from exact native control templates."""
import _ptp_source_config_06afedc74d as _ptp_config
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'adapters'), _ptp_config.value('input_3484362bde')]
from audit_sorayume import sora, archive
TOKENS = re.compile('@GameFirst|@u[0-9A-Fa-f]{6}|@[r0y]|\\\\c|%s')
SOURCE_TOKENS = re.compile('@GameFirst|@u[0-9A-Fa-f]{6}|@[r0y]|\\\\[nc]|%s')
NAME_VARIANTS = {'1802': ['守永'], '0c02': ['皋月', '皐月'], '7c04': ['皋']}
PRONOUN_FIXES = _ptp_config.value('pronoun_fixes_5f2cbb54fd')
NICK = re.compile('小小幸|小幸|小皋|小皐|小咲|小铃|咲酱|铃酱')
INGREDIENTS = _ptp_config.value('ingredients_2510f285e7')
EMPHASIS = _ptp_config.value('emphasis_4daf1de7fa')
WAIT_ANCHORS = _ptp_config.value('wait_anchors_8f7cce8fe3')
LABELS = _ptp_config.value('labels_dc6c1051a3')

def sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

def name_spans(text, slots):
    result, cursor = ([], 0)
    for slot in slots:
        hits = [(text.find(name, cursor), -len(name), name) for name in NAME_VARIANTS[slot] if text.find(name, cursor) >= 0]
        if not hits:
            raise ValueError(('missing_name', slots, text, cursor))
        pos, _, name = min(hits)
        result.append((pos, pos + len(name), name, slot))
        cursor = pos + len(name)
    return result

def freeze_wording(row, changes):
    target = row['translation']
    original_target = target
    if row['op'] != -1:
        target = target.replace('皐月', '皋月')
    if '7c04' in row.get('name_slots', []):
        hits = list(NICK.finditer(target))
        if len(hits) == 1:
            m = hits[0]
            target = target[:m.start()] + '小皋' + target[m.end():]
        elif not hits and len(row['name_slots']) == 1 and ('皋月' in target):
            assert target.count('皋月') == 1
            target = target.replace('皋月', '小皋')
        elif not hits and '皐' in target:
            target = target.replace('皐', '皋')
        else:
            assert hits or '皋' in target, row
    key = (row['script'], row.get('id'))
    if row['op'] == 252 and key in PRONOUN_FIXES:
        old, new = PRONOUN_FIXES[key]
        assert target.count(old) == 1
        target = target.replace(old, new)
    if row['op'] == -1 and '+' in ''.join(row['original']):
        target = target.replace('＋', '+')
    if (row['script'], row.get('line')) == ('omake/05st.dat', 3):
        assert '薬屋のぼっちゃん' in ''.join(row['original'])
        assert '药铺大小姐' in target
        target = target.replace(_ptp_config.value('original_text_3c8a4c7510'), _ptp_config.value('replacement_text_b0d8470b44'))
    if (row['script'], row.get('line')) == ('omake/08st.dat', 25):
        old = '是守永的远亲或是曾服侍过守永的人'
        new = '是守永的远亲或是曾服侍过他们的人'
        assert old in target
        target = target.replace(old, new)
    if target != original_target:
        changes.append({'script': row['script'], 'offset': row.get('offset'), 'line': row.get('line'), 'id': row.get('id'), 'source': row['source'], 'database_translation': original_target, 'frozen_translation': target, 'reason': 'contextual name/character-reference correction, consistent Chinese spelling, or original macro semantics before wrapping'})
    assert not re.search('[\\x00\\r\\n\\u200b]', target)
    return target

def attach_controls(row, target):
    source = row['original'].replace('\\n', '')
    markers = list(TOKENS.finditer(source))
    slots = list(row.get('name_slots', []))
    if '@GameFirst' in source:
        assert not slots and source.count('@GameFirst') == 1
        slots = ['1802']
    names = name_spans(target, slots)
    anchors, name_index = ({}, 0)
    for index, marker in enumerate(markers):
        if marker[0] in ('%s', '@GameFirst'):
            a, b, _, _ = names[name_index]
            anchors[index] = (a, b)
            name_index += 1
    assert name_index == len(names)
    for index, marker in enumerate(markers):
        if marker[0] == '@r' or marker[0].startswith('@u'):
            close = next((i for i in range(index + 1, len(markers)) if markers[i][0] == '@0'), None)
            if close is None:
                continue
            phrase = source[marker.end():markers[close].start()]
            expected = INGREDIENTS.get(phrase, EMPHASIS.get(phrase))
            if expected:
                assert target.count(expected) == 1, (row['script'], row.get('id'), phrase, target)
                start = target.index(expected)
                anchors[index] = (start, start)
                anchors[close] = (start + len(expected), start + len(expected))
    waits = [i for i, marker in enumerate(markers) if marker[0] == '\\c']
    if waits:
        key = (row['script'], row['id'])
        if key == ('COM043', 604):
            assert target == '强制送还' and len(waits) == 7
            positions = [1, 1, 2, 2, 3, 3, 4]
        elif key in WAIT_ANCHORS:
            positions = [target.index(part) for part in WAIT_ANCHORS[key]]
        else:
            assert len(waits) == 1
            suffix = source[markers[waits[0]].end():].strip('\u3000 ')
            who = {'暁': '晓', '父': '父', '母': '母'}.get(suffix)
            assert who and target.endswith(who), (row['script'], row['id'], source, target)
            positions = [len(target) - len(who)]
        assert len(positions) == len(waits)
        for index, pos in zip(waits, positions):
            anchors[index] = (pos, pos)
    for index, marker in enumerate(markers):
        if index in anchors:
            continue
        if marker[0] == '@0' and (not TOKENS.sub('', source[marker.end():]).strip('\u3000 ')):
            anchors[index] = (len(target), len(target))
        elif not TOKENS.sub('', source[:marker.start()]).strip('\u3000 '):
            anchors[index] = (0, 0)
        elif not TOKENS.sub('', source[marker.end():]).strip('\u3000 '):
            anchors[index] = (len(target), len(target))
        else:
            raise ValueError(('unanchored_control', row['script'], row['id'], marker[0], source, target))
    result, cursor = ([], 0)
    for index, marker in enumerate(markers):
        a, b = anchors[index]
        assert cursor <= a <= b <= len(target), (row['script'], row['id'], anchors)
        result.extend([target[cursor:a], marker[0]])
        cursor = b
    result.append(target[cursor:])
    template = ''.join(result)
    assert TOKENS.findall(template) == TOKENS.findall(source)
    leading = re.match('^(?:[\u3000 ]*\\\\n)+', row['original'])
    if leading:
        template = '\\n' * leading[0].count('\\n') + template
    if '\\n\\n\\c' in row['original']:
        assert template.count('\\c') == 1
        template = template.replace('\\c', '\\n\\n\\c')
    return (template, [{'start': anchors[i][0], 'end': anchors[i][1], 'token': marker[0]} for i, marker in enumerate(markers)], names)

def extra_template(row, target):
    original = ''.join(row['original'])
    symbols = re.findall('[*@+]', original)
    assert target.count('#') == original.count('#'), row
    plus_count = symbols.count('+')
    assert target.count('+') == plus_count, row
    if not symbols:
        return target
    specs = ['1802' if s == '*' else '0c02' for s in symbols if s != '+']
    spans = name_spans(target, specs)
    points = [(a, b, '*' if slot == '1802' else '@') for a, b, name, slot in spans]
    points.extend(((m.start(), m.end(), '+') for m in re.finditer('\\+', target)))
    points.sort()
    assert [s for a, b, s in points] == symbols, row
    out, cursor = ([], 0)
    for a, b, symbol in points:
        out.extend([target[cursor:a], symbol])
        cursor = b
    out.append(target[cursor:])
    result = ''.join(out)
    assert re.findall('[*@+#]', result) == re.findall('[*@+#]', original), row
    return result

def translate_label(value):
    core = value.strip('\u3000 ')
    target = LABELS[core]
    if core == target:
        return value
    units = lambda s: sum((1 if ord(c) < 128 else 2 for c in s))
    total = units(value)
    spare = total - units(target)
    assert spare >= 0, (value, target)
    left = spare // 2
    right = spare - left
    padding = lambda n: '\u3000' * (n // 2) + (' ' if n % 2 else '')
    result = padding(left) + target + padding(right)
    assert units(result) == total
    return result

def main():
    assert (WORK / 'FONT_APPROVAL_USER_RECORD.json').exists()
    rows = [json.loads(line) for line in (WORK / 'aligned_rows.jsonl').open(encoding='utf-8')]
    records, changes, failures = ([], [], [])
    for row in rows:
        try:
            target = freeze_wording(row, changes)
            record = {'script': row['script'], 'op': row['op'], 'source': row['source'], 'original': row['original'], 'frozen_translation': target, 'frozen_sha256': sha(target), 'provenance': 'user_database_rengong', 'name_slots': row.get('name_slots', []), 'wording_frozen': True}
            if row['op'] == -1:
                record['line'] = row['line']
                record['template'] = extra_template(row, target)
            else:
                record.update(offset=row.get('text_offset', row['offset']), operand=row['operand'], id=row['id'])
                if row['op'] == 92:
                    _, delimiter, flag = row['original'].rpartition(row['separator'])
                    assert delimiter
                    record['template'] = target + delimiter + flag
                    record['option_suffix'] = delimiter + flag
                else:
                    template, anchors, names = attach_controls(row, target)
                    record.update(template=template, control_anchors=anchors, name_spans=names)
            records.append(record)
        except (ValueError, AssertionError) as error:
            failures.append({'row': row, 'error': str(error)})
    entries, data = archive.load(WORK / 'resources/SCRDATA.BIN', WORK / 'resources/SCRDATA.ARC')
    label_count = Counter()
    for entry in entries:
        original = archive.unpack_entry(data, entry)
        instructions, error = sora.D.disasm(original)
        assert not error
        for offset, op, size, ident, operands in instructions:
            if entry['name'] == 'COM031' and offset == 12849 and (op == 268):
                assert operands[:4] == [(6, '2006'), (3, '%s%s、行きます！'), (6, '1802'), (6, '0c02')]
                target = '守永皋月，出发！'
                records.append(_ptp_config.value('text_mapping_274654fa23'))
            if op == 253 and (6, '2402') in operands:
                for oi, (kind, value) in enumerate(operands):
                    if kind != 3:
                        continue
                    target = translate_label(value)
                    records.append({'script': entry['name'], 'offset': offset, 'operand': oi, 'id': ident, 'op': op, 'original': value, 'source': value.strip('\u3000 '), 'frozen_translation': target, 'frozen_sha256': sha(target), 'template': target, 'provenance': 'model_direct_nameplate_consistent_with_database', 'wording_frozen': True})
                    label_count[value.strip('\u3000 ')] += 1
            if op == 268 and (6, '2402') in operands:
                for oi, (kind, value) in enumerate(operands):
                    if kind != 3:
                        continue
                    target = value
                    for a, b in [('ルーエン', '鲁恩'), ('山瀬', '山濑'), ('鈴菜', '铃菜'), ('暁', '晓'), ('幼少', '幼年')]:
                        target = target.replace(a, b)
                    if target != value:
                        assert target.count('%s') == value.count('%s')
                        records.append({'script': entry['name'], 'offset': offset, 'operand': oi, 'id': ident, 'op': op, 'source': value, 'original': value, 'template': target, 'frozen_translation': target, 'frozen_sha256': sha(target), 'provenance': 'model_direct_dynamic_nameplate', 'wording_frozen': True})
            if entry['name'] == 'PRG_ROUTE' and op in (264, 253):
                for oi, (kind, value) in enumerate(operands):
                    if kind == 3 and value in ('皐月', 'さっ'):
                        target = _ptp_config.value('text_mapping_391610b430')[value]
                        records.append({'script': entry['name'], 'offset': offset, 'operand': oi, 'id': ident, 'op': op, 'original': value, 'source': value, 'template': target, 'frozen_translation': target, 'frozen_sha256': sha(target), 'provenance': 'model_default_name_compare_and_nickname_branch', 'wording_frozen': True})
    out = WORK / 'text_plan'
    out.mkdir(exist_ok=True)
    for name, value in [('wording_changes.json', changes), ('unresolved_controls.json', failures), ('nameplate_coverage.json', dict(label_count))]:
        (out / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    with (out / 'frozen_records.jsonl').open('w', encoding='utf-8') as stream:
        for record in records:
            stream.write(json.dumps(record, ensure_ascii=False) + '\n')
    print(json.dumps({'frozen_records': len(records), 'wording_corrections': len(changes), 'nameplate_values': len(label_count), 'nameplate_assignments': sum(label_count.values()), 'unresolved': len(failures)}, ensure_ascii=False))
    for failure in failures[:15]:
        print(failure)
    assert not failures
if __name__ == '__main__':
    main()
