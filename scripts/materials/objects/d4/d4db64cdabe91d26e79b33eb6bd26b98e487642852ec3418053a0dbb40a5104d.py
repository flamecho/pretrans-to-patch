"""Complete frozen UI strings with original metadata/method layout retained.

Only literal operands/data and native literal references/initialization data are
changed. No new method, type, external helper or injected executable routine.
Obsolete root Sqt.tips* LDSTR GOT records have no external static references;
their original heap strings and class methods are retained, but those retired
GOT records supply the current DC/EVE/HM/SM tables' split display literals.
"""
import _ptp_source_config_c2377310ae as _ptp_config
from collections import defaultdict, Counter
from pathlib import Path
import hashlib
import json
import struct
import sys
from project import WORK, DURABLE, log, save, sha
ROOT = WORK / 'diagnostic_aot_v67_20261205'
OUT = WORK / 'revision_ui_outline_20261205/complete_native_ui_v3'
sys.path.insert(0, str(ROOT))
from build_original_layout_strings import metadata_streams, decode_us, encode_us
from inspect_actual_aot import decode_value

def u32(b, p):
    return struct.unpack_from('<I', b, p)[0]

def v67(value, width=None):
    if width is None:
        width = 1 if value < 128 else 2 if value < 16384 else 4
    if width == 1:
        assert 0 <= value < 128
        return bytes([value])
    if width == 2:
        assert 0 <= value < 16384
        return (value | 32768).to_bytes(2, 'big')
    assert width == 4 and 0 <= value < 536870912
    return (value | 3221225472).to_bytes(4, 'big')

def subtract(ranges, occupied):
    for a, b in sorted(set(occupied)):
        result = []
        for x, y in ranges:
            if b <= x or a >= y:
                result.append((x, y))
                continue
            if x < a:
                result.append((x, a))
            if b < y:
                result.append((b, y))
        ranges = result
    return ranges

