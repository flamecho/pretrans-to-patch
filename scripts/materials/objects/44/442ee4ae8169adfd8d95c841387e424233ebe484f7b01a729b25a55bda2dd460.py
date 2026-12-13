"""PCSG00580 AKB capacities: preserve stable identities and compiled tag ordinals.

The AKB is a script inventory/allocation plan, not an audio resource or a table
of source byte offsets. The game parses KS again at run time. Its 16-byte label
records retain command ordinals used by branches/read flags. Only allocation
capacities are increased here after a guarded, text-only KS edit.
"""
from pathlib import Path
import argparse
import hashlib
import json
import re
import struct
import zlib
ROOT = Path(__file__).resolve().parent
ORIGINAL_AKB_SHA256 = 'ed4ac7487442ead3c39146e332679707b743167541c2448464c39558384ba7b0'
MESSAGE = re.compile('\\[message\\b([^\\]]*)\\](.*?)\\[/message\\]', re.I | re.S)
TAG = re.compile('\\[(/?\\w+)\\b([^\\]]*)\\]', re.I)
ATTR = re.compile('(\\w+)\\s*=\\s*(?:"([^\\"]*)"|\\x27([^\\x27]*)\\x27|([^\\s\\]]+))')
EVENT = re.compile('^[ \\t]*\\*([^\\s;]+)|\\[(/?\\w+)\\b([^\\]]*)\\]', re.I | re.M)

def require(value, message):
    if not value:
        raise ValueError(message)

def sha256(blob):
    return hashlib.sha256(blob).hexdigest()

def _string(blob, pool, relative):
    offset = pool + relative
    require(pool <= offset < len(blob), 'AKB string pointer outside pool')
    end = blob.find(b'\x00', offset)
    require(end >= offset, 'AKB unterminated string')
    return blob[offset:end].decode('cp932', errors='strict')

def read_akb(blob):
    require(blob[:4] == b'AKB\x00', 'Expected PCSG00580 AKB signature')
    require(len(blob) >= 44, 'Truncated AKB header')
    header = list(struct.unpack_from('<11I', blob))
    require(header[1:5] == [10, 173, 2994, 54948], 'Different AKB source revision/layout')
    files_start = 44 + header[1] * 8
    labels_start = files_start + header[2] * 40
    require(labels_start + header[3] * 16 == header[4], 'AKB region layout differs')
    groups, files, labels = ([], [], [])
    for number in range(header[1]):
        values = struct.unpack_from('<2I', blob, 44 + number * 8)
        name = _string(blob, header[4], values[0])
        require(zlib.crc32(name.encode('cp932')) == values[1], f'AKB group hash differs: {name}')
        groups.append({'name': name, 'values': values})
    for number in range(header[2]):
        offset = files_start + number * 40
        values = list(struct.unpack_from('<10I', blob, offset))
        name = _string(blob, header[4], values[1])
        require(values[0] < header[1], f'AKB invalid group for {name}')
        require(zlib.crc32(name.encode('cp932')) == values[2], f'AKB file hash differs: {name}')
        require(values[3] + values[4] <= header[3], f'AKB labels outside table: {name}')
        files.append({'ordinal': number, 'name': name + '.ks', 'values': values, 'offset': offset})
    for number in range(header[3]):
        offset = labels_start + number * 16
        values = list(struct.unpack_from('<4I', blob, offset))
        name = _string(blob, header[4], values[1])
        require(values[0] < header[2], 'AKB invalid label owner')
        require(zlib.crc32(name.encode('cp932')) == values[2], f'AKB label hash differs: {name}')
        labels.append({'name': name, 'values': values, 'offset': offset})
    require(len({f['name'] for f in files}) == len(files), 'Duplicate AKB filenames')
    for number, entry in enumerate(files):
        values = entry['values']
        require(all((l['values'][0] == number for l in labels[values[3]:values[3] + values[4]])), f"AKB label ownership differs: {entry['name']}")
    expected_maxima = [max((f['values'][j] for f in files)) for j in (5, 6, 7, 8, 9, 4)]
    require(header[5:] == expected_maxima, 'AKB header capacities do not equal file maxima')
    return {'header': header, 'groups': groups, 'files': files, 'labels': labels}

