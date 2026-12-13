"""Read-only extraction for the supplied 2018 Unity/WAS badegg disc build.

The adapter validates the exact source fingerprints and TextAsset object schema.
Reading output is a derived view. It is never suitable for direct game writeback.
"""
from __future__ import annotations
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import struct
import sys
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK / 'pythonpkgs'))
import UnityPy
PARSER_ID = 'luckydog-badegg-unity-was-20181228/1.0'
SOURCE_HASH = '572fc2bee530ffbdff55c67c335a10193b725d75d090f2470d3bbb4bc21ef060'
BUNDLE_HASHES = {'scriptdatas': '47d98e9ab79a96f83d2d06e2b8018b97d1b36682da6f888090b88136a8afcf59', 'scriptpoints': '533635dc0926c2f2e4fcf8abeea5561836d210959fd49624cba6a2b88fc6fc4c', 'system': None, 'version': None}
ROOTS = ['__NewGame::badegg', '__NewGame::as01bernardo', '__NewGame::as02luchino', '__NewGame::as03giulio', '__NewGame::as04ivan']
REPORT_DIR = WORK.parent / '解析报告' / '[JP]Luckydog1+badegg_提取记录_20261211'
OUT = WORK.parent / '提取结果' / '[JP]Luckydog1+badegg.txt'
SOURCE_MEMBER = 'scriptDatas.bin'

def digest(data):
    return sha256(data).hexdigest()

