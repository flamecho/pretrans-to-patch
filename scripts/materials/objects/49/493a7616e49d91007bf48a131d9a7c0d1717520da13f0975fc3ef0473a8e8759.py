"""Extract the matched GianTame AIR 1.0.0 WAS sources into a reading view.

This adapter is source/read-only. It does not execute AIR, game code or scripts.
Visible names are determined from this build's label-field dimensions, not from
the presence of a label used by the backlog. Calls are visited at source sites.
"""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
from read_dat import read_index, inflate
W = Path(__file__).resolve().parent
BASE = W.parent
E = BASE / '解析报告' / '[JP]ジャンのためなら世界を壊す_提取记录_20261211'
OUT = BASE / '提取结果' / '[JP]ジャンのためなら世界を壊す.txt'
PARSER = 'giantame-air-1.0.0-was/1.0'
SOURCE_SHA = '88ec809b2591f025b7127d33319e241a350cb3bf9d13697761f553289c96eb3b'
PACKAGE_SHA = '083df913d3ad78aab877ecf5143a387b0bd3e7af1002e647d98edb5343a4a580'

def digest(data):
    return sha256(data).hexdigest()

def save(path, data):
    if isinstance(data, (list, dict)):
        data = (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    elif isinstance(data, str):
        data = data.encode('utf-8')
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == data, f'Refuse changed existing artifact: {path}'
    else:
        path.write_bytes(data)

def tokenize(text):
    result = []
    for value in re.split('(\n)', text):
        if value:
            result.append({'kind': 'control' if value == '\n' else 'text', 'value': value})
    return result

def main():
    raw_package, index, index_at, members = read_index(W / 'selected' / 'package.dat')
    intake = json.loads((E / 'checkpoint.json').read_text(encoding='utf-8'))
    assert intake['sha256'] == SOURCE_SHA
    manifest = json.loads((E / 'dat_manifests.json').read_text(encoding='utf-8'))[0]
    assert digest(raw_package) == manifest['sha256'] == PACKAGE_SHA
    swf = (W / 'windows_core' / 'GianTame.swf').read_bytes()
    assert digest(swf) == '486dc5bb102d2492426042e37e73fb7253f98eeb05cce9a337459478460c7b03'
    config_offset, config_size = members['system.dat']
    config_raw = inflate(raw_package[config_offset:config_offset + config_size])
    config = json.loads(config_raw)
    layers = {v['id']: v for v in config['textLayer']}
    visible = {name: v['label']['width'] > 0 and v['label']['height'] > 0 and (v['label']['fontSize'] > 0) for name, v in layers.items()}
    assert [name for name, val in visible.items() if val] == ['textEvent']
    sources = {}
    source_meta = {}
    scenes = {}
    coverage = []
    commands = []
    ignored = []
    all_records = []
    scene_events = defaultdict(list)
    counts = Counter()
    name_counts = Counter()
    window_counts = Counter()
    branch_max = 0

    def record(member, line, end, scene, field, kind, text, display, **kwargs):
        original = sources[member]
        rec = {'id': f"{member}:{line['offset']:08x}:{field}", 'source_member': member, 'offset': line['offset'], 'end': end, 'field_path': field, 'raw_sha256': digest(original[line['offset']:end]), 'kind': kind, 'raw_text': text, 'text': text, 'tokens': tokenize(text), 'controls': [t['value'] for t in tokenize(text) if t['kind'] == 'control'], 'branches': list(kwargs.pop('branches', [])), 'page_id': kwargs.pop('page_id', None), 'click_id': kwargs.pop('click_id', None), 'scene': scene, 'source_line': line['line'], 'display_text': display, **kwargs}
        all_records.append(rec)
        return rec
    for member, (offset, size) in sorted(members.items()):
        if not member.lower().endswith('.was'):
            continue
        raw = inflate(raw_package[offset:offset + size])
        text = raw.decode('utf-8', 'strict')
        assert b'\r' not in raw and (not text.startswith('\ufeff'))
        sources[member] = raw
        source_meta[member] = {'bytes': len(raw), 'sha256': digest(raw), 'package_offset': offset, 'stored_bytes': size, 'stored_sha256': digest(raw_package[offset:offset + size])}
        save(E / '源字段' / member, raw)
        lines = []
        cursor = 0
        for number, part in enumerate(raw.splitlines(keepends=True), 1):
            assert b'\n' not in part[:-1]
            lines.append({'line': number, 'offset': cursor, 'end': cursor + len(part), 'text': part.removesuffix(b'\n').decode('utf-8', 'strict')})
            cursor += len(part)
        assert cursor == len(raw)
        current = None
        for line in lines:
            if line['text'].startswith('__'):
                if current is None:
                    assert line['text'] != '__' and line['text'] not in scenes
                    current = line['text']
                    scenes[current] = {'member': member, 'header_offset': line['offset'], 'body_offset': line['end'], 'lines': []}
                else:
                    assert line['text'] == '__', (member, line)
                    scenes[current]['body_end'] = line['offset']
                    current = None
                coverage.append({'member': member, **line, 'kind': 'scene_marker'})
            elif current:
                scenes[current]['lines'].append(line)
            else:
                assert not line['text'].strip(), (member, line)
                coverage.append({'member': member, **line, 'kind': 'outside_blank'})
        assert current is None
    for sid, scene in scenes.items():
        member = scene['member']
        lines = scene['lines']
        branch = []
        i = 0
        while i < len(lines):
            x = lines[i]
            text = x['text']
            command, args = (None, {})
            if text.startswith('@@'):
                match = re.fullmatch('@@([A-Za-z]+)(.*)', text)
                assert match
                command = match[1]
                args = json.loads(match[2]) if match[2] else {}
                counts['command:' + command] += 1
                commands.append({'member': member, 'scene': sid, **x, 'command': command, 'args': args, 'branches': list(branch)})
                if command == 'if':
                    branch.append({'source_member': member, 'if_offset': x['offset'], 'query': args, 'arm': 'true'})
                    branch_max = max(branch_max, len(branch))
                elif command == 'else':
                    assert branch
                    branch[-1] = {**branch[-1], 'arm': 'false'}
                elif command == 'endif':
                    assert branch
                    branch.pop()
                elif command == 'call':
                    assert args['id'] in scenes and args['clearAfter'] is False
                    scene_events[sid].append((x['offset'], 'call', args['id']))
                if command != 'message':
                    coverage.append({'member': member, 'scene': sid, **x, 'kind': 'native_command'})
                    i += 1
                    continue
            if command == 'message' or text.startswith('\t'):
                explicit = command == 'message'
                start = i + 1 if explicit else i
                j = start
                while j < len(lines) and lines[j]['text'].startswith('\t'):
                    j += 1
                payload = lines[start:j]
                assert payload
                body = ''.join((v['text'][1:] + '\n' for v in payload))
                assert '${' not in body
                label = args.get('label', '')
                window = args.get('target', 'textLeft')
                assert window in layers and args.get('append', False) is False
                show_name = bool(label) and visible[window]
                page = f"{member}:{x['offset']:08x}:message"
                display = (label if show_name else '') + body.replace('\n', '')
                attrs = {'explicit_command': explicit, 'native_command': args if explicit else None, 'window': window, 'append': False, 'stored_speaker': label, 'visible_speaker': label if show_name else '', 'name_visible': show_name, 'payload_line_offsets': [v['offset'] for v in payload], 'native_text_lines': len(payload), 'soft_break_policy': 'remove LF only; preserve spaces and punctuation'}
                if label:
                    name_rec = record(member, x, x['end'], sid, 'message.label', 'name', label, label if show_name else '', branches=branch, page_id=page, click_id=page, visible=show_name, window=window, visibility_reason='positive label dimensions' if show_name else 'label width=height=fontSize=0; backlog-only name')
                    attrs['speaker_record_id'] = name_rec['id']
                    counts['name_occurrences'] += 1
                    counts['visible_name_occurrences' if show_name else 'hidden_name_occurrences'] += 1
                    name_counts[label] += 1
                rec = record(member, x, payload[-1]['end'], sid, 'message.payload', 'dialogue' if label else 'narration', body, display, branches=branch, page_id=page, click_id=page, **attrs)
                scene_events[sid].append((x['offset'], 'record', rec['id']))
                counts['messages'] += 1
                counts['explicit_messages' if explicit else 'implicit_messages'] += 1
                counts['dialogue' if label else 'narration'] += 1
                counts['body_lines'] += len(payload)
                counts['body_chars_without_lf'] += len(body.replace('\n', ''))
                window_counts[window] += 1
                if explicit:
                    coverage.append({'member': member, 'scene': sid, **x, 'kind': 'message_command'})
                coverage.extend(({'member': member, 'scene': sid, **v, 'kind': 'message_payload', 'record_id': rec['id']} for v in payload))
                i = j
                continue
            classification = 'blank' if not text else 'comment' if text.startswith('//') else 'WASblank_comment'
            item = {'member': member, 'scene': sid, **x, 'kind': classification}
            coverage.append(item)
            if classification == 'WASblank_comment':
                ignored.append(item)
            i += 1
        assert not branch
    assert counts['messages'] == 4048 and counts['explicit_messages'] == 4045 and (counts['implicit_messages'] == 3)
    assert counts['body_lines'] == 7940 and counts['name_occurrences'] == 3949
    assert counts['visible_name_occurrences'] == 1187 and counts['hidden_name_occurrences'] == 2762
    assert len(sources) == 68 and len(scenes) == 151
    assert branch_max == 1
    for member, raw in sources.items():
        at = 0
        for x in sorted((x for x in coverage if x['member'] == member), key=lambda x: x['offset']):
            assert x['offset'] == at
            at = x['end']
        assert at == len(raw)
    roots = ['__OP']
    for world in range(1, 14):
        for stage in range(1, 5):
            roots.extend((f'__stage{world}_{stage}_before', f'__stage{world}_{stage}_after'))
    roots.extend(('__end_bernardo', '__end_luchino', '__end_ivan', '__end_giulio', '__end_true', '__no_money_end', '__crush_end', '__mushroom'))
    by_id = {r['id']: r for r in all_records}
    visited = set()
    rows = []
    traversal = []

    def walk(sid, caller=None):
        if sid in visited:
            return
        visited.add(sid)
        traversal.append({'scene': sid, 'caller': caller, 'next_line': len(rows) + 1})
        for _, typ, value in sorted(scene_events[sid]):
            if typ == 'call':
                walk(value, sid)
                continue
            rec = by_id[value]
            row = {'id': f"reading:{rec['id']}", 'line': len(rows) + 1, 'kind': rec['kind'], 'text': rec['display_text'], 'record_ids': [rec['id']], 'source_member': rec['source_member'], 'scene': sid, 'source_offset': rec['offset'], 'source_end': rec['end'], 'page_id': rec['page_id'], 'click_id': rec['click_id'], 'window': rec['window'], 'speaker_record_id': rec.get('speaker_record_id'), 'name_visible': rec['name_visible']}
            assert row['text'] and '\n' not in row['text']
            rows.append(row)
    for root in roots:
        walk(root)
    orphan = sorted(set(scenes) - visited)
    assert len(orphan) == 10 and all((not scene_events[sid] for sid in orphan))
    assert len(rows) == counts['messages']
    assert {rid for row in rows for rid in row['record_ids']} == {r['id'] for r in all_records if r['kind'] != 'name'}
    data = b'\xef\xbb\xbf' + ('\n'.join((row['text'] for row in rows)) + '\n').encode('utf-8')
    assert not any((57344 <= ord(c) <= 63743 or c in '�〓\r' for c in data.decode('utf-8-sig')))
    save(OUT, data)
    save(E / 'native_records.json', {'schema': 'pretrans-extraction/1', 'source_sha256': SOURCE_SHA, 'parser_id': PARSER, 'scope': ['dialogue', 'narration', 'name'], 'source_members': {k: {'bytes': v['bytes'], 'sha256': v['sha256']} for k, v in source_meta.items()}, 'source_provenance': {'package_sha256': digest(raw_package), 'members': source_meta, 'swf_sha256': digest(swf)}, 'records': all_records, 'reading_projection': 'reading_map.json associates visible names only; hidden label fields preserved for native identity'})
    save(E / 'reading_map.json', {'text_sha256': digest(data), 'parser_id': PARSER, 'layout': 'single', 'encoding': 'utf-8-sig', 'newline': 'LF', 'rows': rows})
    save(E / 'source_coverage.json', {'parser_id': PARSER, 'all_source_bytes_classified': True, 'source_bytes': sum((len(v) for v in sources.values())), 'source_lines': coverage, 'native_commands': commands, 'non_display_WASblank_lines': ignored, 'scene_table': {sid: {k: v for k, v in x.items() if k != 'lines'} for sid, x in scenes.items()}, 'roots': roots, 'traversal': traversal, 'source_scenes': len(scenes), 'visited_root_scenes': len(visited), 'unreferenced_nontext_scenes': orphan, 'unreferenced_reason': 'source item placeholders containing comment text only; no message, TAB or native command'})
    save(E / 'window_name_contract.json', {'system_config': config, 'label_visible_by_window': visible, 'message_counts_by_window': window_counts, 'evidence': 'ScriptLauncher.setLayerData creates configured label TextFields; WASmessage.play assigns label; AdventureLayer.scriptStep separately writes all labels into backlog'})
    save(E / 'name_occurrences.json', name_counts)
    save(E / '源字段' / 'system_config.json', config_raw)
    metrics = {'parser_id': PARSER, 'source_scripts': len(sources), 'source_scenes': len(scenes), 'visited_root_scenes': len(visited), 'nontext_orphan_scenes': len(orphan), 'counts': counts, 'window_counts': window_counts, 'distinct_stored_names': len(name_counts), 'native_records': len(all_records), 'source_script_bytes': sum((len(v) for v in sources.values())), 'source_lines_classified': len(coverage), 'non_display_comment_lines': len(ignored), 'output_lines': len(rows), 'output_bytes': len(data), 'output_sha256': digest(data), 'reading_order': 'OP, world 1..13 / stage 1..4 before and after with calls at source position, endings, nontext specials', 'layout': 'single', 'runtime_executed': False, 'cleanup_performed': False}
    save(E / 'metrics.json', metrics)
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