def _attrs(text):
    return [(m[1].lower(), next((v for v in m.groups()[1:] if v is not None))) for m in ATTR.finditer(text)]

def script_structure(blob):
    require(b'\x00' not in blob.rstrip(b'\x00'), 'KS contains embedded NUL')
    source = blob.rstrip(b'\x00').decode('cp932', errors='strict')
    source = re.sub('(?m)^[ \\t]*;[^\\r\\n]*', lambda m: ' ' * len(m[0]), source)
    messages = list(MESSAGE.finditer(source))
    require(len(messages) == len(re.findall('\\[message\\b', source, re.I)), 'Unbalanced MESSAGE blocks')
    inline = [[(m[1].lower(), _attrs(m[2])) for m in TAG.finditer(message[2])] for message in messages]
    outer = MESSAGE.sub(lambda m: '[message' + m[1] + ']', source)
    labels, commands, command_count = ([], [], 0)
    for event in EVENT.finditer(outer):
        if event[1] is not None:
            labels.append({'name': event[1].lower(), 'commands': 0})
            continue
        tag = event[2].lower()
        require(not tag.startswith('/'), 'Orphan closing top-level tag')
        attrs = _attrs(event[3])
        guarded_attrs = [(key, '<DISPLAY>' if (tag, key) in {('message', 'name'), ('select', 'word')} else value) for key, value in attrs]
        commands.append((tag, guarded_attrs))
        command_count += 1
        if labels:
            labels[-1]['commands'] += 1
    return {'labels': labels, 'commands': commands, 'inline': inline, 'counts': [len(labels), command_count, sum(map(len, inline)), sum((len(_attrs(m[2])) for m in TAG.finditer(source)))], 'message_count': len(messages), 'text_atom_capacity_bound': len(messages) + 2 * sum(map(len, inline)), 'string_capacity_unit_bound': len(blob)}

def script_name_map(named_index):
    result = {}
    for row in named_index:
        if row['pack_id'] == 0 and row['filename'].upper().endswith('.KS'):
            name = row['full'].lower()
            require(name not in result, f'Duplicate KS basename: {name}')
            result[name] = row['member_index']
    require(len(result) == 173, 'Expected all 173 KS files, including unchanged test scripts')
    return result

