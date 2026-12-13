"""Guarded byte-span KS/CSV rebuild and original native-parser readback."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from concurrent.futures import ProcessPoolExecutor, as_completed
import collections
import csv
import io
import json
from pathlib import Path
import re
import struct
import time
from hyakki_intake import REPORT, WORK, progress, save_json, sha256, read_akb
from hyakki_native_cpu import NativeCPU
from hyakki_encoding import encode, decode, load_map
BUILD = WORK / 'build/script_members'
IMAGE = (WORK / 'build/encoding_stage.elf').read_bytes()[192:]

def read_jsonl(name):
    return [json.loads(line) for line in (REPORT / name).read_text(encoding='utf-8').splitlines()]

def replace_attribute(header, key, source, target, mapping):
    pattern = re.compile(b'\\b' + key.encode('ascii') + b'\\s*=\\s*(?:"([^"]*)"|\'([^\']*)\')', re.I)
    hits = list(pattern.finditer(header))
    assert len(hits) == 1, (key, header)
    hit = hits[0]
    group = 1 if hit.group(1) is not None else 2
    assert hit.group(group) == source.encode('cp932'), (key, source, header)
    value = encode(target, mapping)
    quote = b'"' if group == 1 else b"'"
    assert quote not in value, (source, target, 'unescaped attribute quote')
    return header[:hit.start(group)] + value + header[hit.end(group):]

def canonical_control(node):
    result = {k: v for k, v in node.items() if k not in {'contents', 'attributes'}}
    attrs = []
    for attribute in node['attributes']:
        if node['name'] in {'MESSAGE', 'BACKLOG'} and attribute['kind'] == 52 or (node['name'] == 'SELECT' and attribute['kind'] == 61) or (node['name'] == 'SET' and attribute['kind'] == 70 and any((a['kind'] == 66 and bytes.fromhex(a['value_hex']).lower() == b'scene' for a in node['attributes']))):
            attrs.append({'kind': attribute['kind'], 'display_slot': True})
        else:
            attrs.append(attribute)
    result['attributes'] = attrs
    controls = []
    for part in node['contents']:
        if 'command' in part and part['command']['name'] != 'BR':
            controls.append(canonical_control(part['command']))
    result['controls'] = controls
    return result

def message_text(node):
    out = []
    for part in node['contents']:
        if 'text_hex' in part:
            out.append(decode(bytes.fromhex(part['text_hex']), IMAGE))
            continue
        command = part['command']
        if command['name'] == 'F':
            if command['flags'] == 1:
                out.append('[/f]')
            else:
                size = next((a['value_hex'] for a in command['attributes'] if a['kind'] == 62))
                out.append('[f size="' + bytes.fromhex(size).decode('ascii') + '"]')
        elif command['name'] == 'PRINT':
            name = next((a['value_hex'] for a in command['attributes'] if a['kind'] == 66))
            out.append('[print value="' + bytes.fromhex(name).decode('ascii') + '"]')
        else:
            raise AssertionError(('unexpected message content', command))
    return ''.join(out)

def verify_member(job):
    meta, expected_texts, expected_labels = job
    member_id = meta['id']
    path = BUILD / f'{member_id:05d}' / meta['name']
    data = path.read_bytes()
    proof_path = REPORT / 'native_target_trees' / f'{member_id:05d}.json'
    if proof_path.exists():
        tree = json.loads(proof_path.read_text(encoding='utf-8'))
    else:
        tree = {}
    if tree.get('parsed_sha256') != sha256(data):
        tree = NativeCPU(IMAGE).parse(data)
        save_json(proof_path, tree)
    old = json.loads((REPORT / 'native_source_trees' / f'{member_id:05d}.json').read_text(encoding='utf-8'))
    assert tree['labels'] == old['labels'], (meta['name'], 'label or branch index changed')
    assert len(tree['commands']) == len(old['commands'])
    assert [canonical_control(c) for c in tree['commands']] == [canonical_control(c) for c in old['commands']], (meta['name'], 'non-display control tree changed')
    messages = [c for c in tree['commands'] if c['name'] == 'MESSAGE']
    choices = [c for c in tree['commands'] if c['name'] == 'SELECT' and any((a['kind'] == 61 for a in c['attributes']))]
    assert len(messages) == len(expected_texts['message'])
    assert len(choices) == len(expected_texts['choice'])
    for command, expected in zip(messages, expected_texts['message']):
        actual = message_text(command)
        assert actual == expected['wrapped'], (member_id, expected['identity'], actual, expected['wrapped'])
    for command, expected in zip(choices, expected_texts['choice']):
        actual = decode(bytes.fromhex(next((a['value_hex'] for a in command['attributes'] if a['kind'] == 61))), IMAGE)
        assert actual == expected['wrapped'], (member_id, expected['identity'], actual)
    display_commands = []
    for c in tree['commands']:
        if c['name'] in {'MESSAGE', 'BACKLOG'}:
            display_commands.extend((('nameplate', decode(bytes.fromhex(a['value_hex']), IMAGE)) for a in c['attributes'] if a['kind'] == 52))
        elif c['name'] == 'SET' and any((a['kind'] == 66 and bytes.fromhex(a['value_hex']).lower() == b'scene' for a in c['attributes'])):
            display_commands.extend((('scene_title', decode(bytes.fromhex(a['value_hex']), IMAGE)) for a in c['attributes'] if a['kind'] == 70))
    assert display_commands == [(r['kind'], r['translation']) for r in expected_labels], (member_id, 'display attributes differ')
    return {'id': member_id, 'name': meta['name'], 'source_sha256': meta['sha256'], 'target_sha256': sha256(data), 'source_size': meta['size'], 'target_size': len(data), 'counters': tree['counters'], 'label_count': len(tree['labels']), 'messages': len(messages), 'choices': len(choices), 'display_labels': len(display_commands), 'native_tree_control_flow_preserved': True, 'native_text_readback_exact': True, 'path': str(path)}

def build_ks(members, wording, labels, events):
    mapping = load_map()
    by_event = {(r['member_id'], r['line']): r for r in events}
    translations = collections.defaultdict(dict)
    by_labels = collections.defaultdict(list)
    for row in wording:
        translations[row['member_id']][row['line']] = row
    for row in labels:
        by_labels[row['member_id'], row['line']].append(row)
    ledger = []
    for meta in members:
        blob = Path(meta['path']).read_bytes()
        assert sha256(blob) == meta['sha256']
        edits = []
        for event in (r for r in events if r['member_id'] == meta['id']):
            start = event['byte_offset']
            end = start + event['byte_length']
            source_header = blob[start:end]
            header = source_header
            for row in by_labels.get((meta['id'], event['line']), []):
                header = replace_attribute(header, row['attribute'], row['source'], row['translation'], mapping)
            row = translations[meta['id']].get(event['line'])
            if row is not None:
                if row['kind'] == 'choice':
                    header = replace_attribute(header, 'word', event['attrs']['word'], row['wrapped'], mapping)
                else:
                    assert event['kind'] == 'MESSAGE'
                    body_start = blob.index(b'\n', start) + 1
                    close = re.search(b'\\[/message\\]', blob[body_start:event['end_offset']], re.I)
                    assert close is not None
                    close_tag = body_start + close.start()
                    body_end = blob.rfind(b'\n', body_start, close_tag) + 1
                    assert body_end >= body_start
                    body = b'\t' + encode(row['wrapped'], mapping).replace(b'\n', b'\r\r\n\t') + b'\r\r\n'
                    edits.append((body_start, body_end, body, 'message_body'))
            if header != source_header:
                edits.append((start, end, header, 'display_attributes'))
        edits.sort()
        out = bytearray()
        cursor = 0
        for start, end, replacement, kind in edits:
            assert start >= cursor
            out.extend(blob[cursor:start])
            out.extend(replacement)
            cursor = end
            ledger.append({'member_id': meta['id'], 'source_start': start, 'source_end': end, 'kind': kind, 'source_sha256': sha256(blob[start:end]), 'target_sha256': sha256(replacement)})
        out.extend(blob[cursor:])
        target = BUILD / f"{meta['id']:05d}" / meta['name']
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(out)
    save_json(REPORT / 'script_byte_span_edits.json', ledger)

def build_csv(metadata):
    raw = Path(metadata['path']).read_bytes()
    assert b'\r\r\n' not in raw and raw.count(b'\r\n') == raw.count(b'\n')
    lines = raw.split(b'\r\n')
    translated = json.loads((REPORT / 'replay_title_translation_inventory.json').read_text(encoding='utf-8'))
    expected = list(csv.reader(io.StringIO(raw.decode('cp932').replace('\r\r\n', '\n'))))
    for row in translated:
        number = row['row']
        line = lines[number]
        assert line.startswith(b'"') and line.endswith(b'"')
        fields = line.split(b'","')
        assert fields[1].decode('cp932') == row['source']
        assert b'"' not in fields[1]
        fields[1] = encode(row['translation'])
        assert b'"' not in fields[1] and b',' not in fields[1]
        lines[number] = b'","'.join(fields)
        expected[number][1] = row['translation']
    data = b'\r\n'.join(lines)
    actual = list(csv.reader(io.StringIO(decode(data, IMAGE).replace('\r\r\n', '\n'))))
    assert actual == expected
    target = BUILD / f"{metadata['id']:05d}" / metadata['name']
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return {'id': metadata['id'], 'name': metadata['name'], 'source_sha256': sha256(raw), 'target_sha256': sha256(data), 'source_size': len(raw), 'target_size': len(data), 'path': str(target), 'titles': len(translated), 'other_csv_fields_preserved': True}

def build_akb(meta, proofs):
    raw = Path(meta['path']).read_bytes()
    akb = read_akb(raw)
    proof = json.loads((REPORT / 'native_source_all_scripts_proof.json').read_text(encoding='utf-8'))
    by_member = {r['id']: r for r in proofs}
    output = bytearray(raw)
    all_counters = []
    for row in proof['members']:
        new = by_member[row['member_id']]
        index = row['akb_record']
        record = akb['records'][index]
        assert record['name'].lower() == new['name'].lower()
        assert record['values'][4] == new['label_count']
        struct.pack_into('<5I', output, 44 + akb['header'][1] * 8 + index * 40 + 20, *new['counters'])
        all_counters.append(new['counters'])
    maxima = [max((row[i] for row in all_counters)) for i in range(5)]
    assert akb['header'][5:10] == [max((r['counters'][i] for r in proof['members'])) for i in range(5)]
    struct.pack_into('<5I', output, 20, *maxima)
    assert read_akb(output)['header'][5:10] == maxima
    target = BUILD / f"{meta['id']:05d}" / meta['name']
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(output)
    return {'id': meta['id'], 'name': meta['name'], 'source_sha256': sha256(raw), 'target_sha256': sha256(output), 'source_size': len(raw), 'target_size': len(output), 'path': str(target), 'maxima': maxima, 'labels_and_directory_and_string_pool_preserved': True}

def main():
    members = json.loads((REPORT / 'selected_members_by_id.json').read_text(encoding='utf-8'))
    scripts = [r for r in members if r['name'].endswith('.ks')]
    wording = read_jsonl('translation_layout_working.jsonl')
    assert not json.loads((REPORT / 'layout_context_review_pending.json').read_text(encoding='utf-8'))
    labels = read_jsonl('script_display_label_inventory.jsonl')
    events = read_jsonl('script_events.jsonl')
    build_ks(scripts, wording, labels, events)
    grouped = collections.defaultdict(lambda: {'message': [], 'choice': []})
    label_groups = collections.defaultdict(list)
    for row in wording:
        grouped[row['member_id']][row['kind']].append(row)
    for row in labels:
        label_groups[row['member_id']].append(row)
    proofs = []
    last_progress = time.monotonic()
    with ProcessPoolExecutor(max_workers=4) as executor:
        jobs = [executor.submit(verify_member, (m, grouped[m['id']], label_groups[m['id']])) for m in scripts]
        for future in as_completed(jobs):
            proofs.append(future.result())
            print('Native translated script', len(proofs), '/', len(scripts), proofs[-1]['name'], flush=True)
            if time.monotonic() - last_progress > 150:
                progress(f'译后原生脚本CPU回读已完成{len(proofs)}/{len(scripts)}份，验证正文/选项/名札和控制流。')
                last_progress = time.monotonic()
    proofs.sort(key=lambda r: r['id'])
    proofs.append(build_csv(next((r for r in members if r['name'] == 'scene_memory.csv'))))
    proofs.append(build_akb(next((r for r in members if r['name'].lower() == 'kslist.akb')), proofs))
    save_json(REPORT / 'rebuilt_script_members_proof.json', {'members': proofs, 'scripts': len(scripts), 'messages': sum((r.get('messages', 0) for r in proofs)), 'choices': sum((r.get('choices', 0) for r in proofs)), 'runtime_tested': False})
    progress('126份译后KS通过原生CPU回读，正文、选项和名札精确对应，动态姓名/字号/分支/语音/标签保持；已按实际计数重建AKB及111条回想标题。')
if __name__ == '__main__':
    main()