def new_bytes(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() == data:
            return
        raise ValueError(f'Refusing changed existing artifact: {path}')
    with path.open('xb') as stream:
        stream.write(data)

def new_json(path, value, *, compact=False):
    new_bytes(path, (json.dumps(value, ensure_ascii=False, indent=None if compact else 2) + '\n').encode('utf-8'))

def textasset(bundle_name):
    path = WORK / 'windows_packages' / 'package6' / bundle_name
    package_bytes = path.read_bytes()
    expected = BUNDLE_HASHES[bundle_name]
    if expected:
        assert digest(package_bytes) == expected, bundle_name
    env = UnityPy.load(str(path))
    objects = [o for o in env.objects if o.type.name == 'TextAsset']
    assert len(objects) == 1, bundle_name
    obj = objects[0]
    raw = obj.get_raw_data()
    length = struct.unpack_from('<I', raw, 0)[0]
    name = raw[4:4 + length].decode('utf-8', 'strict')
    offset = 4 + length + 3 & ~3
    size = struct.unpack_from('<I', raw, offset)[0]
    start = offset + 4
    payload = raw[start:start + size]
    assert len(payload) == size
    tail = raw[start + size:]
    assert len(tail) < 4 and (not any(tail)), (bundle_name, len(tail))
    parsed = obj.read()
    assert parsed.m_Name == name
    assert parsed.m_Script.encode('utf-8') == payload
    return (payload, {'bundle': str(path.relative_to(WORK)).replace('\\', '/'), 'bundle_sha256': digest(package_bytes), 'serialized_file': obj.assets_file.name, 'path_id': obj.path_id, 'object_bytes': len(raw), 'object_sha256': digest(raw), 'payload_field': 'm_Script', 'payload_offset_in_object': start, 'payload_bytes': size, 'payload_sha256': digest(payload), 'asset_name': name, 'unity_version': list(obj.version)})

def tokens(text):
    result = []
    at = 0
    for match in re.finditer('\\$\\{[^{}]*\\}|\\n', text):
        if match.start() > at:
            result.append({'kind': 'text', 'value': text[at:match.start()]})
        result.append({'kind': 'control' if match.group() == '\n' else 'macro', 'value': match.group()})
        at = match.end()
    if at < len(text):
        result.append({'kind': 'text', 'value': text[at:]})
    return result

def main():
    raw, provenance = textasset('scriptdatas')
    point_raw, point_provenance = textasset('scriptpoints')
    version_raw, version_provenance = textasset('version')
    system_raw, system_provenance = textasset('system')
    points = json.loads(point_raw)
    version = json.loads(version_raw)
    system = json.loads(system_raw)
    assert len(points) == 1867
    assert set(version['require']) == set(points)
    assert system['textLayer'][0]['id'] == 'message'
    assert system['textLayer'][0].get('label')
    ordered = sorted(((start, end, sid) for sid, (start, end) in points.items()))
    cursor = 0
    gaps = []
    for number, (a, b, sid) in enumerate(ordered):
        assert cursor <= a < b <= len(raw)
        expected = (('' if number == 0 else '\n__\n') + sid + '\n').encode('ascii')
        assert raw[cursor:a] == expected, sid
        gaps.append({'offset': cursor, 'end': a, 'kind': 'scene_header', 'next_scene': sid, 'sha256': digest(raw[cursor:a])})
        cursor = b
    assert raw[cursor:] == b'\n__\n'
    gaps.append({'offset': cursor, 'end': len(raw), 'kind': 'final_separator', 'sha256': digest(raw[cursor:])})
    sources_dir = REPORT_DIR / '源字段'
    new_bytes(sources_dir / SOURCE_MEMBER, raw)
    new_bytes(sources_dir / 'scriptPoints.bin', point_raw)
    new_bytes(sources_dir / 'system.bin', system_raw)
    new_bytes(sources_dir / 'version.bin', version_raw)
    note_resolutions = json.loads((WORK / 'note_macro_resolutions_native.json').read_text(encoding='utf-8'))
    note_by_source = {(r['scene'], r['line'], r['key']): r for r in note_resolutions}
    records = []
    scene_records = defaultdict(list)
    reading_by_record = {}
    cover = []
    commands = []
    edges = defaultdict(list)
    counts = Counter()
    unknown_lines = []
    unusual_lookahead = []

    def record(sid, offset, end, field, kind, original, display, *, page=None, branch=(), extra=None, include=True):
        identity = f'scriptDatas:{offset:08x}:{field}'
        ts = tokens(original)
        rec = {'id': identity, 'source_member': SOURCE_MEMBER, 'offset': offset, 'end': end, 'field_path': field, 'raw_sha256': digest(raw[offset:end]), 'kind': kind, 'raw_text': original, 'text': original, 'tokens': ts, 'controls': [t['value'] for t in ts if t['kind'] == 'control'], 'branches': list(branch), 'page_id': page, 'click_id': page, 'scene': sid, 'display_text': display}
        if extra:
            rec.update(extra)
        records.append(rec)
        scene_records[sid].append(identity)
        if include:
            reading_by_record[identity] = [display]
        return rec
    for a, b, sid in ordered:
        block = raw[a:b]
        lines = []
        offset = a
        for no, rb in enumerate(block.split(b'\n'), 1):
            end = offset + len(rb)
            lines.append({'no': no, 'text': rb.decode('utf-8', 'strict'), 'offset': offset, 'end': end, 'with_lf_end': min(end + 1, b)})
            offset = end + 1
        assert all((not x['text'].endswith('\r') for x in lines))
        branch = []
        select_stack = []
        i = 0
        while i < len(lines):
            x = lines[i]
            text = x['text']
            line_cover = {'scene': sid, 'line': x['no'], 'offset': x['offset'], 'end': x['with_lf_end']}
            command = None
            args = {}
            if text.startswith('@@'):
                brace = text.find('{')
                command = text[2:brace] if brace >= 0 else text[2:]
                args = json.loads(text[brace:]) if brace >= 0 else {}
                counts[f'command:{command}'] += 1
                commands.append({**line_cover, 'command': command, 'args': args, 'branches': list(branch), 'raw_sha256': digest(raw[x['offset']:x['with_lf_end']])})
                if command == 'if':
                    branch.append({'if_offset': x['offset'], 'query': args, 'arm': 'true'})
                elif command == 'else':
                    assert branch
                    branch[-1] = {**branch[-1], 'arm': 'false'}
                elif command == 'endif':
                    assert branch
                    branch.pop()
                elif command == 'select':
                    select_stack.append(x['offset'])
                    counts['choice_groups'] += 1
                elif command == 'endselect':
                    assert select_stack
                    select_stack.pop()
                if command == 'call':
                    target = args['id']
                    assert target in points
                    edges[sid].append(target)
                elif command == 'selectlabel':
                    assert select_stack
                    target = args.get('call')
                    if target:
                        assert target in points
                        edges[sid].append(target)
                    label = args['label']
                    assert label and '${' not in label
                    record(sid, x['offset'], x['with_lf_end'], 'selectlabel.label', 'choice', label, label, branch=branch, extra={'native_command': args, 'select_offset': select_stack[-1], 'source_line': x['no']})
                    counts['choice'] += 1
                elif command == 'params':
                    for key, value in args.get('parameter', {}).items():
                        if not key.lower().startswith('memo_'):
                            continue
                        found = note_by_source[sid, x['no'], key]
                        assert found['raw'] == value
                        variants = found['expanded_variants']
                        assert all(('${' not in v for v in variants))
                        rec = record(sid, x['offset'], x['with_lf_end'], f'params.parameter.{key}', 'glossary', value, variants[0], branch=branch, extra={'native_command': args, 'source_line': x['no'], 'display_contexts': found['states'], 'display_variants': variants})
                        reading_by_record[rec['id']] = variants
                        counts['note'] += 1
                        counts['note_display_variants'] += len(variants)
                        counts['note_macro_fields'] += int('${' in value)
                if command != 'message':
                    line_cover['kind'] = 'choice' if command == 'selectlabel' else 'native_command'
                    cover.append(line_cover)
                    i += 1
                    continue
            if command == 'message' or text.startswith('\t'):
                explicit = command == 'message'
                j = i + 1 if explicit else i
                payload_lines = []
                while j < len(lines) and lines[j]['text'].startswith('\t'):
                    payload_lines.append(lines[j])
                    j += 1
                assert payload_lines, (sid, x['no'], explicit)
                native = ''.join((v['text'][1:] + '\n' for v in payload_lines))
                assert '${' not in native
                display_body = native.replace('\n', '')
                speaker = args.get('label', '') if explicit else ''
                display = speaker + display_body
                assert display
                end = payload_lines[-1]['with_lf_end']
                page = f"{sid}:message:{x['offset']:08x}"
                attrs = {'source_line': x['no'], 'explicit_command': explicit, 'native_command': args if explicit else None, 'speaker': speaker, 'window': args.get('target', 'message'), 'append': False, 'payload_line_offsets': [v['offset'] for v in payload_lines], 'native_text_lines': len(payload_lines), 'soft_break_policy': 'Remove native LF; preserve original spaces, punctuation and fullwidth indentation.'}
                if speaker:
                    name_rec = record(sid, x['offset'], x['with_lf_end'], 'message.label', 'name', speaker, speaker, page=page, branch=branch, extra={'source_line': x['no'], 'voice_key': args.get('voiceFile', '')}, include=False)
                    attrs['speaker_record_id'] = name_rec['id']
                    counts['name_occurrences'] += 1
                rec = record(sid, x['offset'], end, 'message.payload', 'dialogue' if speaker else 'narration', native, display, page=page, branch=branch, extra=attrs)
                counts['dialogue' if speaker else 'narration'] += 1
                counts['explicit_messages' if explicit else 'implicit_messages'] += 1
                counts['body_source_lines'] += len(payload_lines)
                counts['body_chars_without_lf'] += len(display_body)
                if not explicit and j < len(lines) and lines[j]['text']:
                    unusual_lookahead.append({'scene': sid, 'source_line': x['no'], 'message_id': rec['id'], 'consumed_lookahead_line': lines[j]['no'], 'consumed_lookahead': lines[j]['text']})
                if explicit:
                    cover.append({**line_cover, 'kind': 'message_command'})
                for pl in payload_lines:
                    cover.append({'scene': sid, 'line': pl['no'], 'offset': pl['offset'], 'end': pl['with_lf_end'], 'kind': 'message_payload', 'record_id': rec['id']})
                i = j
                continue
            if not text:
                kind = 'blank'
            elif text.startswith('//'):
                kind = 'comment'
            else:
                kind = 'ignored_by_native_dispatcher'
                unknown_lines.append({**line_cover, 'text': text})
            cover.append({**line_cover, 'kind': kind})
            i += 1
        assert not branch and (not select_stack), sid
    visited = set()
    scene_order = []

    def walk(sid):
        if sid in visited:
            return
        visited.add(sid)
        scene_order.append(sid)
        for target in edges[sid]:
            walk(target)
    for root in ROOTS:
        walk(root)
    assert visited == set(points)
    assert counts['explicit_messages'] == 31764
    assert counts['implicit_messages'] == 4437
    assert counts['body_source_lines'] == 77648
    assert counts['choice'] == 103 and counts['note'] == 68
    assert counts['note_display_variants'] == 69
    assert len(unknown_lines) == 18 and len(unusual_lookahead) == 3
    accounted = sorted(((v['offset'], v['end']) for v in cover if v['end'] > v['offset']))
    for start, end, sid in ordered:
        spans = [(a, b) for a, b in accounted if start <= a < end]
        at = start
        for a, b in spans:
            assert a == at, (sid, a, at)
            at = b
        assert at == end, (sid, at, end)
    by_id = {r['id']: r for r in records}
    final_records = [by_id[rid] for sid in scene_order for rid in scene_records[sid]]
    rows = []
    for sid in scene_order:
        for rid in scene_records[sid]:
            for variant_index, text in enumerate(reading_by_record.get(rid, [])):
                assert text and all((c not in text for c in '\r\n\x00'))
                rec = by_id[rid]
                row = {'line': len(rows) + 1, 'id': f'reading:{rid}:{variant_index}', 'kind': rec['kind'], 'text': text, 'record_ids': [rid], 'scene': sid, 'display_variant': variant_index, 'source_offset': rec['offset'], 'source_end': rec['end'], 'page_id': rec['page_id'], 'click_id': rec['click_id']}
                if rec.get('speaker_record_id'):
                    row['speaker_record_id'] = rec['speaker_record_id']
                rows.append(row)
    data = b'\xef\xbb\xbf' + ('\n'.join((r['text'] for r in rows)) + '\n').encode('utf-8')
    assert len(rows) == 36373
    assert not any((57344 <= ord(c) <= 63743 or c in '�〓' for c in data.decode('utf-8-sig')))
    new_bytes(OUT, data)
    doc = {'schema': 'pretrans-extraction/1', 'source_sha256': SOURCE_HASH, 'parser_id': PARSER_ID, 'scope': ['dialogue', 'narration', 'choice', 'name', 'glossary'], 'source_members': {SOURCE_MEMBER: {'bytes': len(raw), 'sha256': digest(raw)}}, 'source_provenance': provenance, 'records': final_records, 'reading_projection_note': 'Custom reading_map.json preserves name association and two real NOTE date/action contexts without duplicating native fields.'}
    new_json(REPORT_DIR / 'native_records.json', doc, compact=True)
    new_json(REPORT_DIR / 'reading_map.json', {'encoding': 'utf-8-sig', 'newline': 'LF', 'layout': 'single', 'text_sha256': digest(data), 'rows': rows}, compact=True)
    new_json(REPORT_DIR / 'source_coverage.json', {'parser_id': PARSER_ID, 'source_bytes': len(raw), 'scene_headers_and_separators': gaps, 'source_lines': cover, 'ignored_native_lines': unknown_lines, 'implicit_lookahead': unusual_lookahead, 'native_commands': commands, 'scene_order': scene_order, 'roots': ROOTS, 'edges': dict(edges)}, compact=True)
    names = Counter((r['text'] for r in records if r['kind'] == 'name'))
    new_json(REPORT_DIR / 'name_occurrences.json', names)
    new_json(REPORT_DIR / 'note_macro_resolutions.json', note_resolutions)
    new_json(REPORT_DIR / 'textasset_sources.json', {'scriptdatas': provenance, 'scriptpoints': point_provenance, 'system': system_provenance, 'version': version_provenance})
    character_counter = Counter(''.join((r['text'] for r in rows)))
    char_examples = defaultdict(list)

    def standard_cjk(ch):
        o = ord(ch)
        return 12352 <= o <= 12543 or 13312 <= o <= 19903 or 19968 <= o <= 40959 or (12288 <= o <= 12351) or (65281 <= o <= 65376) or (65504 <= o <= 65518)
    specials = {c for c in character_counter if not standard_cjk(c)}
    for row in rows:
        for ch in set(row['text']) & specials:
            if len(char_examples[ch]) < 4:
                char_examples[ch].append({'line': row['line'], 'scene': row['scene'], 'source_offset': row['source_offset'], 'text': row['text']})
    new_json(REPORT_DIR / 'character_audit.json', [{'character': ch, 'codepoint': f'U+{ord(ch):04X}', 'count': character_counter[ch], 'examples': char_examples[ch]} for ch in sorted(specials, key=ord)])
    metrics = {'parser_id': PARSER_ID, 'scene_count': len(points), 'reachable_scenes': len(visited), 'version_require_scene_count': len(version['require']), 'scene_references': sum(map(len, edges.values())), 'native_records': len(final_records), 'counts': dict(counts), 'name_values': len(names), 'output_lines': len(rows), 'output_bytes': len(data), 'output_sha256': digest(data), 'body_source_bytes': len(raw), 'ignored_native_line_count': len(unknown_lines), 'unusual_lookahead_count': len(unusual_lookahead), 'source_bytes_classified': sum((v['end'] - v['offset'] for v in cover)) + sum((v['end'] - v['offset'] for v in gaps)), 'nonstandard_character_count': len(specials), 'source_lf_preserved_as_control': counts['body_source_lines'], 'reading_order': 'root and ordered call/choice graph; one copy per source field; branches remain alternative texts'}
    assert metrics['source_bytes_classified'] == len(raw)
    new_json(REPORT_DIR / 'metrics.json', metrics)
    for src in [WORK / 'textasset_manifest.json', WORK / 'bundle_object_manifest.jsonl', WORK / 'scene_graph.json', WORK / 'native_flow_audit.json', Path(__file__), WORK / 'native_flow.py', WORK / 'managed_il_v3.txt']:
        new_bytes(REPORT_DIR / src.name, src.read_bytes())
    previous = WORK.parent / '解析报告' / '[JP]Luckydog1+badegg_提取报告.md'
    if previous.exists():
        new_bytes(REPORT_DIR / '20261210_旧提取报告_未完成.md', previous.read_bytes())
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