def rebuild_akb(original_akb, patched_scripts, original_scripts=None, named_index=None):
    """Return (AKB bytes, report); scripts maps are keyed by QPI member index.

    patched_scripts may contain only changed scripts. Original bytes and all
    identities must be supplied, enabling rejection of structural changes.
    """
    require(sha256(original_akb) == ORIGINAL_AKB_SHA256, 'Original AKB source revision hash differs')
    if original_scripts is None:
        original_scripts = {int(p.stem): p.read_bytes() for p in (ROOT / 'analysis/unpacked/KS').glob('*.bin') if p.stem != '0001'}
    if named_index is None:
        named_index = json.loads((ROOT / 'analysis/named-resource-index.json').read_text(encoding='utf-8'))
    parsed = read_akb(original_akb)
    names = script_name_map(named_index)
    require(set(names) == {e['name'] for e in parsed['files']}, 'AKB/NMB filename coverage differs')
    changed = []
    output = bytearray(original_akb)
    allowed = set()
    source_verified = 0
    for entry in parsed['files']:
        index = names[entry['name']]
        require(index in original_scripts, f"Missing original script {entry['name']}")
        old_blob = original_scripts[index]
        new_blob = patched_scripts.get(index, old_blob)
        old = script_structure(old_blob)
        values = entry['values']
        require(old['counts'] == values[4:8], f"Source AKB/file counts differ: {entry['name']}")
        expected_labels = parsed['labels'][values[3]:values[3] + values[4]]
        require(old['labels'] == [{'name': l['name'], 'commands': l['values'][3]} for l in expected_labels], f"Source AKB/KS label or command ordinal differs: {entry['name']}")
        require(values[8] <= old['text_atom_capacity_bound'], f"Unexpected source atom bound: {entry['name']}")
        source_verified += 1
        if new_blob == old_blob:
            continue
        new = script_structure(new_blob)
        require(new['labels'] == old['labels'], f"Label/command ordinal edit: {entry['name']}")
        require(new['commands'] == old['commands'], f"Non-display command/attribute edit: {entry['name']}")
        require(new['inline'] == old['inline'], f"Inline tag/attribute edit: {entry['name']}")
        require(new['counts'] == old['counts'], f"KS semantic counts changed: {entry['name']}")
        require(new['message_count'] == old['message_count'], f"MESSAGE count changed: {entry['name']}")
        text_cap = max(values[8], new['text_atom_capacity_bound'])
        pool_cap = max(values[9], new['string_capacity_unit_bound'])
        for field, value in ((8, text_cap), (9, pool_cap)):
            require(value < 268435456, 'KS allocation bound is unreasonable')
            offset = entry['offset'] + field * 4
            struct.pack_into('<I', output, offset, value)
            allowed.update(range(offset, offset + 4))
            entry['values'][field] = value
        changed.append({'qpi_index': index, 'name': entry['name'], 'old_script_sha256': sha256(old_blob), 'new_script_sha256': sha256(new_blob), 'original_bytes': len(old_blob), 'patched_bytes': len(new_blob), 'text_atoms_capacity_before': struct.unpack_from('<I', original_akb, entry['offset'] + 32)[0], 'text_atoms_capacity_after': text_cap, 'pool_units_before': struct.unpack_from('<I', original_akb, entry['offset'] + 36)[0], 'pool_units_after': pool_cap, 'native_utf8_pool_bytes': 3 * (pool_cap + 1)})
    for header_field, file_field in ((8, 8), (9, 9)):
        new_max = max((e['values'][file_field] for e in parsed['files']))
        struct.pack_into('<I', output, header_field * 4, new_max)
        allowed.update(range(header_field * 4, header_field * 4 + 4))
    result = bytes(output)
    final = read_akb(result)
    require(len(result) == len(original_akb), 'AKB length unexpectedly changed')
    differences = [i for i, pair in enumerate(zip(original_akb, result)) if pair[0] != pair[1]]
    require(all((i in allowed for i in differences)), 'AKB has a non-capacity byte edit')
    require(final['labels'] == parsed['labels'] and final['groups'] == parsed['groups'], 'AKB stable indexes changed')
    report = {'title_id': 'PCSG00580', 'runtime_tested': False, 'source_scripts_validated': source_verified, 'source_akb_sha256': sha256(original_akb), 'patched_akb_sha256': sha256(result), 'akb_size': len(result), 'changed_script_count': len(changed), 'changed_scripts': changed, 'changed_byte_count': len(differences), 'labels_and_command_ordinals_unchanged': True, 'string_pool_policy': 'Conservative capacity, not inferred source-byte offsets. Preserve capacities for byte-identical scripts; changed scripts reserve at least the full CP932 file byte length, and native constructor applies *3 for UTF-8.', 'evidence': {'loader': '0x81017fd2 calls 0x81015bde; that reader resolves group/file/label string offsets only, not script byte offsets.', 'allocation': '0x81017a90 obtains the 40-byte file entry. +0x10..+0x24 supply capacities+1 to 0x810480f6. +0x24 becomes the string unit count and 0x81048120 multiplies it by3, 0x81048334 allocates the pool.', 'append': '0x81047b4a/0x81047bb0/0x81047c76/0x81047e08 obtain pool+used; string copies increment used separately. Capacity is allocation-only, not text identity or a branch offset.', 'semantic': 'All 173 original KS files match AKB label count, top-level command count, inline count and attribute count; all 2994 label names and their command counts match exactly.'}}
    return (result, report)

