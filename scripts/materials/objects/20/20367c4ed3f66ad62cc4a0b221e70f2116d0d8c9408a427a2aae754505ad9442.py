"""Read candidate bytes independently against the original FD source ledger."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2377310ae as _ptp_config
from collections import defaultdict
import hashlib
import re
import struct
from fd_common import ROOT, OLD, DURABLE, load, save, sha, log
from native_audit import decode, u32
from build_native_ui import metadata_streams, decode_us

def verify(dll_path=None, elf_path=None, label='build'):
    folder = ROOT / 'native_ui'
    dll_path = dll_path or folder / 'Media/Managed/Assembly-CSharp.dll'
    elf_path = elf_path or folder / 'MonoAssembliesPSP2.elf'
    dll, native = (dll_path.read_bytes(), elf_path.read_bytes())
    source_dll = (OLD / 'dec/Media/Managed/Assembly-CSharp.dll').read_bytes()
    source_native = (ROOT / 'native_source/MonoAssembliesPSP2.elf').read_bytes()
    original = metadata_streams(source_dll)
    assert metadata_streams(dll) == original and len(dll) == len(source_dll)
    us = original['#US']['offset']
    for name, row in original.items():
        if name != '#US':
            a, b = (row['offset'], row['offset'] + row['size'])
            assert dll[a:b] == source_dll[a:b]
    audit = load(ROOT / 'aot_audit.json')
    assert len(native) == len(source_native)
    headers = [struct.unpack_from('<8I', native, 52 + 32 * i) for i in range(5)]
    assert headers == [tuple(row) for row in audit['program_headers']]
    got = {r['got_slot']: r for r in load(ROOT / 'aot_got_records.json')}
    tables = load(ROOT / 'aot_offset_tables.json')
    inventory = load(ROOT / 'source_ldstr_inventory.json')
    source_by_location = {(r['method_token'], r['il_offset']): r for r in inventory}
    maps = load(ROOT / 'aot_native_consumers.json')
    literals = {(r['method_token'], r['il_offset']): r for m in maps if m['exact_sequence_match'] for r in m['loads']}
    redirects = {(r['method_token'], r['il_offset']): r for r in load(folder / 'redirected_literals.json')}
    plan = load(ROOT / 'managed_plan.json')
    planned_locations = {(r['method_token'], r['il_offset']) for r in plan}
    retired = {r['us_index']: r for r in load(folder / 'retired_private_heap_allocations.json')}
    source_us = {index: decode_us(source_dll, us + index) for index in {r['us_index'] for r in inventory}}
    assert not load(ROOT / 'source_metadata_lock.json')['external_legacy_references']
    for index, record in retired.items():
        original_text, capacity = decode_us(source_dll, us + index)
        assert record['offset'] == us + index and record['capacity'] == capacity and (record['source'] == original_text)
        refs = [r for r in inventory if r['us_index'] == index]
        assert refs and all((re.match('^Sqt\\.tips(?:_|$)', r['owner']) for r in refs))
        assert all(((r['method_token'], r['il_offset']) not in planned_locations for r in refs))
        for other, (_, length) in source_us.items():
            if other == index:
                continue
            assert not (index < other + length and other < index + capacity)
    initializers = {}
    for token in {r['method_token'] for r in plan}:
        p = audit['blob_file_offset'] + tables['method_info_offsets']['offsets'][(token & 16777215) - 1]
        cls, p = decode(native, p)
        original_class, original_p = decode(source_native, audit['blob_file_offset'] + tables['method_info_offsets']['offsets'][(token & 16777215) - 1])
        assert cls == original_class
        if cls:
            image, p = decode(native, p)
            original_image, original_p = decode(source_native, original_p)
            assert image == original_image
        count, p = decode(native, p)
        old_count, original_p = decode(source_native, original_p)
        slots, old_slots = ([], [])
        for _ in range(count):
            slot, p = decode(native, p)
            assert slot in got
            slots.append(slot)
        for _ in range(old_count):
            slot, original_p = decode(source_native, original_p)
            old_slots.append(slot)
        assert p == original_p and set(old_slots) <= set(slots)
        initializers[token] = set(slots)
    defaults = 0
    for row in plan:
        location = (row['method_token'], row['il_offset'])
        if row.get('source_op', 'ldstr') == 'ldstr':
            f = source_by_location[location]['file_offset']
            literal = literals[location]['literal_file_offset']
        else:
            redirect = redirects[location]
            f, literal = (redirect['dll_file_offset'], redirect['literal_file_offset'])
            assert source_dll[f] == 126 and row['target'] == '千寻'
            assert u32(native, redirect['native_load_to_move_file_offset']) == 3785367553
            defaults += 1
        assert dll[f] == 114
        index = u32(dll, f + 1) & 16777215
        assert decode_us(dll, us + index)[0] == row['target']
        address = u32(native, literal)
        assert (address - audit['got_base']) % 4 == 0
        slot = (address - audit['got_base']) // 4
        assert slot in initializers[row['method_token']]
        p = got[slot]['file_offset']
        typ, p = decode(native, p)
        image, p = decode(native, p)
        native_index, p = decode(native, p)
        assert (typ, image, native_index) == (17, 0, index)
    assert defaults == 4 and len(plan) == 3043
    untouched = retired_sites = 0
    for row in inventory:
        if (row['method_token'], row['il_offset']) in planned_locations:
            continue
        f = row['file_offset']
        assert dll[f:f + 5] == source_dll[f:f + 5]
        if row['us_index'] in retired:
            assert re.match('^Sqt\\.tips(?:_|$)', row['owner'])
            retired_sites += 1
        else:
            assert decode_us(dll, us + row['us_index'])[0] == row['text']
            untouched += 1
    for kind, before, after in [('dll', source_dll, dll), ('elf', source_native, native)]:
        mask = bytearray(len(before))
        for a, b in load(folder / f'allowed_{kind}_ranges.json'):
            mask[a:b] = b'\x01' * (b - a)
        assert all((old == new or mask[i] for i, (old, new) in enumerate(zip(before, after))))
    reloc = headers[2]
    checked, dual_base_checks = (0, 0)
    redirected_sources = {row['literal_file_offset']: row for row in redirects.values()}
    for p in range(reloc[1], reloc[1] + reloc[4], 12):
        bits, addend, relative = struct.unpack_from('<III', native, p)
        old_bits, old_addend, old_relative = struct.unpack_from('<III', source_native, p)
        assert bits == old_bits and relative == old_relative
        form, target, code, source = (bits & 15, bits >> 4 & 15, bits >> 8 & 255, bits >> 16 & 15)
        if form != 0 or code != 2:
            assert addend == old_addend
            continue
        f = headers[source][1] + relative
        address = u32(native, f)
        assert address == headers[target][2] + addend & 4294967295
        if addend != old_addend:
            assert f in redirected_sources and redirected_sources[f]['relocation_record_file_offset'] == p
        for delta in [19087360, 54878208]:
            reconstructed = headers[target][2] + delta + addend & 4294967295
            assert reconstructed == address + delta & 4294967295
            dual_base_checks += 1
        checked += 1
    assert checked == audit['abs32_records_checked'] == 251200
    result = {'status': 'PASS_INDEPENDENT_FD_UI_AOT_AND_RELOCATION_READBACK', 'label': label, 'dll_sha256': sha(dll_path), 'elf_sha256': sha(elf_path), 'ui_fields': len(plan), 'glossary_fields': sum((r.get('field') in ('word', 'explain') for r in plan)), 'default_name_initializers': defaults, 'unchanged_unplanned_ldstr_sites': untouched, 'retired_root_only_ldstr_sites': retired_sites, 'retired_private_heap_allocations': len(retired), 'all_active_unplanned_literal_text_and_all_unplanned_il_unchanged': True, 'original_method_initializer_targets_retained': True, 'initializer_record_extents_preserved': True, 'metadata_tables_and_guid_identical': True, 'abs32_records_checked': checked, 'dual_load_base_reconstructions': dual_base_checks, 'new_methods_or_external_helpers': 0, 'runtime_tested': False}
    save(folder / f'independent_verification_{label}.json', result)
    save(DURABLE / f'原布局UI与AOT_独立回读_{label}.json', result)
    log(f"{_ptp_config.value('text_data_fbace9cc74')}")
    return result
if __name__ == '__main__':
    print(verify())
