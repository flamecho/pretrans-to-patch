"""Read the delivered ZIP, then independently normalize its changed resources."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from bisect import bisect_right
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import sys
import zipfile
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'adapters'))
from cpk import CPK
from cpk_stream_repack import verify as verify_cpk
from stcm_layout import layout, u
from bws_ffu_font import read_uf
from rebuild_scripts import codec
from verify_native_fonts import verify_blob
from package_release import TITLE, BUILD, IPS_FOLDER, sha

def read_json(name):
    return json.loads((HERE / name).read_text('utf-8'))

def audit_script(original, actual, fields, plans):
    old_commands, old_refs = layout(original, 1)
    new_commands, new_refs = layout(actual, 1)
    _, decode = codec()
    nodes = {}
    for record in fields:
        at = record['header']
        assert at not in nodes
        new_at = record['new_header']
        length = u(actual, new_at + 12)
        assert struct.unpack_from('<III', actual, new_at) == (0, length // 4, 1)
        value = decode(actual[new_at + 16:new_at + 16 + length].rstrip(b'\x00'))
        assert value == record['text']
        nodes[at] = record
    extra_after = {}
    for row in plans:
        extra = len(row['parts']) - len(row['records'])
        if extra > 0:
            anchor = row['records'][-1]['command']
            assert anchor not in extra_after
            extra_after[anchor] = row['parts'][len(row['records']):]
    starts = list(new_commands)
    command_map = {}
    extra_commands = []
    index = 0
    for old_at, (op, nargs, size) in old_commands.items():
        new_at = starts[index]
        assert new_commands[new_at][1] == nargs, (old_at, new_at, op, nargs)
        if not 4096 <= op < 1073741824:
            assert new_commands[new_at][0] == op, (old_at, new_at, op)
        command_map[old_at] = new_at
        index += 1
        for expected in extra_after.get(old_at, []):
            new_at = starts[index]
            assert new_commands[new_at][:2] == (1210, 1)
            node = u(actual, new_at + 12)
            assert node == new_at + 24
            n = u(actual, node + 12)
            assert decode(actual[node + 16:node + 16 + n].rstrip(b'\x00')) == expected
            extra_commands.append(new_at)
            index += 1
    assert index == len(starts)
    old_starts = list(old_commands)
    by_command = defaultdict(list)
    for record in fields:
        by_command[record['command']].append(record)

    def remap(position):
        if position < old_starts[0]:
            return position
        old_at = old_starts[bisect_right(old_starts, position) - 1]
        if position >= old_at + old_commands[old_at][2]:
            return position + len(actual) - len(original)
        result = command_map[old_at] + position - old_at
        for record in by_command[old_at]:
            h = record['header']
            old_end = h + 16 + u(original, h + 12)
            if old_end <= position:
                result += u(actual, record['new_header'] + 12) - u(original, h + 12)
            else:
                assert not h + 16 < position < old_end, ('Interior string reference', position)
        return result
    for record in fields:
        assert remap(record['header']) == record['new_header']
        assert command_map[record['command']] == record['new_command']
    extra_ref_fields = {off + 12 for off in extra_commands}
    assert set(new_refs) - extra_ref_fields == {remap(p) for p in old_refs}
    normalized = bytearray(actual)
    for position in old_refs:
        assert u(actual, remap(position)) == remap(u(original, position))
        struct.pack_into('<I', normalized, remap(position), u(original, position))
    for old_at, (_, _, old_size) in old_commands.items():
        struct.pack_into('<I', normalized, command_map[old_at] + 8, old_size)
    spans = []
    for h, record in nodes.items():
        new_h = record['new_header']
        old_end = h + 16 + u(original, h + 12)
        new_end = new_h + 16 + u(actual, new_h + 12)
        spans.append((new_h, new_end, original[h:old_end]))
    for at in extra_commands:
        spans.append((at, at + new_commands[at][2], b''))
    chunks = []
    at = 0
    for begin, end, replacement in sorted(spans):
        assert begin >= at
        chunks.extend((normalized[at:begin], replacement))
        at = end
    chunks.append(normalized[at:])
    assert b''.join(chunks) == original, 'Unexpected non-text change in packaged script'
    expected_fields = {}
    for row in plans:
        for record, text in zip(row['records'], row['parts']):
            h = record['header']
            if h in expected_fields:
                assert expected_fields[h] == text
            expected_fields[h] = text
        assert ''.join(row['parts']) == row['translation']
        assert re.findall('#[A-Za-z]+\\[[^]]*\\]', row['source']) == re.findall('#[A-Za-z]+\\[[^]]*\\]', row['translation'])
    assert expected_fields == {r['header']: r['text'] for r in fields}
    return {'commands_before': len(old_commands), 'commands_after': len(new_commands), 'refs': len(old_refs), 'physical_fields': len(fields), 'extra_soft_rows': len(extra_commands), 'frozen_groups': len(plans), 'inverse_original_bytes': True}

def main():
    package = read_json('reports/release_package.json')
    archive_path = Path(package['path'])
    assert sha(archive_path) == package['sha256']
    readback = HERE / 'package_readback'
    readback.mkdir(exist_ok=True)
    with zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names))
        assert all((not n.startswith(('/', '\\')) and '\\' not in n and all((p not in ('', '.', '..') for p in n.split('/'))) for n in names))
        sums = {}
        for line in archive.read('SHA256SUMS.txt').decode('utf-8').splitlines():
            digest, member = line.split('  ', 1)
            assert re.fullmatch('[a-f0-9]{64}', digest) and member not in sums
            sums[member] = digest
        assert set(sums) == set(names) - {'SHA256SUMS.txt'}
        manifest = json.loads(archive.read('patch_manifest.json').decode('utf-8'))
        assert manifest['title_id'] == TITLE and manifest['build_id'] == BUILD and (manifest['runtime_tested'] is False)
        allowed = {p['member'] for p in manifest['payloads']}
        assert {n for n in names if n.startswith('atmosphere/')} == allowed
        outputs = {}
        for member, expected in sums.items():
            digest = hashlib.sha256()
            destination = readback / Path(member).name if member in allowed else None
            if destination and destination.exists():
                assert sha(destination) == expected, ('Stale readback output', destination)
                stream = None
            elif destination:
                stream = destination.open('xb')
            else:
                stream = None
            try:
                with archive.open(member) as source:
                    while (chunk := source.read(8 * 1024 * 1024)):
                        digest.update(chunk)
                        if stream:
                            stream.write(chunk)
            finally:
                if stream:
                    stream.close()
            assert digest.hexdigest() == expected, member
            if destination:
                outputs[Path(member).name] = destination
    print('ZIP CRC, paths, manifest and all member hashes PASS', flush=True)
    game_replacements = {p.relative_to(HERE / 'scripts_ready').as_posix(): p for p in (HERE / 'scripts_ready/script').iterdir()}
    font_replacements = {'window/font/' + p.name: p for p in (HERE / 'font_ready').glob('*.ffu')}
    cpk_results = {}
    for name, replacements in (('GAME.cpk', game_replacements), ('SYSTEM.cpk', font_replacements)):
        cpk_results[name] = verify_cpk(HERE / 'resources/CONTENTS' / name, outputs[name], replacements)
    print('Packaged CPK metadata and untouched compressed members PASS', flush=True)
    fields = defaultdict(list)
    for line in (HERE / 'reports/script_field_readback.jsonl').open(encoding='utf-8'):
        row = json.loads(line)
        fields[row['file']].append(row)
    plans = defaultdict(list)
    for line in (HERE / 'reports/layout_frozen.jsonl').open(encoding='utf-8'):
        row = json.loads(line)
        plans[row['file']].append(row)
    totals = Counter()
    archive = CPK(str(outputs['GAME.cpk']))
    entry_map = {r['name']: r for r in archive.entries}
    try:
        for name in sorted(plans):
            data = archive.raw(entry_map[name])
            original = (HERE / 'original_members/GAME' / name).read_bytes()
            result = audit_script(original, data, fields[name], plans[name])
            for key, value in result.items():
                if type(value) == int:
                    totals[key] += value
        _, decode = codec()
        table_count = 0
        tables = read_json('reports/table_layout_frozen.json')
        authored = {(r['file'], r['row'], r['column']): r for r in read_json('reports/table_translations_authored.json')}
        for row in tables:
            blob = archive.raw(entry_map[row['file']])
            count, offset = struct.unpack_from('<II', blob)
            assert offset == 8
            at = 8 + count * 2 + struct.unpack_from('<H', blob, 8 + row['row'] * 2)[0] if row['format'] == 'u16_relative_pool' else row['offset']
            end = blob.index(0, at)
            assert decode(blob[at:end]) == row['translation']
            assert row['translation'].replace('#n', '') == authored[row['file'], row['row'], row['column']]['translation'].replace('#n', '')
            table_count += 1
    finally:
        archive.f.close()
    assert totals['frozen_groups'] == 94941 and totals['extra_soft_rows'] == 9 and (table_count == 1908)
    print('Packaged script inverse, voices/control preservation and table readback PASS', dict(totals), flush=True)
    font_proof = read_json('font_ready/proof.json')
    samples = read_json('previews/font_approval_v1/font_approval_manifest.json')
    characters = set(font_proof['encoding']) | set(font_proof['retained_input_repertoire'])
    font_results = {}
    archive = CPK(str(outputs['SYSTEM.cpk']))
    try:
        font_entries = {r['name']: r for r in archive.entries}
        for name in ('msgfont.ffu', 'sysfont.ffu', 'utf_msgfont.ffu'):
            blob = archive.raw(font_entries['window/font/' + name])
            actual = read_uf(blob)
            original = read_uf((HERE / 'original_members/SYSTEM/window/font' / name).read_bytes())
            assert actual.prefix == original.prefix and actual.footer == original.footer
            assert [g[:2] for g in actual.glyphs[:len(original.glyphs)]] == [g[:2] for g in original.glyphs]
            approved = next((r for r in samples if r['member'] == name))
            sample_blob = Path(approved['sample_ffu']).read_bytes()
            assert hashlib.sha256(sample_blob).hexdigest() == approved['sample_ffu_sha256']
            sample = read_uf(sample_blob)
            for char in approved['sample']:
                code = int.from_bytes(char.encode(approved['scheme']), 'big')
                assert actual.glyphs[actual.mapping[code]] == sample.glyphs[sample.mapping[code]]
            utf8 = name.startswith('utf_')
            keys = []
            for char in sorted(characters):
                raw = char.encode('utf-8') if utf8 else bytes.fromhex(font_proof['encoding'][char]) if char in font_proof['encoding'] else char.encode('cp932')
                keys.append((raw, int.from_bytes(raw, 'big')))
            font_results[name] = verify_blob(blob, keys, utf8)
    finally:
        archive.f.close()
    print('Packaged approved 30 glyphs and all native font lookups PASS', flush=True)
    ips = outputs[BUILD + '.ips'].read_bytes()
    assert ips[:5] == b'IPS32'
    source = (HERE / 'main.flat').read_bytes()
    rebuilt = bytearray(source)
    at = 5
    patches = []
    while ips[at:at + 4] != b'EEOF':
        offset, count = struct.unpack_from('>IH', ips, at)
        at += 6
        value = ips[at:at + count]
        assert count and len(value) == count and (offset >= 256) and (offset - 256 + count <= len(rebuilt))
        rebuilt[offset - 256:offset - 256 + count] = value
        patches.append((offset - 256, value))
        at += count
    assert at + 4 == len(ips) and len(patches) == 14
    native_proof = read_json('reports/tables_native_proof.json')['native']
    assert hashlib.sha256(rebuilt).hexdigest() == native_proof['patched_analysis_sha256']
    for (offset, value), edit in zip(patches, native_proof['literal_edits']):
        assert offset == edit['offset'] and value.hex() == edit['output_hex']
        assert source[offset:offset + len(value)].hex() == edit['source_hex']
        assert value.split(b'\x00', 1)[0].decode('utf-8') == edit['translation']
        rebuilt[offset:offset + len(value)] = source[offset:offset + len(value)]
    assert rebuilt == source
    print('Packaged IPS exact build reconstruction and inverse PASS', flush=True)
    simulation = HERE / 'manual_overlay_simulation'
    assert not simulation.exists()
    simulation.mkdir()
    backup = simulation / 'backup'
    disabled = simulation / 'disabled_patch'
    backup.mkdir()
    disabled.mkdir()
    for record in package['payloads']:
        member = record['member']
        target = (simulation / 'sd' / member).resolve()
        assert simulation.resolve() in target.parents
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.suffix == '.cpk':
            original_path = HERE / 'resources/CONTENTS' / target.name
            shutil.copyfile(original_path, backup / target.name)
            shutil.copyfile(original_path, target)
        shutil.copyfile(outputs[target.name], target)
        assert sha(target) == record['sha256']
        target.rename(disabled / target.name)
        assert not target.exists()
        if target.suffix == '.cpk':
            shutil.copyfile(backup / target.name, target)
            assert sha(target) == sha(HERE / 'resources/CONTENTS' / target.name)
    prior = read_json('reports/prior_accepted_release_baseline.json')
    assert Path(prior['path']).stat().st_size == prior['bytes'] and sha(Path(prior['path'])) == prior['sha256']
    result = {'status': 'STATIC_RELEASE_PASS', 'archive': str(archive_path), 'bytes': archive_path.stat().st_size, 'sha256': sha(archive_path), 'zip_files': len(names), 'manifest_files': len(sums), 'containers': cpk_results, 'scripts': dict(totals), 'table_fields': table_count, 'fonts': font_results, 'approved_glyph_records_identical': 30, 'native_literal_patches': 14, 'isolated_manual_overlay_disable_restore': True, 'previous_accepted_release_preserved': True, 'runtime_tested': False}
    (HERE / 'reports/final_release_verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    package['verified'] = True
    (HERE / 'reports/release_package.json').write_text(json.dumps(package, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print(json.dumps(result, ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()
