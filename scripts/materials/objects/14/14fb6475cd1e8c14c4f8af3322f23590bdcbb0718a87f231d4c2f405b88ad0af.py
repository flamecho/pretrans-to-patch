raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
from chronostasia_format import parse_mes, read_cached_archive_index, read_mes_archive, read_res_archive
from build_static import enc_text
USR = ROOT / 'PSP_GAME/USRDIR'
ARGUMENTS = argparse.ArgumentParser()
ARGUMENTS.add_argument('build', type=Path, nargs='?', default=ROOT / 'build_eboot_ready')
ARGUMENTS.add_argument('--glyph-map', type=Path, default=ROOT / 'glyph_map_eboot_ready.json')
ARGUMENTS.add_argument('--eboot', type=Path, default=ROOT / 'EBOOT.patched_20261201.ELF')
ARGUMENTS.add_argument('--eboot-audit', type=Path, default=ROOT / 'eboot_patch_audit_20261201.json')
ARGUMENTS.add_argument('--prepared', type=Path, default=ROOT / 'translations_prepared.json')
ARGUMENTS.add_argument('--spacing-metric', type=lambda value: int(value, 0))
ARGS = ARGUMENTS.parse_args()
OUT = ARGS.build.resolve()
PREPARED_BYTES = ARGS.prepared.resolve().read_bytes()
PREPARED = json.loads(PREPARED_BYTES.decode('utf-8'))
GLYPH_MAP = {char: tuple(item[:2]) for char, item in json.loads(ARGS.glyph_map.read_text(encoding='utf-8')).items()}

def check(condition, label):
    if not condition:
        raise AssertionError(label)

