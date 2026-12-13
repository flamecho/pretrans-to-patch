"""Extract the verified early NNN fandisc sources as one Japanese reading TXT.

The reading view puts each perspective selector before its two stored narrative
views. It preserves source identities and does not claim a runtime route.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import argparse
import collections
import json
import re
import struct
import sys
import zlib
from reader import read, sha
SKILL = Path(_ptp_config.value('input_003a46d3be'))
sys.path.insert(0, str(SKILL / 'scripts/extraction'))
from _lib.safeio import safe_destination, write_new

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
    work, evidence, text = (args.work.resolve(), args.evidence.resolve(), args.text.resolve())
    title = '[JP]薔薇ノ木ニ薔薇ノ花咲ク ファンディスク'
    app = work / 'outer' / title
    if evidence.exists() or text.exists():
        raise FileExistsError('New output/evidence paths required')
    order = [x for x in (app / 'NNNDIR/project.txt').read_bytes().decode('cp932').splitlines() if x]
    assert len(order) == len(set(order)) == 24
    assert set(order) == {p.stem for p in (app / 'spt').glob('*.spt')}
    records, command_rows, pool_rows, coverage, manifests, blocks, calls, choices, rows, stats_files = ([], [], [], [], [], [], [], [], [], [])
    payloads = {}
    listing = Path(_ptp_config.value('input_223abfd5c7')) / (title + '.json')
    source_dir = json.loads(listing.read_text(encoding='utf8'))
    source_file = Path(_ptp_config.value('input_fc15ad1706')) / (title + '.exe')
    assert source_file.stat().st_size == source_dir['size']
    archive_files = [x for x in source_dir['entries'] if x.get('Folder') == '-']
    crc_manifest = []
    for entry in archive_files:
        path = work / 'outer' / Path(*entry['Path'].split('\\'))
        data = path.read_bytes()
        assert len(data) == int(entry['Size'])
        crc = f'{zlib.crc32(data) & 4294967295:08X}'
        assert crc == entry['CRC']
        crc_manifest.append(dict(member=entry['Path'], bytes=len(data), crc32=crc, matched=True))
    assert len(crc_manifest) == 1452
    auxiliary = []
    for path in app.rglob('*'):
        if not path.is_file():
            continue
        ext = path.suffix.lower()
        if path.parent.name == 'NNNDIR' or ext in {'.txt', '.htm', '.map', '.org'}:
            relative = str(path.relative_to(app)).replace('\\', '/')
            data = path.read_bytes()
            role = 'game_help' if ext == '.htm' else 'map_data' if ext == '.map' or path.parent.name == 'map' else 'supplied_save_defaults' if path.parent.name == 'sav' else 'project_load_list' if path.name == 'project.txt' else 'configuration_or_resource_list'
            auxiliary.append(dict(member=relative, bytes=len(data), sha256=sha(data), role=role))
            payloads['auxiliary/' + relative] = data
    for stem in order:
        member = stem + '.spt'
        source = read(app / 'spt' / member)
        h, data = (source['header'], source['data'])
        manifest = dict(member=member, bytes=len(data), sha256=sha(source['original']), decoded_sha256=sha(data), header=h, messages=len(source['messages']), miscellaneous=len(source['miscellaneous']), commands=len(source['commands']))
        manifests.append(manifest)
        payloads['members/' + member] = source['original']
        coverage.append(dict(member=member, regions=source['regions']))
        for pool in ['messages', 'miscellaneous']:
            for entry in source[pool]:
                pool_rows.append(dict(member=member, pool=pool, **entry))
        for c in source['commands']:
            command_rows.append(dict(member=member, **c))
        roots = list(range(h[10]))
        assert 1 <= len(roots) <= len(source['blocks'])
        selector_roots = [label for label in roots if any((c['words'][1:3] == (1717960710, 572653574) for c in source['blocks'][label]))]
        assert len(selector_roots) <= 1
        reading_roots = selector_roots + [label for label in roots if label not in selector_roots]
        visited, consumed, consumed_choices = (set(), set(), set())
        start = len(rows) + 1
        count = collections.Counter()

        def visit(label, stack=()):
            if label in stack:
                raise ValueError('Unexpected recursive local call')
            if label in visited:
                return
            visited.add(label)
            assert label in source['blocks']
            for c in source['blocks'][label]:
                w = c['words']
                if w[1:3] == (1717960706, 1431699465):
                    assert len(w) == 5
                    calls.append(dict(member=member, offset=c['offset'], from_label=label, to_label=w[3], numeric=w[4], already_seen=w[3] in visited))
                    visit(w[3], stack + (label,))
                elif w[1] == 1717960710 and w[2] in {572653569, 572653570, 572653571}:
                    assert w[2] == 572653569 and len(w) == 5 and (w[3] not in consumed)
                    consumed.add(w[3])
                    entry = source['messages'][w[3]]
                    assert '\r\n' in entry['text']
                    assert not re.search('[#%\\\\]|[\\ue000-\\uf8ff]|\\ufffd', entry['text'])
                    speaker, body = entry['text'].split('\r\n', 1)
                    reading = speaker + body.replace('\r\n', '')
                    assert reading and '\r' not in reading and ('\n' not in reading)
                    kind = 'choice_question' if label in {5} and selector_roots else 'speaker_message' if speaker else 'narration'
                    if kind == 'choice_question':
                        assert body.rstrip('\r\n') == '誰の視点でお話を読みますか？'
                    rec = dict(id=f"{member}:message:{entry['index']}", member=member, pool='messages', kind=kind, index=entry['index'], offset=entry['offset'], end=entry['end'], raw_sha256=entry['raw_sha256'], source_text=entry['text'], speaker=speaker, source_body=body, command_offset=c['offset'], command_words=w, label=label, call_chain=stack + (label,), reading=reading, output_line=len(rows) + 1, physical_body_lines=len(body.splitlines()))
                    records.append(rec)
                    rows.append(reading)
                    count[kind] += 1
                elif w[1:3] == (1717960710, 572653574):
                    assert len(w) == w[3] + 5 and w[3] == 2 and (w[-1] == 0)
                    assert c['offset'] not in consumed_choices
                    consumed_choices.add(c['offset'])
                    group = dict(member=member, offset=c['offset'], words=w, label=label, options=[])
                    for option, index in enumerate(w[4:4 + w[3]], 1):
                        entry = source['miscellaneous'][index]
                        assert entry['text'].endswith('の視点で読む')
                        rec = dict(id=f"{member}:choice@{c['offset']:x}:{option}", member=member, pool='miscellaneous', kind='choice', index=index, offset=entry['offset'], end=entry['end'], raw_sha256=entry['raw_sha256'], source_text=entry['text'], command_offset=c['offset'], command_words=w, option=option, label=label, call_chain=stack + (label,), reading=entry['text'], output_line=len(rows) + 1)
                        records.append(rec)
                        rows.append(entry['text'])
                        count['choice'] += 1
                        group['options'].append(dict(option=option, index=index, text=entry['text'], output_line=rec['output_line']))
                    choices.append(group)
        for label in reading_roots:
            visit(label)
        assert consumed == set(range(len(source['messages'])))
        assert visited == set(source['blocks'])
        assert consumed_choices == {c['offset'] for c in source['commands'] if c['words'][1:3] == (1717960710, 572653574)}
        for label, commands in source['blocks'].items():
            blocks.append(dict(member=member, label=label, offset=source['labels'][label], command_count=len(commands), entry_candidate=label in roots, visited=label in visited))
        stats_files.append(dict(member=member, messages=len(source['messages']), miscellaneous=len(source['miscellaneous']), included_rows=sum(count.values()), counts=dict(count), output_start=start if count else None, output_end=len(rows) if count else None, roots=roots, reading_roots=reading_roots, selector_roots=selector_roots))
    output = b'\xef\xbb\xbf' + ('\n'.join(rows) + '\n').encode('utf8')
    stats = dict(title=title, format='early System-NNN / 16-word header / XOR FF / CP932', output=str(text), output_sha256=sha(output), rows=len(rows), bytes=len(output), characters=sum(map(len, rows)), source_scripts=len(order), source_messages=sum((x['messages'] for x in manifests)), source_miscellaneous=sum((x['miscellaneous'] for x in manifests)), source_commands=len(command_rows), kind_counts=dict(collections.Counter((r['kind'] for r in records))), choices=len(choices), source_blocks=len(blocks), local_calls=len(calls), body_physical_lines=sum((r.get('physical_body_lines', 0) for r in records)), unterminated_message_fields=sum((not r['source_text'].endswith('\r\n') for r in records if r['pool'] == 'messages')), files=stats_files)
    payloads.update({'stats.json': jb(stats), 'records.jsonl': jl(records), 'commands.jsonl': jl(command_rows), 'pools.jsonl': jl(pool_rows), 'source_manifest.json': jb(manifests), 'byte_coverage.json': jb(coverage), 'source_blocks.json': jb(blocks), 'call_edges.json': jb(calls), 'choices.json': jb(choices), 'archive_integrity.json': jb(crc_manifest), 'auxiliary_manifest.json': jb(auxiliary), 'reading_layout.json': jb(dict(mode='single', pages=[], text_sha256=sha(output), order='project order; perspective selector cluster before each story; label-address local calls; source variants each once', runtime_route=False)), 'source_identity.json': jb([dict(path=str(source_file), bytes=source_file.stat().st_size, sha256=sha(source_file.read_bytes()))])})
    for name in ['barafan.exe', 'barazero.exe', 'Config.exe']:
        payloads['effective/' + name] = (app / name).read_bytes()
    for path in work.glob('native*.txt'):
        payloads[path.name] = path.read_bytes()
    for relative, data in payloads.items():
        write_new(safe_destination(evidence, relative), data)
    write_new(text, output)
    print(json.dumps({k: v for k, v in stats.items() if k != 'files'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
