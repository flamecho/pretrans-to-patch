"""Rebuild scripts with exact tag alignment and relocate real _alr pointers."""
from __future__ import annotations
import collections
import hashlib
import json
import re
import struct
from pathlib import Path
from project import ROOT, SOURCE_ASSET, load, save, log, sha
from build_translation_audit import MACROS
from script_records import parse, control_signature, apply_edits
import UnityPy

def map_anchor(position, edits):
    delta = 0
    for start, end, value in sorted(edits):
        if position < start:
            break
        if position == start:
            return start + delta
        if start < position < end:
            raise AssertionError(('indexed line inside rewritten body', position, start, end))
        delta += len(value) - (end - start)
    return position + delta

def main():
    assert not load(ROOT / 'translation/frozen_pending.json')
    assert not load(ROOT / 'translation/inline_alignment_pending.json')
    assert not load(ROOT / 'build/script_layout_overflows.json')
    records = [json.loads(line) for line in (ROOT / 'translation/frozen_records.jsonl').read_text(encoding='utf-8').splitlines()]
    groups = collections.defaultdict(list)
    for record in records:
        if 'asset_id' in record:
            groups[record['asset_id']].append(record)
    inline = {row['record']: row for row in load(ROOT / 'translation/inline_alignment.json')}
    plans = {row['record']: row for row in load(ROOT / 'build/script_layout_plan.json')}
    inventory = load(ROOT / 'extract/textasset_inventory_by_id.json')
    by_resource = {name: row for row in inventory for name in row['resources']}
    env = UnityPy.load(str(SOURCE_ASSET))
    version = sha(ROOT / 'build/script_layout_plan.json')[:12]
    output = ROOT / f'build/scripts_{version}'
    alr_output = ROOT / f'build/alr_{version}'
    output.mkdir(parents=True, exist_ok=True)
    alr_output.mkdir(parents=True, exist_ok=True)
    ledger, alr_ledger = ([], [])
    for source_row in [row for row in inventory if row['carrier'] == 'script']:
        pid = source_row['path_id']
        raw = Path(source_row['path']).read_bytes().decode('utf-8')
        rr = sorted(groups[pid], key=lambda row: row.get('native_order', row['record']))
        original_fields = parse(raw)
        assert [(r['kind'], r['source'], r['spans']) for r in rr] == [(r['kind'], r['source'], r['spans']) for r in original_fields]
        fields = [(r['record'], start, end, r['target']) for r in rr if r['kind'] != 'body' for start, end in r['spans']]
        consumed, edits = (set(), [])
        for record in rr:
            if record['kind'] != 'body':
                continue
            plan = plans[record['record']]
            assert ''.join(plan['lines']) == record['target']
            assert hashlib.sha256(record['target'].encode('utf-8')).hexdigest() == plan['frozen_sha256']
            a, b = (record['spans'][0][0], record['spans'][-1][1])
            offsets, position = ({}, 0)
            blank_map = {x['after_line']: x['lines'] for x in plan['blank_lines']}
            for number, line in enumerate(plan['lines'][:-1]):
                position += len(line)
                offsets[position] = '\r\n' + ''.join((blank + '\r\n' for blank in blank_map.get(number, [])))
            assert set(blank_map) <= set(range(len(plan['lines']) - 1))
            event_map = collections.defaultdict(list)
            if record['record'] in inline:
                alignment = inline[record['record']]
                assert alignment['source'] == record['source'] and alignment['target'] == record['target']
                for index, event in enumerate(alignment['events']):
                    tag = event['tag']
                    local = []
                    for fid, start, end, target in fields:
                        if event['start'] <= start <= end <= event['end']:
                            local.append((start - event['start'], end - event['start'], target))
                            consumed.add(fid)
                    tag = apply_edits(tag, local)
                    target_position = alignment['event_target_positions'][str(index)]
                    event_map[target_position].append((event['name'], tag))
            comments = re.findall('//[^\\r\\n]*', raw[a:b])
            value = []
            for index in range(len(record['target']) + 1):
                events = event_map[index]
                if index in offsets and any((name == 'wait' for name, tag in events)):
                    value.append(offsets.pop(index))
                value.extend((tag for name, tag in events))
                if index in offsets:
                    value.append(offsets[index])
                if index < len(record['target']):
                    value.append(record['target'][index])
            edits.append((a, b, ''.join((comment + '\r\n' for comment in comments)) + ''.join(value)))
        edits.extend(((start, end, target) for fid, start, end, target in fields if fid not in consumed))
        translated = apply_edits(raw, edits)
        assert control_signature(raw) == control_signature(translated), pid
        assert re.findall('//[^\\r\\n]*', raw) == re.findall('//[^\\r\\n]*', translated), pid
        actual = parse(translated)
        assert len(actual) == len(rr), (pid, len(actual), len(rr))
        for expected, final in zip(rr, actual):
            assert (expected['kind'], expected['target']) == (final['kind'], final['source']), (expected['record'], expected, final)
            assert MACROS.findall(expected['source']) == MACROS.findall(final['source'])
        destination = output / f'{pid}.bin'
        destination.write_bytes(b'\xff\xfe' + translated.encode('utf-16-le'))
        assert translated.count('\n') == translated.count('\r\n')
        ledger.append({'path_id': pid, 'name': source_row['name'], 'resources': source_row['resources'], 'path': str(destination), 'sha256': sha(destination), 'fields': len(rr), 'controls_identical': True, 'frozen_text_identical': True})
        original_positions, cursor, byte_position = ({}, 0, 0)
        for line in raw.splitlines(keepends=True):
            original_positions[byte_position] = cursor
            cursor += len(line)
            byte_position += len(line.encode('utf-16-le'))
        original_positions[byte_position] = cursor
        for resource in source_row['resources']:
            alr_key = resource.replace('/scenario/', '/scenario/scenario_alr/', 1) + '_alr'
            row = by_resource.get(alr_key)
            if row is None:
                assert not source_row['name'].startswith(('TYB', 'book_', 'ifdata_')), alr_key
                continue
            obj = env.file.objects[row['path_id']].read()
            binary = obj.m_Script if isinstance(obj.m_Script, bytes) else obj.m_Script.encode('utf-8', 'surrogateescape')
            assert len(binary) % 8 == 0
            pairs, rebuilt = (list(struct.iter_unpack('<II', binary)), [])
            preserved_unreachable = 0
            for old_offset, flag_id in pairs:
                if old_offset > byte_position:
                    assert any((x['script_id'] == pid and x['offset'] == old_offset for x in load(ROOT / 'extract/original_alr_invalid_anchors.json')))
                    new_offset = len(translated.encode('utf-16-le')) + old_offset - byte_position
                    preserved_unreachable += 1
                else:
                    if old_offset in original_positions:
                        old_anchor = original_positions[old_offset]
                    else:
                        assert pid in (2596, 4976) and old_offset % 2 == 0
                        old_anchor = old_offset // 2
                        assert raw[old_anchor] == '＠'
                        preserved_unreachable += 1
                    new_anchor = map_anchor(old_anchor, edits)
                    if old_offset in original_positions:
                        assert new_anchor == 0 or translated[new_anchor - 1] == '\n', (pid, old_offset, new_anchor)
                    else:
                        assert translated[new_anchor] == '＠' and translated[new_anchor - 1] != '\n'
                    new_offset = len(translated[:new_anchor].encode('utf-16-le'))
                rebuilt.append((new_offset, flag_id))
            assert [flag for _, flag in pairs] == [flag for _, flag in rebuilt]
            assert [offset for offset, _ in rebuilt] == sorted((offset for offset, _ in rebuilt))
            data = b''.join((struct.pack('<II', *pair) for pair in rebuilt))
            alr_path = alr_output / f"{row['path_id']}.bin"
            if alr_path.exists():
                assert alr_path.read_bytes() == data
            alr_path.write_bytes(data)
            alr_ledger.append({'path_id': row['path_id'], 'script_id': pid, 'resource': alr_key, 'path': str(alr_path), 'sha256': sha(alr_path), 'entries': len(pairs), 'flag_ids_identical': True, 'all_original_reachable_offsets_valid_line_starts': True, 'original_unreachable_entries_kept_unreachable': preserved_unreachable})
        if len(ledger) % 250 == 0:
            log(f'已重建并重新提取{len(ledger)}/1085份剧本；冻结正文及控制序列一致，已读索引逐条重定位。')
    save(ROOT / 'build/script_build_ledger.json', ledger)
    save(ROOT / 'build/alr_build_ledger.json', alr_ledger)
    log(f'完成{len(ledger)}份UTF16LE BOM/CRLF剧本与{len(alr_ledger)}份已读索引重建；所有显示字段独立重提取与冻结译文一致。')
if __name__ == '__main__':
    main()