def main():
    assert not OUT.exists(), 'Do not overwrite a native UI candidate.'
    longroot = ROOT / 'native_long_strings_candidate'
    original_path = WORK / 'dec/Media/Managed/Assembly-CSharp.dll'
    native_path = WORK / 'diagnostic_native_source_20261205/MonoAssembliesPSP2.elf'
    assert sha(original_path) == 'eb9a3ee10ce1caa7a4701508eaa79e94853f9fe2ac981eb4b980a7c716c1b472'
    assert sha(native_path) == '6970953225a9554f1549df0516dd80df437b473b13db67ea0788c7adfbd93715'
    assert sha(longroot / 'Media/Managed/Assembly-CSharp.dll') == 'd43e8f5b592efdc064b4ddfdf65947566f695a1ff2008ca1ff6ad45452cd8246'
    assert sha(longroot / 'MonoAssembliesPSP2.elf') == 'cd0ea9400a0f96eacba396ad988e1c14a52ce751faa4aa8ebcc880b11fb4c090'
    original = original_path.read_bytes()
    native_source = native_path.read_bytes()
    dll = bytearray((longroot / 'Media/Managed/Assembly-CSharp.dll').read_bytes())
    native = bytearray((longroot / 'MonoAssembliesPSP2.elf').read_bytes())
    streams = metadata_streams(original)
    us = streams['#US']
    safe = json.loads((ROOT / 'safe_slot_ledger.json').read_text('utf-8'))
    long = json.loads((longroot / 'native_redirection_ledger.json').read_text('utf-8'))
    moved = {r['original_us_index']: r for r in long}
    ranges = []
    for row in safe:
        start = row['file_offset']
        if row['us_index'] not in moved:
            start += len(encode_us(row['target']))
        ranges.append((start, row['file_offset'] + row['allocated_bytes']))
    occupied = [(r['new_allocation']['file_offset'], r['new_allocation']['file_offset'] + r['new_allocation']['bytes']) for r in long]
    ranges = [r for r in subtract(ranges, occupied) if r[0] < r[1]]
    assert all((not any(dll[a:b]) for a, b in ranges))
    free_before = sum((b - a for a, b in ranges))
    gotrows = json.loads((ROOT / 'actual_v67_got_records.json').read_text('utf-8'))
    byslot = {r['got_slot']: r for r in gotrows}
    getgot = lambda slot: decode_value(native, decode_value(native, decode_value(native, byslot[slot]['file_offset'])[1])[1])[0]
    string_slots = {r['got_slot']: getgot(r['got_slot']) for r in gotrows if r['first_values'][:2] == [17, 0]}
    target_to_slot = {}
    target_to_index = {}
    for slot, index in string_slots.items():
        text = decode_us(dll, us['offset'] + index)[0]
        target_to_slot.setdefault(text, slot)
        target_to_index.setdefault(text, index)
    private = json.loads((WORK / 'revision_ui_outline_20261205/legacy_tips_private_string_slots.json').read_text('utf-8'))
    staticrefs = json.loads((WORK / 'revision_ui_outline_20261205/legacy_tips_static_references.json').read_text('utf-8'))
    assert not staticrefs['references']
    donors = []
    for r in private:
        _, p = decode_value(native_source, r['got_file_offset'])
        _, p = decode_value(native_source, p)
        _, q = decode_value(native_source, p)
        if q - p == 4:
            donors.append((r, p, q))
    inventory = json.loads((WORK / 'source_ldstr_token_inventory.json').read_text('utf-8-sig'))
    source_by_loc = {(r['method_token'], r['il_offset']): r for r in inventory}
    source_by_method = defaultdict(list)
    for r in inventory:
        source_by_method[r['method_token']].append(r)
    native_maps = json.loads((WORK / 'revision_ui_outline_20261205/planned_native_literal_loads_v2.json').read_text('utf-8'))
    assert all((r['exact_sequence_match'] for r in native_maps))
    loads = {(r['method_token'], r['il_offset']): r for m in native_maps for r in m['loads']}
    method_maps = {r['token']: r for r in native_maps}
    audit = json.loads((WORK / 'revision_ui_outline_20261205/native_string_relocation_audit_v2.json').read_text('utf-8'))
    gotbase = audit['got_base']
    headers = [struct.unpack_from('<8I', native_source, 52 + 32 * i) for i in range(5)]

    def fileoff(va):
        for typ, off, addr, _, size, _, _, _ in headers:
            if typ == 1 and addr <= va < addr + size:
                return off + va - addr
        raise ValueError(hex(va))
    plan = json.loads((WORK / 'managed_layout_plan.json').read_text('utf-8'))
    method_definitions = {m['token']: m for t in json.loads((WORK / 'managed_full/Assembly-CSharp.dll.json').read_text('utf-8-sig')) for m in t['methods']}
    allowed_dll = [(r['file_offset'], r['file_offset'] + r['allocated_bytes']) for r in safe]
    allowed_dll += [(c['file_offset'], c['file_offset'] + 4) for r in long for c in r['il_operand_changes']]
    allowed_native = [(r['native_index_file_offset'], r['native_index_file_offset'] + 4) for r in long]
    allocations = []
    borrowed = []
    redirected = []
    init_needed = defaultdict(set)

    def ensure_target(text):
        if text in target_to_slot:
            return (target_to_index[text], target_to_slot[text])
        encoded = encode_us(text)
        suitable = [(b - a, i) for i, (a, b) in enumerate(ranges) if b - a >= len(encoded)]
        assert suitable, ('Insufficient proven-free text heap tail', text)
        _, i = min(suitable)
        a, b = ranges[i]
        assert not any(dll[a:a + len(encoded)])
        dll[a:a + len(encoded)] = encoded
        ranges[i] = (a + len(encoded), b)
        index = a - us['offset']
        assert index < 16777216 and decode_us(dll, a)[0] == text
        assert donors, 'No retired legacy LDSTR record remains.'
        donor, p, q = donors.pop(0)
        slot = donor['got_slot']
        native[p:q] = v67(index, 4)
        allowed_native.append((p, q))
        allocations.append({'file_offset': a, 'bytes': len(encoded), 'us_index': index, 'target': text})
        borrowed.append({'got_slot': slot, 'original_us_index': donor['us_index'], 'original_legacy_text': donor['source'], 'new_us_index': index, 'new_text': text, 'record_index_file_offset': p, 'retired_consumers': donor['consumers']})
        target_to_index[text] = index
        target_to_slot[text] = slot
        return (index, slot)

    def redirect_literal(load, slot):
        f = load['literal_file_offset']
        rr = load['relocation']
        assert rr['code2'] == 0 and rr['dist2'] == 0 and (rr['target_segment'] == 1)
        p = rr['record_file_offset']
        bits, addend, offset = struct.unpack_from('<III', native_source, p)
        assert bits == 528 and headers[0][1] + offset == f
        assert headers[1][2] + addend == u32(native_source, f) == gotbase + load['got_slot'] * 4
        target = gotbase + slot * 4
        struct.pack_into('<I', native, f, target)
        struct.pack_into('<I', native, p + 4, target - headers[1][2])
        allowed_native.extend([(f, f + 4), (p + 4, p + 8)])
    for row in plan:
        token, il = (row['method_token'], row['il_offset'])
        fieldid = row.get('id', f'{token:08x}:{il:x}')
        if row.get('source_op', 'ldstr') == 'ldstr':
            source = source_by_loc[token, il]
            f = source['file_offset']
            assert dll[f] == 114
            current_index = u32(dll, f + 1) & 16777215
            if decode_us(dll, us['offset'] + current_index)[0] == row['target']:
                continue
            index, slot = ensure_target(row['target'])
            struct.pack_into('<I', dll, f + 1, 1879048192 + index)
            allowed_dll.append((f + 1, f + 5))
            load = loads[token, il]
            redirect_literal(load, slot)
            redirected.append({'id': fieldid, 'method_token': token, 'il_offset': il, 'dll_operand_file_offset': f + 1, 'source': row['source'], 'target': row['target'], 'new_us_index': index, 'got_slot': slot, 'literal_file_offset': load['literal_file_offset'], 'relocation_record_file_offset': load['relocation']['record_file_offset']})
        else:
            assert row['source_op'] == 'ldsfld' and row['source'] == '' and (row['target'] == '千寻')
            source = source_by_method[token][0]
            f = source['file_offset'] - source['il_offset'] + il
            assert dll[f] == 126
            index, slot = ensure_target(row['target'])
            dll[f:f + 5] = b'r' + struct.pack('<I', 1879048192 + index)
            allowed_dll.append((f, f + 5))
            method = method_maps[token]
            candidates = []
            for p in range(method['native_start'] + 8, method['native_end'] - 8, 4):
                if u32(native_source, p) != gotbase + 28 * 4:
                    continue
                if (u32(native_source, p - 8), u32(native_source, p - 4), u32(native_source, p + 4), u32(native_source, p + 8)) == (3852406784, 3925868544, 3851489280, 3851493376):
                    candidates.append(p)
            original_instructions = method_definitions[token]['instructions']
            original_instructions = [original_instructions] if isinstance(original_instructions, dict) else original_instructions
            empty_offsets = [i['offset'] for i in original_instructions if i['op'] == 'ldsfld' and i['operand'] == 'System.String System.String::Empty']
            assert len(candidates) == len(empty_offsets) == 3, (fieldid, candidates, empty_offsets)
            assert empty_offsets[0] == il == 61, fieldid
            literal = candidates[empty_offsets.index(il)]
            matches = []
            ph = headers[2]
            for p in range(ph[1], ph[1] + ph[4], 12):
                bits, a, off = struct.unpack_from('<III', native_source, p)
                if bits == 528 and headers[0][1] + off == literal:
                    matches.append({'record_file_offset': p, 'target_segment': 1, 'code2': 0, 'dist2': 0})
            assert len(matches) == 1
            load = {'literal_file_offset': literal, 'got_slot': 28, 'relocation': matches[0]}
            redirect_literal(load, slot)
            struct.pack_into('<I', native, literal + 8, 3785367553)
            allowed_native.append((literal + 8, literal + 12))
            redirected.append({'id': fieldid, 'method_token': token, 'il_offset': il, 'dll_opcode_file_offset': f, 'source': '', 'target': row['target'], 'new_us_index': index, 'got_slot': slot, 'literal_file_offset': literal, 'relocation_record_file_offset': matches[0]['record_file_offset'], 'native_field_value_load_replaced_by_move_file_offset': literal + 8})
        init_needed[token].add(slot)
    table = json.loads((ROOT / 'actual_v67_tables.json').read_text('utf-8'))
    blob = fileoff(int(table['symbols']['blob'], 16) - 18395136)
    methodinfo = {r['method_token']: r for r in json.loads((ROOT / 'actual_v67_planned_method_consumers.json').read_text('utf-8'))}
    initproof = []
    newinit_by_token = {}
    for token, needed in init_needed.items():
        mi = methodinfo[token]
        p = blob + mi['method_info_blob_offset']
        klass, p = decode_value(native_source, p)
        if klass:
            _, p = decode_value(native_source, p)
        count_start = p
        count, p = decode_value(native_source, p)
        count_end = p
        slots = []
        for _ in range(count):
            value, p = decode_value(native_source, p)
            slots.append(value)
        assert count == mi['patch_count'] and slots == mi['got_slots']
        end = p
        required = list(dict.fromkeys(slots)) + sorted(needed - set(slots))
        encoded = b''.join((v67(n) for n in required))
        spare = end - count_end - len(encoded)
        assert spare >= 0, ('Insufficient original initialization padding', mi['method'], spare)
        fillers = [n for n in slots if n < 128]
        assert fillers or spare == 0, mi['method']
        final = required + ([fillers[0]] * spare if spare else [])
        payload = v67(len(final), count_end - count_start) + encoded + (bytes([fillers[0]]) * spare if spare else b'')
        assert len(payload) == end - count_start
        native[count_start:end] = payload
        allowed_native.append((count_start, end))
        initproof.append({'method_token': token, 'method': mi['method'], 'count_file_offset': count_start, 'record_end_file_offset': end, 'original_count': count, 'new_count': len(final), 'original_distinct_slots': len(set(slots)), 'added_slots': sorted(needed - set(slots)), 'same_record_byte_extent': True, 'all_original_initialization_targets_retained': set(slots) <= set(final)})
        newinit_by_token[token] = set(final)
    for row in plan:
        token, il = (row['method_token'], row['il_offset'])
        if row.get('source_op', 'ldstr') == 'ldstr':
            f = source_by_loc[token, il]['file_offset']
            literal = loads[token, il]['literal_file_offset']
        else:
            source = source_by_method[token][0]
            f = source['file_offset'] - source['il_offset'] + il
            literal = next((r['literal_file_offset'] for r in redirected if r['method_token'] == token and r['il_offset'] == il))
        assert dll[f] == 114
        index = u32(dll, f + 1) & 16777215
        assert decode_us(dll, us['offset'] + index)[0] == row['target'], row
        slot = (u32(native, literal) - gotbase) // 4
        assert gotbase + slot * 4 == u32(native, literal)
        assert getgot(slot) == index, (token, il, slot, index, getgot(slot))
        assert slot in newinit_by_token.get(token, set(methodinfo[token]['got_slots']))
    assert metadata_streams(dll) == streams and len(dll) == len(original) and (len(native) == len(native_source))
    for name, s in streams.items():
        if name != '#US':
            assert dll[s['offset']:s['offset'] + s['size']] == original[s['offset']:s['offset'] + s['size']], name
    planned_locs = {(r['method_token'], r['il_offset']) for r in plan}
    for r in inventory:
        if (r['method_token'], r['il_offset']) not in planned_locs:
            f = r['file_offset']
            assert dll[f:f + 5] == original[f:f + 5]
            assert decode_us(dll, us['offset'] + r['us_index'])[0] == r['text']

    def check_allowed(before, after, intervals):
        mask = bytearray(len(before))
        for a, b in intervals:
            mask[a:b] = b'\x01' * (b - a)
        count = 0
        for i, (a, b) in enumerate(zip(before, after)):
            if a != b:
                assert mask[i], hex(i)
                count += 1
        return count
    dll_diff = check_allowed(original, dll, allowed_dll)
    native_diff = check_allowed(native_source, native, allowed_native)
    OUT.mkdir()
    dllpath = OUT / 'Media/Managed/Assembly-CSharp.dll'
    dllpath.parent.mkdir(parents=True)
    dllpath.write_bytes(dll)
    elf = OUT / 'MonoAssembliesPSP2.elf'
    elf.write_bytes(native)
    assert dllpath.read_bytes() == dll and elf.read_bytes() == native
    report = {'status': 'PASS_COMPLETE_FROZEN_UI_NATIVE_REFERENCE_READBACK', 'dll': str(dllpath), 'dll_sha256': sha(dllpath), 'elf': str(elf), 'elf_sha256': sha(elf), 'dll_bytes': len(dll), 'elf_bytes': len(native), 'frozen_fields_verified': len(plan), 'glossary_fields_verified': sum((r.get('table', '').endswith('.tips') for r in plan)), 'default_name_initializers_verified': 4, 'new_split_or_default_field_references': len(redirected), 'retired_private_legacy_got_records_reused': len(borrowed), 'new_heap_allocations': len(allocations), 'original_free_heap_bytes': free_before, 'remaining_free_heap_bytes': sum((b - a for a, b in ranges)), 'changed_dll_bytes': dll_diff, 'changed_native_bytes': native_diff, 'metadata_tables_type_method_counts_mvid_headers_and_file_sizes_unchanged': True, 'all_unplanned_il_operands_and_original_internal_lookup_strings_unchanged': True, 'every_changed_literal_has_synchronized_abs32_addend': True, 'every_new_literal_slot_initialized_by_its_actual_consumer': True, 'new_methods_types_or_external_helpers_added': 0, 'runtime_tested': False, 'game_installed': False, 'compatibility_scope': 'Exact Main Disc source with active DC/EVE/HM/SM/AF tables. Retired root Sqt.tips/Sqt.tips_KEN have no static external references or planned consumers; their private GOT records are reused, so executing retired classes is not supported.', 'remaining_nontranslation_work': 'Runtime font/material validation; cached-width/history alias behavior remains original and is not claimed repaired.'}
    save(OUT / 'redirected_display_fields.json', redirected)
    save(OUT / 'new_string_allocations.json', allocations)
    save(OUT / 'borrowed_legacy_got_records.json', borrowed)
    save(OUT / 'method_initialization_readback.json', initproof)
    save(OUT / 'allowed_dll_ranges.json', allowed_dll)
    save(OUT / 'allowed_elf_ranges.json', allowed_native)
    save(OUT / 'build_report.json', report)
    save(DURABLE / '辞典与描边修订_20261205/完整界面原生引用构建_待独立验证.json', report)
    log(f"完整界面原结构候选已隔离构建：{len(plan)}{_ptp_config.value('text_data_d3191dc6c0')}")
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
