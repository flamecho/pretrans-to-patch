"""Independently check the 152-record AOT prototype, then build its C0 probe.

This version-locked diagnostic is incomplete: shared strings, default names,
native width/history behavior and actual startup still require further work.
"""
from pathlib import Path
import json
import struct
from build_yamanote_module_fself import WORK, SOURCE_ELF, build, bounded_read, require, sha, actual_differences
OUT = Path(__file__).resolve().parent
AOT = WORK / 'diagnostic_aot_v67_20261205'
PROTOTYPE = AOT / 'native_long_strings_candidate'
EXPECTED_TARGET_SHA = 'cd0ea9400a0f96eacba396ad988e1c14a52ce751faa4aa8ebcc880b11fb4c090'
EXPECTED_DLL_SHA = 'd43e8f5b592efdc064b4ddfdf65947566f695a1ff2008ca1ff6ad45452cd8246'

def decode(data, offset):
    require(0 <= offset < len(data), 'Compressed integer outside input')
    first = data[offset]
    if first < 128:
        size, value = (1, first)
    elif first < 192:
        size = 2
        require(offset + size <= len(data), 'Truncated 2-byte integer')
        value = int.from_bytes(data[offset:offset + size], 'big') & 16383
    elif first != 255:
        size = 4
        require(offset + size <= len(data), 'Truncated 4-byte integer')
        value = int.from_bytes(data[offset:offset + size], 'big') & 536870911
    else:
        size = 5
        require(offset + size <= len(data), 'Truncated 5-byte integer')
        value = int.from_bytes(data[offset + 1:offset + size], 'big', signed=True)
    return (value, offset + size)

def main():
    original = bounded_read(SOURCE_ELF)
    target_path = PROTOTYPE / 'MonoAssembliesPSP2.elf'
    target = bounded_read(target_path)
    require(sha(target) == EXPECTED_TARGET_SHA, 'Unexpected prototype ELF hash')
    dll_path = PROTOTYPE / 'Media/Managed/Assembly-CSharp.dll'
    dll = bounded_read(dll_path)
    require(sha(dll) == EXPECTED_DLL_SHA, 'Unexpected prototype DLL hash')
    manifest_path = PROTOTYPE / 'prototype_manifest.json'
    ledger_path = PROTOTYPE / 'native_redirection_ledger.json'
    manifest = json.loads(manifest_path.read_text('utf-8'))
    ledger = json.loads(ledger_path.read_text('utf-8'))
    records = json.loads((AOT / 'actual_v67_got_records.json').read_text('utf-8'))
    got_by_slot = {r['got_slot']: r for r in records}
    require(len(ledger) == 152 and len({r['got_slot'] for r in ledger}) == 152, 'Unexpected or duplicate redirection records')
    require(manifest['native_elf_sha256'] == EXPECTED_TARGET_SHA and manifest['dll_sha256'] == EXPECTED_DLL_SHA, 'Manifest hash mismatch')
    ranges = []
    proof = []
    for row in ledger:
        got = got_by_slot[row['got_slot']]
        cursor = got['file_offset']
        record_start = cursor
        old_type, cursor = decode(original, cursor)
        old_image, cursor = decode(original, cursor)
        index_start = cursor
        old_index, index_end = decode(original, cursor)
        new_type, cursor = decode(target, record_start)
        new_image, cursor = decode(target, cursor)
        new_index, new_end = decode(target, cursor)
        require((old_type, old_image, old_index) == (17, 0, row['original_us_index']), 'Source GOT record mismatch')
        require(got['first_values'][:3] == [17, 0, old_index], 'Source GOT inventory mismatch')
        require((new_type, new_image, new_index) == (17, 0, row['new_allocation']['us_index']), 'Patched GOT record mismatch')
        require(row['native_index_file_offset'] == index_start and row['native_index_bytes'] == 4 and (index_end == new_end == index_start + 4), 'LDSTR index range or encoded width mismatch')
        require(original[record_start:index_start] == target[record_start:index_start], 'GOT patch type/image bytes changed')
        new_offset = row['new_allocation']['file_offset']
        size, text_at = decode(dll, new_offset)
        require(1 <= size <= row['new_allocation']['bytes'] and text_at + size <= len(dll), 'New user string outside allocation')
        require(dll[text_at:text_at + size - 1].decode('utf-16-le') == row['target'], 'New DLL user-string text mismatch')
        require(text_at + size - new_offset == row['new_allocation']['bytes'], 'New user-string allocation length mismatch')
        for change in row['il_operand_changes']:
            offset = change['file_offset']
            require(dll[offset - 1] == 114 and struct.unpack_from('<I', dll, offset)[0] == 1879048192 + new_index, 'Corresponding IL LDSTR token mismatch')
        ranges.append((index_start, index_end))
        proof.append({'got_slot': row['got_slot'], 'source_record_offset': record_start, 'index_offset': index_start, 'index_bytes': 4, 'patch_type': old_type, 'image': old_image, 'old_us_index': old_index, 'new_us_index': new_index, 'before': original[index_start:index_end].hex(), 'after': target[index_start:index_end].hex(), 'target_string_and_il_operands_verified': True})
    ranges.sort()
    require(all((a[1] <= b[0] for a, b in zip(ranges, ranges[1:]))), 'Overlapping native indices')
    spans = actual_differences(original, target)
    changed_bytes = sum((end - start for start, end in spans))
    require(changed_bytes == 441, 'Unexpected total native changes')
    require(all((any((left <= start < end <= right for left, right in ranges)) for start, end in spans)), 'Native changes outside exact ledger index ranges')
    audit_path = OUT / 'native_long_strings_independent_prepack_audit.json'
    require(not audit_path.exists(), 'Refusing to overwrite an audit')
    audit = {'status': 'STATIC_VERIFIED_INCOMPLETE_NATIVE_PROTOTYPE', 'input_manifest': str(manifest_path), 'input_manifest_sha256': sha(manifest_path.read_bytes()), 'input_ledger': str(ledger_path), 'input_ledger_sha256': sha(ledger_path.read_bytes()), 'input_native_sha256': sha(target), 'input_dll_sha256': sha(dll), 'records_verified': len(proof), 'changed_native_bytes': changed_bytes, 'allowed_exact_index_bytes': sum((end - start for start, end in ranges)), 'type17_image0_and_original_new_index_verified': True, 'dll_target_strings_and_il_ldstr_verified': True, 'actual_native_changes_contained_in_ledger_indices': True, 'records': proof, 'runtime_tested': False, 'bootability_verified': False, 'limitations': manifest['limitations']}
    with audit_path.open('x', encoding='utf-8') as handle:
        json.dump(audit, handle, ensure_ascii=False, indent=2)
        handle.write('\n')
    build(target_path, OUT / 'MonoAssembliesPSP2_native_long_strings_probe.suprx', OUT / 'MonoAssembliesPSP2_native_long_strings_probe.suprx.json', ranges)
if __name__ == '__main__':
    main()
