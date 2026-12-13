"""Bound System-NNN reading extraction for the supplied Bara reprint 1.01.

Expand each public source entry and local calls, retaining alternate source
branches once. This is an annotated source reading view, not a runtime route.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import argparse
import collections
import hashlib
import json
import re
import shutil
import struct
import sys
SKILL = Path(_ptp_config.value('input_77db3b998b'))
sys.path.insert(0, str(SKILL / 'scripts/extraction'))
from _lib.system_nnn import read_script, XOR
from _lib.safeio import safe_destination, write_new
from analyze import structure

def sha(data):
    return hashlib.sha256(data).hexdigest()

def file_hash(path, algorithm='sha256'):
    with path.open('rb') as f:
        return hashlib.file_digest(f, algorithm).hexdigest()

def jb(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf8')

def jl(rows):
    return b''.join(((json.dumps(r, ensure_ascii=False) + '\n').encode('utf8') for r in rows))

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--work', type=Path, required=True)
    ap.add_argument('--evidence', type=Path, required=True)
    ap.add_argument('--text', type=Path, required=True)
    args = ap.parse_args()
    work, ev, output = (args.work.resolve(), args.evidence.resolve(), args.text.resolve())
    app = work / 'install/app'
    if ev.exists() or output.exists():
        raise FileExistsError('New TXT and evidence paths required')
    order = (app / 'spt/project.xtx').read_bytes().decode('cp932').splitlines()
    order = [x for x in order if x]
    assert len(set(order)) == len(order) == 25
    assert {p.stem for p in (app / 'spt').glob('*.spt')} == set(order)
    configs = {n: (app / 'init2' / n).read_bytes().translate(XOR).decode('cp932') for n in ['printmessage.fxf', 'messageWindow.fxf', 'game.fxf']}
    assert re.search('(?m)^nameFlag\\s+1\\s*$', configs['printmessage.fxf'])
    assert re.search('(?m)^nameWindowFlag\\s+0\\s*$', configs['messageWindow.fxf'])
    assert re.search('(?m)^taikenflag\\s+0\\s*$', configs['game.fxf'])
    payloads, manifest, records, commands_ledger, pool_ledger, calls, block_ledger = ({}, [], [], [], [], [], [])
    exclusions, files, rows, choice_groups, coverage = ([], [], [], [], [])
    for stem in order:
        path = app / 'spt' / f'{stem}.spt'
        s = read_script(path)
        original = path.read_bytes()
        assert s.data.translate(XOR) == original
        blocks = structure(s)
        assert s.header[10] == sum((b['public'] for b in blocks.values()))
        source = dict(member=path.name, bytes=len(original), sha256=sha(original), decoded_sha256=sha(s.data), header=s.header, messages=len(s.messages), miscellaneous=len(s.strings), commands=len(s.commands))
        manifest.append(source)
        payloads['members/' + path.name] = original
        for pool_name, pool in [('message', s.messages), ('miscellaneous', s.strings)]:
            for entry in pool:
                pool_ledger.append(dict(member=path.name, pool=pool_name, index=entry.index, offset=entry.offset, end=entry.end, raw_sha256=sha(s.data[entry.offset:entry.end]), text=entry.text))
        for c in s.commands:
            commands_ledger.append(dict(member=path.name, offset=c.offset, words=c.words, raw_sha256=sha(s.data[c.offset:c.offset + len(c.words) * 4])))
        intervals = [(0, 128, 'header'), (128, s.header[9] * 4 - 16, 'commands'), (s.header[9] * 4 - 16, s.header[9] * 4, 'label_header'), (s.header[9] * 4, (s.header[9] + s.header[8]) * 4, 'label_addresses')]
        for pool_name, pool, base, count in [('message', s.messages, s.header[5], s.header[4]), ('miscellaneous', s.strings, s.header[7], s.header[6])]:
            if count:
                intervals.append((base * 4, (base + count) * 4, pool_name + '_addresses'))
                for entry in pool:
                    end = (entry.end + 4) // 4 * 4
                    intervals.append((entry.offset, end, pool_name + '_string_slot'))
        cursor, parts = (0, [])
        for begin, end, role in sorted(intervals):
            assert cursor <= begin <= end <= len(s.data)
            if begin > cursor:
                parts.append(dict(offset=cursor, length=begin - cursor, role='auxiliary_index_or_padding', sha256=sha(s.data[cursor:begin])))
            if end > begin:
                parts.append(dict(offset=begin, length=end - begin, role=role, sha256=sha(s.data[begin:end])))
            cursor = end
        if cursor < len(s.data):
            parts.append(dict(offset=cursor, length=len(s.data) - cursor, role='auxiliary_index_or_padding', sha256=sha(s.data[cursor:])))
        assert sum((p['length'] for p in parts)) == len(s.data)
        coverage.append(dict(member=path.name, regions=parts))
        visited, seen_messages, seen_choices = (set(), set(), set())
        start = len(rows) + 1
        counts = collections.Counter()

        def message_record(c, block, chain):
            entry = s.messages[c.words[3]]
            assert entry.index not in seen_messages
            seen_messages.add(entry.index)
            assert '\r\n' in entry.text and entry.text.endswith('\r\n')
            assert not re.search('[#%\\\\]|[\\ue000-\\uf8ff]|\\ufffd', entry.text)
            speaker, body = entry.text.split('\r\n', 1)
            reading = speaker + body.replace('\r\n', '')
            if speaker and (not speaker.strip()):
                reading = body.replace('\r\n', '')
            rec = dict(id=f'{path.name}:message:{entry.index}', member=path.name, kind='speaker_message' if speaker.strip() else 'narration', pool='message', pool_index=entry.index, offset=entry.offset, end=entry.end, raw_sha256=sha(s.data[entry.offset:entry.end]), command_offset=c.offset, command_words=c.words, block_label=block['label'], block_name=block['name'], call_chain=chain, speaker_source=speaker, source_text=entry.text, source_body=body, reading=reading, physical_body_lines=len(body.split('\r\n')) - 1)
            if stem == 'ed':
                assert '体験版はここで終了' in body
                exclusions.append(dict(**rec, reason='trial_edition_end_interface'))
                return
            if stem == 'op' and entry.index == 818:
                assert body == 'オープニングを見ますか？\r\n'
                exclusions.append(dict(**rec, reason='opening_playback_interface_question'))
                return
            assert reading
            rec['output_line'] = len(rows) + 1
            records.append(rec)
            rows.append(reading)
            counts[rec['kind']] += 1

        def visit(label, chain=()):
            assert label not in chain, 'Unexpected local recursion'
            if label in visited:
                return
            visited.add(label)
            block = blocks[label]
            for c in block['commands']:
                w = c.words
                if w[1:3] == (1717960706, 1431699465):
                    assert len(w) == 5 and w[3] in blocks
                    calls.append(dict(member=path.name, offset=c.offset, from_label=label, to_label=w[3], numeric_parameter=w[4], repeated_target=w[3] in visited))
                    visit(w[3], chain + (label,))
                elif w[1] == 1717960710 and w[2] in {572653569, 572653570, 572653571}:
                    assert w[2] == 572653569 and len(w) == 6
                    message_record(c, block, chain + (label,))
                elif w[1:3] == (1717960710, 572653574):
                    n, flag = (w[3], w[-1])
                    assert len(w) == n + 10 and n == 2 and (flag == 0)
                    assert all((v == 0 for v in w[4 + n:]))
                    assert c.offset not in seen_choices
                    seen_choices.add(c.offset)
                    group = dict(member=path.name, command_offset=c.offset, words=w, block_label=label, block_name=block['name'], flag=flag, question_present=False, choices=[])
                    for option, index in enumerate(w[4:4 + n], 1):
                        entry = s.strings[index]
                        rec = dict(id=f'{path.name}:choice@{c.offset:x}:{option}', member=path.name, kind='choice', pool='miscellaneous', pool_index=index, offset=entry.offset, end=entry.end, raw_sha256=sha(s.data[entry.offset:entry.end]), command_offset=c.offset, command_words=w, option=option, block_label=label, block_name=block['name'], call_chain=chain + (label,), source_text=entry.text, reading=entry.text)
                        if stem == 'op':
                            exclusions.append(dict(**rec, reason='opening_playback_interface_option'))
                        else:
                            assert entry.text and (not re.search('[#%\\\\\\r\\n]', entry.text))
                            rec['output_line'] = len(rows) + 1
                            records.append(rec)
                            rows.append(entry.text)
                            counts['choice'] += 1
                        group['choices'].append(dict(option=option, index=index, text=entry.text))
                    choice_groups.append(group)
        for label, block in blocks.items():
            if block['public']:
                visit(label)
        assert seen_messages == set(range(len(s.messages)))
        all_choices = {c.offset for c in s.commands if c.words[1:3] == (1717960710, 572653574)}
        assert seen_choices == all_choices
        for label, block in blocks.items():
            if label not in visited:
                assert not any((c.words[1] == 1717960710 and c.words[2] in {572653569, 572653570, 572653571, 572653574} for c in block['commands']))
            block_ledger.append(dict(member=path.name, label=label, offset=block['offset'], name=block['name'], public=block['public'], visited=label in visited, commands=len(block['commands'])))
        files.append(dict(member=path.name, native_messages=len(s.messages), miscellaneous=len(s.strings), included_rows=sum(counts.values()), counts=dict(counts), output_start=start if counts else None, output_end=len(rows) if counts else None, public_entries=sum((b['public'] for b in blocks.values())), visited_blocks=len(visited)))
    output_bytes = b'\xef\xbb\xbf' + ('\n'.join(rows) + '\n').encode('utf8')
    stats = dict(title='[JP]薔薇ノ木ニ薔薇ノ花咲ク 復刻版', installer_version='1.01', format='System-NNN / SPTHEADER0 / XOR-FF / CP932', output=str(output), output_sha256=sha(output_bytes), rows=len(rows), bytes=len(output_bytes), characters=sum(map(len, rows)), source_files=len(files), native_messages=sum((f['native_messages'] for f in files)), kind_counts=dict(collections.Counter((r['kind'] for r in records))), excluded_visible_records=len(exclusions), choices=len(choice_groups), source_commands=len(commands_ledger), misc_pool_strings=sum((f['miscellaneous'] for f in files)), local_calls=len(calls), blocks=len(block_ledger), changed_from_pool_order_files=[f for f in order if [r['pool_index'] for r in records if r['member'] == f + '.spt' and r['pool'] == 'message'] != sorted((r['pool_index'] for r in records if r['member'] == f + '.spt' and r['pool'] == 'message'))], empty_visible_name_fields=sum((r.get('speaker_source') == ' ' for r in records)), body_physical_lines=sum((r.get('physical_body_lines', 0) for r in records)), files=files)
    for p in app.rglob('*'):
        if p.is_file() and p.suffix.lower() in {'.fxf', '.xtx', '.dat', '.tbl', '.txt'}:
            payloads['auxiliary/' + str(p.relative_to(app)).replace('\\', '/')] = p.read_bytes()
    payloads.update({'records.jsonl': jl(records), 'commands.jsonl': jl(commands_ledger), 'pools.jsonl': jl(pool_ledger), 'source_manifest.json': jb(manifest), 'stats.json': jb(stats), 'byte_coverage.json': jb(coverage), 'call_edges.json': jb(calls), 'source_blocks.json': jb(block_ledger), 'choices.json': jb(choice_groups), 'excluded_records.json': jb(exclusions), 'reading_layout.json': jb(dict(mode='single', pages=[], text_sha256=sha(output_bytes), order='project order, public entries, local-call expansion; each fixed source record once; alternate branches retained')), 'effective/Bara_re.exe': (app / 'Bara_re.exe').read_bytes(), 'native_probe.txt': (work / 'native_probe.txt').read_bytes(), 'native_text.txt': (work / 'native_text.txt').read_bytes(), 'call_analysis.json': (work / 'call_analysis.json').read_bytes()})
    for rel, data in payloads.items():
        write_new(safe_destination(ev, rel), data)
    write_new(output, output_bytes)
    print(json.dumps({k: v for k, v in stats.items() if k != 'files'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
