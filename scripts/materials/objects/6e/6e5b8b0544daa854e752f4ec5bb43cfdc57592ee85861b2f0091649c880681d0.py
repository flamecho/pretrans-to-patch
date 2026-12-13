"""Strict current-source NNN reading extraction; never runs the game."""
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import collections
import hashlib
import json
import re
import shutil
import struct
import zlib
from reader import read, sha
ROOT = Path(_ptp_config.value('input_de25fa40c2'))
TITLE = '[JP]贄の町'
WORK = ROOT / _ptp_config.value('input_f4441a83d4')
APP = WORK / 'outer' / TITLE
EV = ROOT / '解析报告/证据' / TITLE
TXT = ROOT / '提取结果' / f'{TITLE}.txt'
NOTE_LABELS = {'ZOMBILiCA_nie_01Common01': {23: 'unreferenced bad-end placeholder'}, 'ZOMBILiCA_nie_01Common02': {109: 'development branch memo', 114: 'development merge-location instruction'}, 'ZOMBILiCA_nie_02MIO': {i: 'development choice or condition memo' for i in [40, 74, 82, 86, 93]}, 'ZOMBILiCA_nie_03ASUKU': {i: 'development correction or branch memo' for i in [40, 41, 64, 65, 82, 89]}, 'ZOMBILiCA_nie_04NARUOMI': {i: 'development choice or condition memo' for i in [85, 87, 97, 100]}, 'ZOMBILiCA_nie_05KOKO': {i: 'development correction or branch memo' for i in [67, 75, 80, 87]}}

def file_sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def save(name, value, jsonl=False):
    path = EV / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf8', newline='\n') as f:
        if jsonl:
            for row in value:
                f.write(json.dumps(row, ensure_ascii=False) + '\n')
        else:
            json.dump(value, f, ensure_ascii=False, indent=2)
            f.write('\n')

def structure(s):
    declarations = [c for c in s['commands'] if c['words'][1] == 1717960711 and c['words'][2] in {858980432, 858980433}]
    assert {c['offset'] for c in declarations} == set(s['labels'])
    result = {}
    for label, commands in s['blocks'].items():
        d = commands[0]['words']
        assert d[1] == 1717960711 and d[2] in {858980432, 858980433}
        result[label] = dict(label=label, name=s['miscellaneous'][d[4]]['text'], public=d[2] == 858980433, commands=commands)
    assert s['header'][10] == sum((b['public'] for b in result.values()))
    return result

def image_inventory():
    inventory = []
    for path in sorted((APP / 'dwq').glob('*.gtb')):
        data = path.read_bytes()
        n = struct.unpack_from('<I', data)[0]
        names = struct.unpack_from('<' + str(n) + 'I', data, 4)
        slots32 = struct.unpack_from('<' + str(n) + 'I', data, 4 + 4 * n)
        assert data[-8:] == b'over2G!\x00'
        table = len(data) - 8 - 8 * (n + 1)
        offsets = struct.unpack_from('<' + str(n + 1) + 'Q', data, table)
        assert offsets[-1] == 0 and list(offsets[:-1]) == list(slots32)
        assert len(set(offsets[:-1])) == n
        labelbase = 4 + 8 * n
        labels = [data[labelbase + a:data.index(0, labelbase + a, table)].decode('cp932') for a in names]
        gpk = path.with_suffix('.gpk')
        bounds = sorted(offsets[:-1]) + [gpk.stat().st_size]
        ends = dict(zip(bounds, bounds[1:]))
        members = []
        with gpk.open('rb') as f:
            for name, off in zip(labels, offsets):
                end = ends[off]
                f.seek(off)
                header = f.read(72)
                kind = header[:16].strip().decode('ascii')
                assert kind in {'PNG', 'BMP', 'PACKBMP+MASK', 'IF PACKTYPE==0'}
                if kind == 'PNG':
                    size = struct.unpack_from('<I', header, 32)[0]
                    assert off + 64 + size == end
                    assert header[64:72] == b'\x89PNG\r\n\x1a\n'
                else:
                    assert b'PACKTYPE=' in header[:64] and header[64:66] == b'BM'
                members.append(dict(name=name, offset=off, end=end, kind='DWQ ' + kind + ' image', payload_size_validated=kind == 'PNG'))
        assert bounds[0] == 0
        inventory.append(dict(index=str(path.relative_to(APP)), index_sha256=file_sha(path), carrier=str(gpk.relative_to(APP)), bytes=gpk.stat().st_size, entry_count=n, members=members, complete_partition=True, format='u32 name/legacy offsets plus mirrored over2G u64 offsets; DWQ image headers and PNG extents'))
    assert len(inventory) == 12
    return inventory

