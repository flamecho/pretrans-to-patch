"""Independent readback of written DLL/ELF UI fields and loader fixups."""
import _ptp_source_config_c2377310ae as _ptp_config
from collections import defaultdict
import hashlib
import json
import struct
import sys
from project import WORK, DURABLE, save, sha, log
ROOT = WORK / 'diagnostic_aot_v67_20261205'
OUT = WORK / 'revision_ui_outline_20261205/complete_native_ui_v3'

def integer(b, p):
    first = b[p]
    if first < 128:
        return (first, p + 1)
    if first < 192:
        return ((first & 63) << 8 | b[p + 1], p + 2)
    if first != 255:
        return ((first & 31) << 24 | int.from_bytes(b[p + 1:p + 4], 'big'), p + 4)
    return (int.from_bytes(b[p + 1:p + 5], 'big', signed=True), p + 5)

def user_string(b, offset):
    n, p = integer(b, offset)
    assert n > 0 and n % 2 == 1
    return b[p:p + n - 1].decode('utf-16le')

def word(b, p):
    return int.from_bytes(b[p:p + 4], 'little')

def main():
    target = OUT / 'independent_ui_verification.json'
    assert not target.exists(), 'Keep earlier verifier results.'
    sys.path.insert(0, str(ROOT))
    from build_original_layout_strings import metadata_streams
    original = (WORK / 'dec/Media/Managed/Assembly-CSharp.dll').read_bytes()
    original_native = (WORK / 'diagnostic_native_source_20261205/MonoAssembliesPSP2.elf').read_bytes()
    dll = (OUT / 'Media/Managed/Assembly-CSharp.dll').read_bytes()
    native = (OUT / 'MonoAssembliesPSP2.elf').read_bytes()
    assert len(original) == len(dll) == 2797056 and len(native) == len(original_native) == 35212728
    metadata = metadata_streams(original)
    assert metadata_streams(dll) == metadata
    us = metadata['#US']['offset']
    for name, span in metadata.items():
        if name != '#US':
            a, b = (span['offset'], span['offset'] + span['size'])
            assert dll[a:b] == original[a:b], name
    headers = [struct.unpack_from('<8I', native, 52 + 32 * i) for i in range(5)]
    assert native[:224] == original_native[:224]

    def fileoff(va):
        for typ, start, address, _, size, _, _, _ in headers:
            if typ == 1 and address <= va < address + size:
                return start + va - address
        raise ValueError(hex(va))
    info = json.loads((ROOT / 'actual_v67_tables.json').read_text('utf-8'))
    base = word(native, fileoff(int(info['symbols']['mono_aot_got_addr'], 16) - 18395136))
    blob = fileoff(int(info['symbols']['blob'], 16) - 18395136)
    got = json.loads((ROOT / 'actual_v67_got_records.json').read_text('utf-8'))

    def got_index(slot):
        assert 0 <= slot < len(got)
        p = got[slot]['file_offset']
        kind, p = integer(native, p)
        image, p = integer(native, p)
        index, p = integer(native, p)
        assert (kind, image) == (17, 0), (slot, kind, image)
        return index
    methodinfo = {r['method_token']: r for r in json.loads((ROOT / 'actual_v67_planned_method_consumers.json').read_text('utf-8'))}
    initsets = {}
    native_mask = bytearray(len(native))
    dll_mask = bytearray(len(dll))
    dll_mask[us:us + metadata['#US']['size']] = b'\x01' * metadata['#US']['size']

    def allow(mask, start, end):
        assert 0 <= start < end <= len(mask)
        mask[start:end] = b'\x01' * (end - start)
    for token, m in methodinfo.items():
        start = blob + m['method_info_blob_offset']
        a, p = integer(original_native, start)
        b, q = integer(native, start)
        assert a == b
        if a:
            a, p = integer(original_native, p)
            b, q = integer(native, q)
            assert a == b
        assert p == q
        count0, p = integer(original_native, p)
        count1, q = integer(native, q)
        s0 = []
        s1 = []
        for _ in range(count0):
            v, p = integer(original_native, p)
            s0.append(v)
        for _ in range(count1):
            v, q = integer(native, q)
            s1.append(v)
        assert p == q and s0 == m['got_slots'] and (set(s0) <= set(s1)), m['method']
        initsets[token] = set(s1)
        allow(native_mask, start, p)
    inventory = json.loads((WORK / 'source_ldstr_token_inventory.json').read_text('utf-8-sig'))
    source_by_loc = {(r['method_token'], r['il_offset']): r for r in inventory}
    bymethod = defaultdict(list)
    for r in inventory:
        bymethod[r['method_token']].append(r)
    maps = json.loads((WORK / 'revision_ui_outline_20261205/planned_native_literal_loads_v2.json').read_text('utf-8'))
    loads = {(r['method_token'], r['il_offset']): r for m in maps for r in m['loads']}
    redirects = json.loads((OUT / 'redirected_display_fields.json').read_text('utf-8'))
    redirect_by_loc = {(r['method_token'], r['il_offset']): r for r in redirects}
    for r in redirects:
        p = r['literal_file_offset']
        rr = r['relocation_record_file_offset']
        bits, addend, offset = struct.unpack_from('<III', native, rr)
        assert bits == 528 and headers[0][1] + offset == p
        assert word(native, p) == headers[1][2] + addend == base + r['got_slot'] * 4
        allow(native_mask, p, p + 4)
        allow(native_mask, rr + 4, rr + 8)
        if 'native_field_value_load_replaced_by_move_file_offset' in r:
            f = r['native_field_value_load_replaced_by_move_file_offset']
            assert word(original_native, f) == 3851493376 and word(native, f) == 3785367553
            allow(native_mask, f, f + 4)
    long = json.loads((ROOT / 'native_long_strings_candidate/native_redirection_ledger.json').read_text('utf-8'))
    for r in long:
        p = r['native_index_file_offset']
        allow(native_mask, p, p + 4)
    private = json.loads((WORK / 'revision_ui_outline_20261205/legacy_tips_private_string_slots.json').read_text('utf-8'))
    private_slots = {r['got_slot'] for r in private}
    borrowed = json.loads((OUT / 'borrowed_legacy_got_records.json').read_text('utf-8'))
    assert len({r['got_slot'] for r in borrowed}) == len(borrowed) == 53
    for r in borrowed:
        assert r['got_slot'] in private_slots
        assert got_index(r['got_slot']) == r['new_us_index']
        assert user_string(dll, us + r['new_us_index']) == r['new_text']
        p = r['record_index_file_offset']
        allow(native_mask, p, p + 4)
    graph = json.loads((WORK / 'revision_ui_outline_20261205/legacy_tips_static_references.json').read_text('utf-8'))
    assert not graph['references']
    plan = json.loads((WORK / 'managed_layout_plan.json').read_text('utf-8'))
    covered = []
    for r in plan:
        key = (r['method_token'], r['il_offset'])
        default = r.get('source_op', 'ldstr') != 'ldstr'
        if not default:
            f = source_by_loc[key]['file_offset']
            literal = loads[key]['literal_file_offset']
            assert original[f] == 114
            allow(dll_mask, f + 1, f + 5)
        else:
            src = bymethod[key[0]][0]
            f = src['file_offset'] - src['il_offset'] + key[1]
            assert original[f] == 126 and key[1] == 61
            allow(dll_mask, f, f + 5)
            literal = redirect_by_loc[key]['literal_file_offset']
            for il in (86, 111):
                q = f + il - key[1]
                assert dll[q:q + 5] == original[q:q + 5]
        assert dll[f] == 114
        index = word(dll, f + 1) & 16777215
        assert word(dll, f + 1) >> 24 == 112
        text = user_string(dll, us + index)
        assert text == r['target'], r
        pointer = word(native, literal)
        assert pointer >= base and (pointer - base) % 4 == 0
        slot = (pointer - base) // 4
        assert slot in initsets[key[0]]
        assert got_index(slot) == index
        covered.append({'method_token': key[0], 'il_offset': key[1], 'table': r.get('table'), 'column': r.get('column'), 'row': r.get('row'), 'target': text, 'got_slot': slot, 'us_index': index})
    locs = {(r['method_token'], r['il_offset']) for r in plan}
    for r in inventory:
        key = (r['method_token'], r['il_offset'])
        if key not in locs:
            f = r['file_offset']
            assert dll[f:f + 5] == original[f:f + 5]
            assert user_string(dll, us + r['us_index']) == r['text']
    for key, load in loads.items():
        if key in locs:
            continue
        slot = (word(native, load['literal_file_offset']) - base) // 4
        assert slot in initsets[key[0]]
        assert user_string(dll, us + got_index(slot)) == load['source'], key
    for i, (a, b) in enumerate(zip(original, dll)):
        if a != b:
            assert dll_mask[i], ('Undeclared DLL byte', hex(i))
    for i, (a, b) in enumerate(zip(original_native, native)):
        if a != b:
            assert native_mask[i], ('Undeclared native code/data byte', hex(i))
    count = 0
    ph = headers[2]
    for p in range(ph[1], ph[1] + ph[4], 12):
        bits, addend, offset = struct.unpack_from('<III', native, p)
        assert bits == word(original_native, p) and offset == word(original_native, p + 8)
        if bits >> 8 & 255 != 2:
            assert native[p:p + 12] == original_native[p:p + 12]
            continue
        sym = bits >> 4 & 15
        data = bits >> 16 & 15
        assert bits & 15 == 0 and bits >> 20 == 0
        source = headers[data][1] + offset
        assert word(native, source) == headers[sym][2] + addend & 4294967295
        for bias in (18395136, 37748736):
            reconstructed = headers[sym][2] + bias + addend & 4294967295
            assert reconstructed == word(native, source) + bias & 4294967295
        count += 1
    for i in (3, 4):
        a = headers[i][1]
        b = a + headers[i][4]
        assert native[a:b] == original_native[a:b]
    assert len(covered) == 2578 and sum(((r.get('table') or '').endswith('.tips') for r in covered)) == 966
    report = {'status': 'PASS_INDEPENDENT_COMPLETE_UI_NATIVE_AND_RELOCATION_READBACK', 'dll_sha256': hashlib.sha256(dll).hexdigest(), 'elf_sha256': hashlib.sha256(native).hexdigest(), 'ui_fields': len(covered), 'glossary_fields': 966, 'glossary_rows': 483, 'default_initializers': 4, 'all_targets_equal_frozen_wording_and_soft_breaks': True, 'all_unplanned_il_operands_original_internal_strings_and_active_kana_values_preserved': True, 'all_original_metadata_streams_except_user_strings_identical': True, 'native_code_changes_only_literal_addresses_and_4_field_to_string_moves': True, 'all_original_initialization_targets_retained_and_new_slots_initialized': True, 'abs32_records_emulated_under_two_load_bases': count, 'all_non_abs32_relocations_and_secondary_segments_unchanged': True, 'borrowed_retired_private_got_slots': len(borrowed), 'legacy_external_static_references': 0, 'scope_limit': 'Current Main Disc DC/EVE/HM/SM/AF paths only; root legacy tips classes are not a supported execution path.', 'runtime_tested': False, 'bootability_verified': False, 'installed': False}
    save(OUT / 'independent_covered_fields.json', covered)
    save(target, report)
    save(DURABLE / '辞典与描边修订_20261205/完整界面_独立原生回读.json', report)
    log(f"{_ptp_config.value('text_data_e60979b009')}")
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