def rebuild_from_folder(patched_folder, output=None, report_path=None, root=ROOT):
    root = Path(root)
    source_dir = root / 'analysis/unpacked/KS'
    original = {int(p.stem): p.read_bytes() for p in source_dir.glob('*.bin') if p.stem != '0001'}
    patched = {int(p.stem): p.read_bytes() for p in Path(patched_folder).glob('*.bin') if p.stem != '0001'}
    names = json.loads((root / 'analysis/named-resource-index.json').read_text(encoding='utf-8'))
    blob, report = rebuild_akb((source_dir / '0001.bin').read_bytes(), patched, original, names)
    if output is not None:
        Path(output).parent.mkdir(parents=True, exist_ok=True)
        Path(output).write_bytes(blob)
    if report_path is not None:
        Path(report_path).parent.mkdir(parents=True, exist_ok=True)
        Path(report_path).write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return (blob, report)

def verify_akb(original_akb, patched_akb, patched_scripts, original_scripts=None, named_index=None):
    """Independently check staged/package AKB capacity edits against KS bytes."""
    require(sha256(original_akb) == ORIGINAL_AKB_SHA256, 'Original AKB source revision hash differs')
    if original_scripts is None:
        original_scripts = {int(p.stem): p.read_bytes() for p in (ROOT / 'analysis/unpacked/KS').glob('*.bin') if p.stem != '0001'}
    if named_index is None:
        named_index = json.loads((ROOT / 'analysis/named-resource-index.json').read_text(encoding='utf-8'))
    old, new = (read_akb(original_akb), read_akb(patched_akb))
    require(len(original_akb) == len(patched_akb), 'Staged AKB length changed')
    require(old['groups'] == new['groups'] and old['labels'] == new['labels'], 'Staged AKB identities or labels changed')
    require(old['header'][:8] == new['header'][:8] and old['header'][10] == new['header'][10], 'Staged AKB non-text header changed')
    names = script_name_map(named_index)
    allowed_bytes = set(range(32, 40))
    changed_count = 0
    for before, after in zip(old['files'], new['files']):
        require(before['name'] == after['name'], 'Staged AKB file identity changed')
        require(before['values'][:8] == after['values'][:8], 'Staged AKB file identities/semantic counts changed')
        index = names[before['name']]
        source = original_scripts[index]
        staged = patched_scripts.get(index, source)
        original_structure = script_structure(source)
        staged_structure = script_structure(staged)
        for key in ('labels', 'commands', 'inline', 'counts', 'message_count'):
            require(original_structure[key] == staged_structure[key], f"Staged KS structure changed: {before['name']} / {key}")
        if staged == source:
            require(after['values'] == before['values'], 'Unchanged KS has changed AKB file capacities')
            continue
        changed_count += 1
        require(after['values'][8] >= max(before['values'][8], staged_structure['text_atom_capacity_bound']), f"Staged text-atom capacity too small: {before['name']}")
        require(after['values'][9] >= max(before['values'][9], len(staged)), f"Staged string capacity too small: {before['name']}")
        allowed_bytes.update(range(after['offset'] + 32, after['offset'] + 40))
    differences = [i for i, pair in enumerate(zip(original_akb, patched_akb)) if pair[0] != pair[1]]
    require(all((i in allowed_bytes for i in differences)), 'Staged AKB has an unexpected edited byte')
    return {'valid': True, 'runtime_tested': False, 'script_count': len(new['files']), 'label_count': len(new['labels']), 'changed_script_count': changed_count, 'changed_byte_count': len(differences), 'sha256': sha256(patched_akb)}
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('patched_folder', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    _, report = rebuild_from_folder(args.patched_folder, args.output, args.report)
    print(json.dumps({k: report[k] for k in ('source_scripts_validated', 'changed_script_count', 'changed_byte_count', 'patched_akb_sha256')}, ensure_ascii=False))
