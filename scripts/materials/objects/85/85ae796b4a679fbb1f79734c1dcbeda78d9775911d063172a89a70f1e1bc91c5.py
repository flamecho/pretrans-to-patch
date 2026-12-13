"""Prototype AOT string redirection without changing any file/heap/table sizes.

Long translated strings occupy proven-unused tails of shortened #US entries.
Their exact existing AOT GOT records and corresponding original IL operands are
redirected. Shared/context-dependent original strings remain deferred.
"""
import _ptp_source_config_c2377310ae as _ptp_config
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import json
import struct
import sys
from build_original_layout_strings import OUT, WORK, SOURCE, EXPECTED_SHA, metadata_streams, encode_us, decode_us
from inspect_actual_aot import decode_value
sys.path.insert(0, str(WORK))
from project import log

def digest(data):
    return hashlib.sha256(data).hexdigest()

def main():
    destination = OUT / 'native_long_strings_candidate'
    assert not (destination / 'prototype_manifest.json').exists()
    source = SOURCE.read_bytes()
    assert digest(source) == EXPECTED_SHA
    safe = json.loads((OUT / 'safe_slot_ledger.json').read_text('utf8'))
    deferred = json.loads((OUT / 'deferred_slot_ledger.json').read_text('utf8'))
    got = json.loads((OUT / 'actual_v67_got_records.json').read_text('utf8'))
    inventory = json.loads((WORK / 'source_ldstr_token_inventory.json').read_text('utf-8-sig'))
    original_native_path = WORK / 'diagnostic_native_source_20261205/MonoAssembliesPSP2.elf'
    native_source = original_native_path.read_bytes()
    assert digest(native_source) == '6970953225a9554f1549df0516dd80df437b473b13db67ea0788c7adfbd93715'
    dll = bytearray((OUT / 'Media/Managed/Assembly-CSharp.dll').read_bytes())
    native = bytearray(native_source)
    us = metadata_streams(source)['#US']
    gaps = []
    for row in safe:
        used = len(encode_us(row['target']))
        start = row['file_offset'] + used
        length = row['allocated_bytes'] - used
        if length:
            assert not any(dll[start:start + length])
            gaps.append({'start': start, 'length': length, 'owner_us_index': row['us_index']})
    got_by_us = defaultdict(list)
    for row in got:
        if row['first_values'][:2] == [17, 0]:
            got_by_us[row['first_values'][2]].append(row)
    candidates = [r for r in deferred if r['reasons'] == ['target_exceeds_original_allocation']]
    largest_needed = max((r['target_encoded_bytes'] for r in candidates))
    auxiliary = []
    if largest_needed > max((g['length'] for g in gaps)):
        donors = [r for r in safe if r['allocated_bytes'] >= largest_needed and any((g['owner_us_index'] != r['us_index'] and g['length'] >= len(encode_us(r['target'])) for g in gaps))]
        donor = min(donors, key=lambda r: (r['allocated_bytes'], len(encode_us(r['target']))))
        gaps = [g for g in gaps if g['owner_us_index'] != donor['us_index']]
        auxiliary.append(dict(donor, targets=[donor['target']], free_original_allocation_after=True, original_allocation_bytes=donor['allocated_bytes']))
    allocations = {}
    redirections = []
    missing = []
    allowed_dll = [(r['file_offset'], r['file_offset'] + r['allocated_bytes']) for r in safe]
    allowed_native = []
    ordered = auxiliary + sorted(candidates, key=lambda r: (-r['target_encoded_bytes'], r['us_index']))
    for row in ordered:
        assert len(row['targets']) == 1
        target = row['targets'][0]
        encoded = encode_us(target)
        if target not in allocations:
            fitting = [g for g in gaps if g['length'] >= len(encoded)]
            if not fitting:
                missing.append(row)
                continue
            gap = min(fitting, key=lambda g: g['length'])
            start = gap['start']
            index = start - us['offset']
            assert 16384 <= index < 536870912
            assert not any(dll[start:start + len(encoded)])
            dll[start:start + len(encoded)] = encoded
            allocations[target] = {'us_index': index, 'file_offset': start, 'bytes': len(encoded), 'owner_original_us_index': gap['owner_us_index']}
            gap['start'] += len(encoded)
            gap['length'] -= len(encoded)
        allocation = allocations[target]
        assert decode_us(dll, allocation['file_offset'])[0] == target
        old_index = row['us_index']
        matches = got_by_us[old_index]
        assert len(matches) == 1, (old_index, len(matches))
        original_got = matches[0]
        p = original_got['file_offset']
        patch_type, p = decode_value(native_source, p)
        image, p = decode_value(native_source, p)
        index_start = p
        actual_index, index_end = decode_value(native_source, p)
        assert (patch_type, image, actual_index) == (17, 0, old_index)
        assert index_end - index_start == 4
        replacement = (allocation['us_index'] | 3221225472).to_bytes(4, 'big')
        native[index_start:index_end] = replacement
        assert decode_value(native, index_start) == (allocation['us_index'], index_end)
        allowed_native.append((index_start, index_end))
        il_changes = []
        for consumer in row['consumers']:
            f = consumer['file_offset']
            assert source[f] == 114
            assert struct.unpack_from('<I', source, f + 1)[0] == 1879048192 + old_index
            struct.pack_into('<I', dll, f + 1, 1879048192 + allocation['us_index'])
            allowed_dll.append((f + 1, f + 5))
            il_changes.append({'method_token': consumer['method_token'], 'il_offset': consumer['il_offset'], 'file_offset': f + 1})
        redirections.append({'original_us_index': old_index, 'source': row['source'], 'target': target, 'new_allocation': allocation, 'got_slot': original_got['got_slot'], 'native_index_file_offset': index_start, 'native_index_bytes': 4, 'planned_fields': row['planned_fields'], 'il_operand_changes': il_changes})
        if row.get('free_original_allocation_after'):
            start = us['offset'] + old_index
            length = row['original_allocation_bytes']
            dll[start:start + length] = bytes(length)
            gaps.append({'start': start, 'length': length, 'owner_us_index': old_index})
    assert not missing, f'Insufficient proven-unused original heap tails: {len(missing)}'
    assert len(dll) == len(source) and len(native) == len(native_source)
    assert metadata_streams(dll) == metadata_streams(source)
    approved_native = bytearray(len(native))
    for start, end in allowed_native:
        approved_native[start:end] = b'\x01' * (end - start)
    native_differences = [i for i, (a, b) in enumerate(zip(native_source, native)) if a != b]
    assert all((approved_native[i] for i in native_differences))
    approved_dll = bytearray(len(dll))
    for start, end in allowed_dll:
        approved_dll[start:end] = b'\x01' * (end - start)
    dll_differences = [i for i, (a, b) in enumerate(zip(source, dll)) if a != b]
    assert all((approved_dll[i] for i in dll_differences))
    redirected = {r['original_us_index']: r for r in redirections}
    safe_by_slot = {r['us_index']: r['target'] for r in safe}
    for consumer in inventory:
        old = consumer['us_index']
        actual_token = struct.unpack_from('<I', dll, consumer['file_offset'] + 1)[0]
        actual = actual_token & 16777215
        expected_index = redirected[old]['new_allocation']['us_index'] if old in redirected else old
        assert actual == expected_index
        expected_text = redirected[old]['target'] if old in redirected else safe_by_slot.get(old, consumer['text'])
        assert decode_us(dll, us['offset'] + actual)[0] == expected_text
    dll_path = destination / 'Media/Managed/Assembly-CSharp.dll'
    elf_path = destination / 'MonoAssembliesPSP2.elf'
    dll_path.parent.mkdir(parents=True, exist_ok=True)
    dll_path.write_bytes(dll)
    elf_path.write_bytes(native)
    assert dll_path.read_bytes() == dll and elf_path.read_bytes() == native
    remaining = [r for r in deferred if r['us_index'] not in redirected]
    report = {'status': 'static_verified_native_long_string_prototype_not_complete_patch', 'dll': str(dll_path), 'dll_sha256': digest(dll), 'dll_bytes': len(dll), 'native_elf': str(elf_path), 'native_elf_sha256': digest(native), 'native_elf_bytes': len(native), 'original_layout_safe_slots': len(safe), 'native_redirected_long_slots': len(candidates), 'auxiliary_safe_slot_relocations': len(auxiliary), 'total_native_redirected_slots': len(redirections), 'native_redirected_planned_fields': sum((len(r['planned_fields']) for r in redirections)), 'new_heap_allocations': len(allocations), 'allocated_unused_tail_bytes': sum((r['bytes'] for r in allocations.values())), 'remaining_original_tail_bytes': sum((r['length'] for r in gaps)), 'remaining_deferred_original_slots': len(remaining), 'remaining_reason_counts': dict(Counter((v for r in remaining for v in r['reasons']))), 'changed_dll_bytes': len(dll_differences), 'changed_native_bytes': len(native_differences), 'all_metadata_tables_headers_sizes_and_mvid_unchanged': True, 'native_changes_only_exact_four_byte_ldstr_indices': True, 'all_original_ldstr_references_verified': len(inventory), 'controls_or_frozen_wording_changed': False, 'self_container_rebuilt': False, 'installed': False, 'runtime_tested': False, 'limitations': ['49 shared/context-conflict slots, four default names and native helper goals still pending.', 'Only source ELF patched; source SELF rebuilt/version locked by parent before deployment.']}
    for name, data in [('native_redirection_ledger.json', redirections), ('remaining_deferred_slot_ledger.json', remaining), ('prototype_manifest.json', report)]:
        (destination / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', 'utf8')
    log(f"原布局长串AOT原型完成：{len(candidates)}个超槽原串及{len(auxiliary)}{_ptp_config.value('text_data_c8920403ff')}")
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