def main():
    by_file = {}
    for row in PREPARED:
        if row['target'] is not None and row['opcode'] >= 77:
            by_file.setdefault(row['file'], {})[row['offset']] = row['target']
    source = (USR / 'MES.DAT').read_bytes()
    built = (OUT / 'MES.DAT').read_bytes()
    source_entries = {name: (offset, size) for name, offset, size in read_mes_archive(source)}
    built_entries = {name: (offset, size) for name, offset, size in read_mes_archive(built)}
    check(source_entries.keys() == built_entries.keys(), 'MES member names changed')
    errors = []
    text_checked = 0
    commands_checked = 0
    addresses_checked = 0
    for name, (source_offset, source_size) in source_entries.items():
        built_offset, built_size = built_entries[name]
        old = parse_mes(source[source_offset:source_offset + source_size])
        new = parse_mes(built[built_offset:built_offset + built_size])
        if len(old['commands']) != len(new['commands']) or old['ids'] != new['ids']:
            errors.append((name, 'command or id table changed'))
            continue
        for old_cmd, new_cmd in zip(old['commands'], new['commands']):
            commands_checked += 1
            if old_cmd.opcode != new_cmd.opcode:
                errors.append((name, old_cmd.start, 'opcode changed'))
                continue
            expected_target = by_file.get(name, {}).get(old_cmd.start)
            if expected_target is not None:
                text_checked += 1
                expected = enc_text(expected_target, GLYPH_MAP)
                actual = new_cmd.raw[new_cmd.text_start - new_cmd.start:new_cmd.end - new_cmd.start - 1]
                if actual != expected:
                    errors.append((name, old_cmd.start, 'translated bytes mismatch'))
            elif old_cmd.raw != new_cmd.raw:
                errors.append((name, old_cmd.start, 'untranslated command changed'))
        if len(old['addresses']) != len(new['addresses']):
            errors.append((name, 'address table length changed'))
        relocation = {left.start - old['code_base']: right.start - new['code_base'] for left, right in zip(old['commands'], new['commands'])}
        relocation[old['end'] - old['code_base']] = new['end'] - new['code_base']
        for source_address, built_address in zip(old['addresses'], new['addresses']):
            addresses_checked += 1
            expected = source_address & 2147483648 | relocation[source_address & 2147483647]
            if built_address != expected:
                errors.append((name, 'address no longer identifies the same instruction'))
    check(not errors, f'MES verification errors: {errors[:10]}')
    check(len(source_entries) == 172, 'Unexpected source MES member count')
    source_res = (USR / 'RES.DAT').read_bytes()
    built_res = (OUT / 'RES.DAT').read_bytes()
    source_res_entries = {name: (offset, size) for name, offset, size, _ in read_res_archive(source_res)}
    built_res_entries = {name: (offset, size) for name, offset, size, _ in read_res_archive(built_res)}
    check(source_res_entries.keys() == built_res_entries.keys(), 'RES member names changed')
    check(all(((offset - 4) % 64 == 0 for offset, _ in built_res_entries.values())), 'RES members lost native 0x40 alignment')
    check((len(built_res) - 4) % 64 == 0, 'RES final padding lost native 0x40 alignment')
    built_mes_by_name = {name: built[offset:offset + size] for name, (offset, size) in built_entries.items()}
    embedded_errors = []
    unchanged_members = 0
    for name, (offset, size) in source_res_entries.items():
        new_offset, new_size = built_res_entries[name]
        old_payload = source_res[offset:offset + size]
        new_payload = built_res[new_offset:new_offset + new_size]
        if name in built_mes_by_name:
            if new_payload != built_mes_by_name[name]:
                embedded_errors.append(name)
        elif name == 'FONT0.IMG':
            if new_payload != (OUT / 'FONT0.IMG').read_bytes():
                embedded_errors.append(name)
        elif name == 'MES.DAT':
            if read_cached_archive_index(new_payload) != read_mes_archive(built):
                embedded_errors.append(name)
        elif old_payload != new_payload:
            embedded_errors.append(name)
        else:
            unchanged_members += 1
    check(not embedded_errors, f'RES payload mismatch: {embedded_errors}')
    glyph_items = json.loads(ARGS.glyph_map.read_text(encoding='utf-8'))
    pairs = [tuple(item[:2]) for item in glyph_items.values()]
    indices = [item[2] for item in glyph_items.values()]
    check(len(pairs) == len(set(pairs)), 'Duplicate glyph byte pairs')
    check(all((0 <= index < 8836 for index in indices)), 'Glyph index out of range')
    check(len((OUT / 'FONT0.IMG').read_bytes()) == 2041116, 'Unexpected FONT0.IMG size')
    eboot = ARGS.eboot
    eboot_audit = json.loads(ARGS.eboot_audit.read_text(encoding='utf-8'))
    eboot_bytes = eboot.read_bytes()
    check(hashlib.sha256(eboot_bytes).hexdigest() == eboot_audit['patched_elf_sha256'], 'EBOOT audit hash mismatch')
    check(eboot_audit['translation_rows'] >= 165, 'Missing EBOOT translated rows')
    if ARGS.spacing_metric is not None:
        spacing_metric = struct.unpack_from('<i', eboot_bytes, 678540)[0]
        check(spacing_metric == ARGS.spacing_metric, f'Unexpected EBOOT spacing metric: {spacing_metric}')
    print(json.dumps({'mes_members': len(source_entries), 'mes_commands_checked': commands_checked, 'mes_header_address_mappings_checked': addresses_checked, 'translated_mes_records_checked': text_checked, 'prepared_translations_sha256': hashlib.sha256(PREPARED_BYTES).hexdigest(), 'res_members': len(source_res_entries), 'res_unchanged_members_checked': unchanged_members, 'cached_mes_index_entries_checked': len(built_entries), 'res_native_alignment_verified': True, 'glyph_map_count': len(glyph_items), 'glyph_pair_collisions': len(pairs) - len(set(pairs)), 'eboot_translation_rows': eboot_audit['translation_rows'], 'eboot_elf_hash_verified': True, 'spacing_metric': spacing_metric if ARGS.spacing_metric is not None else None, 'errors': 0}, ensure_ascii=False))
if __name__ == '__main__':
    main()