def main():
    if EV.exists() or TXT.exists():
        raise FileExistsError('Fresh output and evidence required')
    order = [v for v in (APP / 'spt/project.xtx').read_text(encoding='cp932').splitlines() if v]
    assert len(set(order)) == len(order) == 9
    assert set(order) == {p.stem for p in (APP / 'spt').glob('*.spt')}
    config = bytes((x ^ 255 for x in (APP / 'init2/printmessage.fxf').read_bytes())).decode('cp932')
    assert re.search('(?m)^nameFlag\\s+1\\s*$', config)
    name_lines = [line.rsplit(' ', 3) for line in (APP / 'spt/namecol.xtx').read_text(encoding='cp932').splitlines() if line]
    assert all((len(row) == 4 and all((v.isdecimal() for v in row[1:])) for row in name_lines))
    names = {row[0] for row in name_lines}
    assert all((len({tuple(row[1:]) for row in name_lines if row[0] == name}) == 1 for name in names))
    rows, records, exclusions, manifests, commands, pools, block_ledger, calls, choices, coverage, files = ([] for _ in range(11))
    for stem in order:
        path = APP / 'spt' / f'{stem}.spt'
        s = read(path)
        blocks = structure(s)
        manifest = dict(member=path.name, bytes=len(s['original']), sha256=sha(s['original']), decoded_sha256=sha(s['data']), header=s['header'], messages=len(s['messages']), miscellaneous=len(s['miscellaneous']), commands=len(s['commands']))
        manifests.append(manifest)
        coverage.append(dict(member=path.name, regions=s['regions'], auxiliary_tables=s['auxiliary_tables']))
        for pool in ['messages', 'miscellaneous']:
            pools.extend((dict(member=path.name, pool=pool, **entry) for entry in s[pool]))
        commands.extend((dict(member=path.name, **c) for c in s['commands']))
        visited, consumed, choice_seen = (set(), set(), set())
        counts = collections.Counter()
        start = len(rows) + 1

        def message(c, label, chain, role):
            w = c['words']
            assert len(w) == 6 and w[2] == 572653569 and (w[5] == 0)
            entry = s['messages'][w[3]]
            assert entry['index'] not in consumed
            consumed.add(entry['index'])
            text = entry['text']
            assert text and (not re.search('[#%\\\\]|[\\ue000-\\uf8ff]|\\ufffd', text))
            first, separator, rest = text.partition('\r\n')
            speaker = first if first in names else ''
            body = rest if speaker and separator else text
            reading = (speaker if speaker else '') + body.replace('\r\n', '')
            assert reading and '\r' not in reading and ('\n' not in reading)
            rec = dict(id=f"{path.name}:message:{entry['index']}", member=path.name, pool='messages', kind='speaker_message' if speaker else 'narration', index=entry['index'], offset=entry['offset'], end=entry['end'], raw_sha256=entry['raw_sha256'], source_text=text, speaker=speaker, source_body=body, reading=reading, command_offset=c['offset'], command_words=w, label=label, block_name=blocks[label]['name'], call_chain=chain, source_role=role, physical_body_lines=len(body.splitlines()))
            if label in NOTE_LABELS.get(stem, {}):
                assert role == 'unreferenced_source'
                exclusions.append(dict(**rec, reason=NOTE_LABELS[stem][label]))
            else:
                rec['output_line'] = len(rows) + 1
                rows.append(reading)
                records.append(rec)
                counts[rec['kind']] += 1
                if role == 'unreferenced_source':
                    counts['retained_unreferenced_messages'] += 1

        def visit(label, chain=(), role='public_call_expansion'):
            assert label not in chain, 'Unexpected recursive local call'
            if label in visited:
                return
            visited.add(label)
            for c in blocks[label]['commands']:
                w = c['words']
                if w[1:3] == (1717960706, 1431699465):
                    assert len(w) == 5 and w[3] in blocks
                    calls.append(dict(member=path.name, offset=c['offset'], from_label=label, to_label=w[3], numeric_parameter=w[4], repeated_target=w[3] in visited))
                    visit(w[3], chain + (label,), role)
                elif w[1] == 1717960710 and w[2] in {572653569, 572653570, 572653571}:
                    message(c, label, chain + (label,), role)
                elif w[1:3] == (1717960710, 572653574):
                    n, flag = (w[3], w[-1])
                    assert len(w) == n + 9 and flag == 0 and (2 <= n <= 4)
                    assert c['offset'] not in choice_seen
                    choice_seen.add(c['offset'])
                    group = dict(member=path.name, offset=c['offset'], label=label, words=w, options=[])
                    for option, index in enumerate(w[4:4 + n], 1):
                        e = s['miscellaneous'][index]
                        assert e['text'] and (not re.search('[#%\\\\\\r\\n]', e['text']))
                        r = dict(id=f"{path.name}:choice@{c['offset']:x}:{option}", member=path.name, pool='miscellaneous', kind='choice', index=index, offset=e['offset'], end=e['end'], raw_sha256=e['raw_sha256'], source_text=e['text'], reading=e['text'], command_offset=c['offset'], command_words=w, label=label, block_name=blocks[label]['name'], call_chain=chain + (label,), option=option, source_role=role, output_line=len(rows) + 1)
                        records.append(r)
                        rows.append(r['reading'])
                        counts['choice'] += 1
                        group['options'].append(dict(option=option, index=index, text=e['text'], output_line=r['output_line']))
                    choices.append(group)
        for label, block in blocks.items():
            if block['public']:
                visit(label)
        active_labels = set(visited)
        unreferenced = set(blocks) - active_labels
        assert set(NOTE_LABELS.get(stem, {})) <= unreferenced
        for label in sorted(unreferenced):
            visit(label, role='unreferenced_source')
        assert consumed == set(range(len(s['messages']))) and visited == set(blocks)
        assert choice_seen == {c['offset'] for c in s['commands'] if c['words'][1:3] == (1717960710, 572653574)}
        for label, block in blocks.items():
            block_ledger.append(dict(member=path.name, label=label, name=block['name'], public=block['public'], offset=s['labels'][label], reached_by_public_calls=label in active_labels, source_scope='development_note' if label in NOTE_LABELS.get(stem, {}) else 'active' if label in active_labels else 'retained_unreferenced_source', message_ids=[c['words'][3] for c in block['commands'] if c['words'][1:3] == (1717960710, 572653569)]))
        included = sum((counts[k] for k in ['speaker_message', 'narration', 'choice']))
        files.append(dict(member=path.name, messages=len(s['messages']), miscellaneous=len(s['miscellaneous']), included_rows=included, counts=dict(counts), output_start=start if included else None, output_end=len(rows) if included else None, public_reached_blocks=len(active_labels), unreferenced_blocks=len(unreferenced), excluded_messages=sum((r['member'] == path.name for r in exclusions))))
    assert len(exclusions) == 54
    assert sum((r['source_role'] == 'unreferenced_source' for r in records)) == 145
    output = b'\xef\xbb\xbf' + ('\n'.join(rows) + '\n').encode('utf8')
    stats = dict(title=TITLE, source_version='game.fxf numeric version 1.0.0; package revision unspecified', output=str(TXT), output_sha256=sha(output), rows=len(rows), bytes=len(output), characters=sum(map(len, rows)), source_scripts=9, source_messages=sum((m['messages'] for m in manifests)), source_miscellaneous=sum((m['miscellaneous'] for m in manifests)), source_commands=len(commands), kind_counts=dict(collections.Counter((r['kind'] for r in records))), choice_groups=len(choices), excluded_messages=len(exclusions), unreferenced_narrative_messages=145, blocks=len(block_ledger), local_calls=len(calls), body_physical_lines=sum((r.get('physical_body_lines', 0) for r in records)), files=files)
    images = image_inventory()
    EV.mkdir(parents=True)
    for manifest in manifests:
        target = EV / 'members' / manifest['member']
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(APP / 'spt' / manifest['member'], target)
    (EV / 'effective').mkdir()
    shutil.copyfile(APP / '贄の町.exe', EV / 'effective/贄の町.exe')
    auxiliary = []
    for p in APP.rglob('*'):
        if p.is_file() and p.suffix.lower() in {'.txt', '.xtx', '.fxf', '.dat', '.org', '.gtb'}:
            rel = p.relative_to(APP)
            target = EV / 'auxiliary' / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, target)
            auxiliary.append(dict(member=str(rel).replace('\\', '/'), bytes=p.stat().st_size, sha256=file_sha(p)))
    retained = EV / 'retained_work_evidence'
    retained.mkdir()
    for p in WORK.iterdir():
        if p.is_file():
            shutil.copyfile(p, retained / p.name)
    for name, value, lines in [('stats.json', stats, False), ('records.jsonl', records, True), ('excluded_records.json', exclusions, False), ('source_manifest.json', manifests, False), ('commands.jsonl', commands, True), ('pools.jsonl', pools, True), ('source_blocks.json', block_ledger, False), ('call_edges.json', calls, False), ('choices.json', choices, False), ('byte_coverage.json', coverage, False), ('image_container_inventory.json', images, False), ('auxiliary_manifest.json', auxiliary, False), ('source_identity.json', json.loads((WORK / 'intake.json').read_text(encoding='utf8')), False), ('name_display_policy.json', dict(table='spt/namecol.xtx', table_sha256=file_sha(APP / 'spt/namecol.xtx'), names=sorted(names), recognition='exact first physical line lookup in current table', unknown_first_line='retained as body; not discarded or assigned inherited speaker'), False), ('reading_layout.json', dict(mode='single', pages=[], text_sha256=sha(output), runtime_route=False, order='project, public entry/local calls, then retained unreferenced narrative by source label; source fields once'), False)]:
        save(name, value, lines)
    listing = ROOT / '解析报告/提取文本批次记录_20261210/archive_lists' / f'{TITLE}.json'
    archive = json.loads(listing.read_text(encoding='utf8'))
    integrity = []
    for entry in archive['entries']:
        if entry.get('Folder') != '-':
            continue
        p = WORK / 'outer' / Path(*entry['Path'].split('\\'))
        value = 0
        with p.open('rb') as f:
            while (data := f.read(1024 * 1024)):
                value = zlib.crc32(data, value)
        assert p.stat().st_size == int(entry['Size']) and f'{value & 4294967295:08X}' == entry['CRC'], p
        integrity.append(dict(member=entry['Path'], bytes=p.stat().st_size, crc32=entry['CRC'], matched=True))
    assert len(integrity) == 834
    save('archive_integrity.json', integrity)
    save('source_inventory.json', dict(files=834, folders=13, unpacked_bytes=sum((x['bytes'] for x in integrity)), extensions=dict(collections.Counter((Path(x['member']).suffix.lower() for x in integrity))), listing=str(listing), listing_sha256=file_sha(listing)))
    with TXT.open('xb') as f:
        f.write(output)
    print(json.dumps({k: v for k, v in stats.items() if k != 'files'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
