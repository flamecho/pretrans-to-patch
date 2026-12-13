"""FD original-layout UI patch: fixed heaps/methods, synchronized AOT literals."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2377310ae as _ptp_config
from collections import defaultdict
import importlib.util
import re
import struct
from fd_common import ROOT, OLD, MAIN, DURABLE, load, save, sha, log
from native_audit import decode, u32
spec = importlib.util.spec_from_file_location('main_ecma_heap_helpers', MAIN / 'diagnostic_aot_v67_20261205/build_original_layout_strings.py')
heap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(heap)
encode_us, decode_us, metadata_streams = (heap.encode_us, heap.decode_us, heap.metadata_streams)

def v67(value, width=None):
    width = width or (1 if value < 128 else 2 if value < 16384 else 4)
    assert 0 <= value < {1: 128, 2: 16384, 4: 536870912}[width]
    return value.to_bytes(1, 'big') if width == 1 else (value | (32768 if width == 2 else 3221225472)).to_bytes(width, 'big')

def main():
    output = ROOT / 'native_ui'
    assert not output.exists(), 'Inspect a partial/completed native candidate before retrying.'
    plan = load(ROOT / 'managed_plan.json')
    inventory = load(ROOT / 'source_ldstr_inventory.json')
    source_by_loc = {(row['method_token'], row['il_offset']): row for row in inventory}
    by_us = defaultdict(list)
    for row in inventory:
        by_us[row['us_index']].append(row)
    targets = defaultdict(list)
    planned = {(row['method_token'], row['il_offset']): row for row in plan}
    assert len(planned) == len(plan) == 3043
    for row in plan:
        if row.get('source_op', 'ldstr') == 'ldstr':
            old = source_by_loc[row['method_token'], row['il_offset']]
            assert old['text'] == row['source']
            targets[old['us_index']].append(row)
    original_dll = (OLD / 'dec/Media/Managed/Assembly-CSharp.dll').read_bytes()
    original_native = (ROOT / 'native_source/MonoAssembliesPSP2.elf').read_bytes()
    dll, native = (bytearray(original_dll), bytearray(original_native))
    streams = metadata_streams(original_dll)
    us = streams['#US']
    metadata = load(ROOT / 'source_metadata_lock.json')
    assert not metadata['external_legacy_references']
    legacy_us = {index for index, rows in by_us.items() if all((re.match('^Sqt\\.tips(?:_|$)', r['owner']) for r in rows))}
    assert not any((index in targets for index in legacy_us))
    legacy_heap = []
    source_us = {index: decode_us(original_dll, us['offset'] + index) for index in by_us}
    for index in legacy_us:
        text, capacity = source_us[index]
        start, end = (us['offset'] + index, us['offset'] + index + capacity)
        for other in by_us:
            if other == index:
                continue
            _, other_capacity = source_us[other]
            a, b = (us['offset'] + other, us['offset'] + other + other_capacity)
            assert not (start < b and a < end), (index, other)
        legacy_heap.append({'us_index': index, 'offset': start, 'capacity': capacity, 'source': text, 'consumers': by_us[index]})
    audit = load(ROOT / 'aot_audit.json')
    got_rows = load(ROOT / 'aot_got_records.json')
    tables = load(ROOT / 'aot_offset_tables.json')
    consumers = load(ROOT / 'aot_native_consumers.json')
    method_maps = {m['token']: m for m in consumers}
    loads = {(r['method_token'], r['il_offset']): r for m in consumers if m['exact_sequence_match'] for r in m['loads']}
    methods = {m['token']: m for m in load(ROOT / 'source_method_headers.json')}
    got_base, blob = (audit['got_base'], audit['blob_file_offset'])
    headers = audit['program_headers']
    got_by_us = defaultdict(list)
    got_by_slot = {r['got_slot']: r for r in got_rows}
    for row in got_rows:
        if row['first_values'][:2] == [17, 0]:
            got_by_us[row['first_values'][2]].append(row)

    def got_index_span(row):
        value, p = decode(original_native, row['file_offset'])
        image, p = decode(original_native, p)
        index, end = decode(original_native, p)
        assert value == 17 and image == 0 and (index == row['first_values'][2])
        return (p, end)

    def current_got_index(slot):
        p, q = got_index_span(got_by_slot[slot])
        result, end = decode(native, p)
        assert end == q
        return result
    allowed_dll, allowed_native = ([], [])
    safe, deferred, gaps, allocations, moved, redirects = ([], [], [], [], [], [])
    retired_heap = []
    initialized = defaultdict(set)
    target_to_slot, target_to_index = ({}, {})
    for index, rows in sorted(targets.items()):
        full_scope = all(((r['method_token'], r['il_offset']) in planned for r in by_us[index]))
        texts = {row['target'] for row in rows}
        source, capacity = decode_us(original_dll, us['offset'] + index)
        record = {'us_index': index, 'source': source, 'capacity': capacity, 'offset': us['offset'] + index, 'rows': rows, 'consumers': by_us[index]}
        if len(texts) == 1 and full_scope:
            target = next(iter(texts))
            encoded = encode_us(target)
            record.update(target=target, encoded_bytes=len(encoded))
            if len(encoded) <= capacity:
                p = record['offset']
                dll[p:p + capacity] = encoded + bytes(capacity - len(encoded))
                allowed_dll.append((p, p + capacity))
                safe.append(record)
                if len(encoded) < capacity:
                    gaps.append([p + len(encoded), p + capacity, index])
                continue
        deferred.append(record)

    def replace_whole_slot_index(index, new_index):
        slots = got_by_us[index]
        assert slots and all((got_index_span(row)[1] - got_index_span(row)[0] == 4 for row in slots))
        for row in slots:
            p, q = got_index_span(row)
            native[p:q] = v67(new_index, 4)
            allowed_native.append((p, q))
        for row in by_us[index]:
            f = row['file_offset']
            assert original_dll[f] == 114
            struct.pack_into('<I', dll, f + 1, 1879048192 + new_index)
            allowed_dll.append((f + 1, f + 5))

    def allocate(text):
        encoded = encode_us(text)
        fitting = [(b - a, i) for i, (a, b, owner) in enumerate(gaps) if b - a >= len(encoded)]
        if not fitting:
            choices = []
            for row in safe:
                index = row['us_index']
                if row.get('moved') or row['capacity'] < len(encoded):
                    continue
                slots = got_by_us[index]
                if not slots or any((got_index_span(g)[1] - got_index_span(g)[0] != 4 for g in slots)):
                    continue
                own_encoded = encode_us(row['target'])
                locations = [(b - a, i) for i, (a, b, owner) in enumerate(gaps) if owner != index and b - a >= len(own_encoded)]
                if locations:
                    choices.append((row['capacity'], len(own_encoded), row, min(locations)[1]))
            if not choices:
                candidates = [r for r in legacy_heap if r['capacity'] >= len(encoded)]
                assert candidates, ('No proven free/retired heap span can hold target', text, len(encoded))
                retired = min(candidates, key=lambda r: (r['capacity'], r['us_index']))
                legacy_heap.remove(retired)
                p, capacity = (retired['offset'], retired['capacity'])
                dll[p:p + capacity] = bytes(capacity)
                allowed_dll.append((p, p + capacity))
                gaps.append([p, p + capacity, retired['us_index']])
                retired_heap.append(retired)
                return allocate(text)
            _, _, owner, gap_index = min(choices, key=lambda value: value[:2])
            a, b, gap_owner = gaps[gap_index]
            own_encoded = encode_us(owner['target'])
            assert not any(dll[a:a + len(own_encoded)])
            dll[a:a + len(own_encoded)] = own_encoded
            gaps[gap_index][0] += len(own_encoded)
            replace_whole_slot_index(owner['us_index'], a - us['offset'])
            if target_to_index.get(owner['target']) == owner['us_index']:
                target_to_index[owner['target']] = a - us['offset']
            p = owner['offset']
            dll[p:p + owner['capacity']] = bytes(owner['capacity'])
            gaps[:] = [g for g in gaps if g[2] != owner['us_index']]
            gaps.append([p, p + owner['capacity'], owner['us_index']])
            owner['moved'] = True
            moved.append({'original_us_index': owner['us_index'], 'new_us_index': a - us['offset'], 'target': owner['target'], 'reason': 'Release a sufficiently large fully scoped original allocation'})
            fitting = [(b - a, i) for i, (a, b, owner) in enumerate(gaps) if b - a >= len(encoded)]
        _, i = min(fitting)
        a, b, owner = gaps[i]
        assert not any(dll[a:a + len(encoded)])
        dll[a:a + len(encoded)] = encoded
        gaps[i][0] += len(encoded)
        index = a - us['offset']
        assert index < 16777216 and decode_us(dll, a)[0] == text
        allocations.append({'file_offset': a, 'us_index': index, 'bytes': len(encoded), 'target': text, 'free_tail_owner': owner})
        return index
    free_before = sum((b - a for a, b, owner in gaps))
    for row in sorted(deferred, key=lambda r: -r.get('encoded_bytes', 0)):
        if 'target' not in row:
            continue
        slots = got_by_us[row['us_index']]
        if not slots or any((got_index_span(g)[1] - got_index_span(g)[0] != 4 for g in slots)):
            continue
        index = allocate(row['target'])
        replace_whole_slot_index(row['us_index'], index)
        moved.append({'original_us_index': row['us_index'], 'new_us_index': index, 'target': row['target'], 'reason': 'Oversized but fully scoped original string'})
    donors = [row for row in got_rows if row['first_values'][:2] == [17, 0] and row['first_values'][2] in legacy_us and (got_index_span(row)[1] - got_index_span(row)[0] == 4)]
    reserved_slots = {row['got_slot'] for row in donors}
    target_to_slot.clear()
    target_to_index.clear()
    for row in got_rows:
        if row['first_values'][:2] != [17, 0] or row['got_slot'] in reserved_slots:
            continue
        index = current_got_index(row['got_slot'])
        text = decode_us(dll, us['offset'] + index)[0]
        target_to_slot.setdefault(text, row['got_slot'])
        target_to_index.setdefault(text, index)
    borrowed = []

    def ensure_target(text):
        if text in target_to_slot:
            return (target_to_index[text], target_to_slot[text])
        index = allocate(text)
        assert donors, 'No title-verified retired private GOT record remains.'
        donor = donors.pop(0)
        p, q = got_index_span(donor)
        native[p:q] = v67(index, 4)
        allowed_native.append((p, q))
        slot = donor['got_slot']
        target_to_index[text], target_to_slot[text] = (index, slot)
        borrowed.append({'got_slot': slot, 'original_us_index': donor['first_values'][2], 'new_us_index': index, 'target': text, 'record_index_file_offset': p, 'retired_consumers': by_us[donor['first_values'][2]]})
        return (index, slot)

    def redirect_literal(load, slot):
        f, relocation = (load['literal_file_offset'], load['relocation'])
        p = relocation['record_file_offset']
        bits, addend, offset = struct.unpack_from('<III', original_native, p)
        assert bits == 528 and headers[0][1] + offset == f
        assert headers[1][2] + addend == u32(original_native, f) == got_base + load['got_slot'] * 4
        address = got_base + slot * 4
        struct.pack_into('<I', native, f, address)
        struct.pack_into('<I', native, p + 4, address - headers[1][2])
        allowed_native.extend([(f, f + 4), (p + 4, p + 8)])
    for row in plan:
        token, il = (row['method_token'], row['il_offset'])
        if row.get('source_op', 'ldstr') == 'ldstr':
            f = source_by_loc[token, il]['file_offset']
            current = u32(dll, f + 1) & 16777215
            if decode_us(dll, us['offset'] + current)[0] == row['target']:
                continue
            index, slot = ensure_target(row['target'])
            struct.pack_into('<I', dll, f + 1, 1879048192 + index)
            allowed_dll.append((f + 1, f + 5))
            native_load = loads[token, il]
            redirect_literal(native_load, slot)
            redirects.append({'method_token': token, 'il_offset': il, 'dll_file_offset': f, 'literal_file_offset': native_load['literal_file_offset'], 'got_slot': slot, 'target': row['target'], 'relocation_record_file_offset': native_load['relocation']['record_file_offset']})
        else:
            assert row['source_op'] == 'ldsfld' and row['target'] == '千寻' and (il == 61)
            method = methods[token]
            f = method['file_offset'] + method['header_size'] + il
            assert original_dll[f] == 126
            empty = [i['offset'] for i in method['instructions'] if i['op'] == 'ldsfld' and i['operand'] == 'System.String System.String::Empty']
            assert empty == [61, 86, 111] and got_by_slot[28]['first_values'] == [16, 28, 1]
            native_method = method_maps[token]
            literals = []
            for p in range(native_method['native_start'] + 8, native_method['native_end'] - 8, 4):
                if u32(original_native, p) == got_base + 28 * 4 and (u32(original_native, p - 8), u32(original_native, p - 4), u32(original_native, p + 4), u32(original_native, p + 8)) == (3852406784, 3925868544, 3851489280, 3851493376):
                    literals.append(p)
            assert len(literals) == 3
            literal = literals[0]
            relocations = []
            ph = headers[2]
            for p in range(ph[1], ph[1] + ph[4], 12):
                bits, addend, offset = struct.unpack_from('<III', original_native, p)
                if bits == 528 and headers[0][1] + offset == literal:
                    relocations.append({'record_file_offset': p})
            assert len(relocations) == 1
            index, slot = ensure_target(row['target'])
            dll[f:f + 5] = b'r' + struct.pack('<I', 1879048192 + index)
            allowed_dll.append((f, f + 5))
            redirect_literal({'literal_file_offset': literal, 'got_slot': 28, 'relocation': relocations[0]}, slot)
            struct.pack_into('<I', native, literal + 8, 3785367553)
            allowed_native.append((literal + 8, literal + 12))
            redirects.append({'method_token': token, 'il_offset': il, 'dll_file_offset': f, 'literal_file_offset': literal, 'got_slot': slot, 'target': row['target'], 'default_name_only': True, 'relocation_record_file_offset': relocations[0]['record_file_offset'], 'native_load_to_move_file_offset': literal + 8})
        initialized[token].add(slot)
    init_proof = []
    final_init = {}
    for token in {row['method_token'] for row in plan}:
        p = blob + tables['method_info_offsets']['offsets'][(token & 16777215) - 1]
        klass, p = decode(original_native, p)
        assert klass < 16777216
        if klass:
            image, p = decode(original_native, p)
        count_start = p
        count, p = decode(original_native, p)
        count_end = p
        slots = []
        for _ in range(count):
            value, p = decode(original_native, p)
            slots.append(value)
        end = p
        if token not in initialized:
            final_init[token] = set(slots)
            continue
        required = list(dict.fromkeys(slots)) + sorted(initialized[token] - set(slots))
        encoded = b''.join((v67(value) for value in required))
        spare = end - count_end - len(encoded)
        assert spare >= 0, ('Not enough original initializer bytes', hex(token), spare)
        fillers = [value for value in slots if value < 128]
        assert fillers or not spare
        padding = bytes([fillers[0]]) * spare if spare else b''
        payload = v67(len(required) + spare, count_end - count_start) + encoded + padding
        assert len(payload) == end - count_start
        native[count_start:end] = payload
        allowed_native.append((count_start, end))
        final_init[token] = set(required)
        init_proof.append({'method_token': token, 'count_file_offset': count_start, 'record_end_file_offset': end, 'original_slots': slots, 'new_required_slots': required, 'one_byte_padding_count': spare, 'added_slots': sorted(initialized[token] - set(slots)), 'exact_byte_extent_preserved': True})
    redirected_locs = {(row['method_token'], row['il_offset']): row for row in redirects}
    for row in plan:
        token, il = (row['method_token'], row['il_offset'])
        if row.get('source_op', 'ldstr') == 'ldstr':
            f = source_by_loc[token, il]['file_offset']
            literal = loads[token, il]['literal_file_offset']
        else:
            f = redirected_locs[token, il]['dll_file_offset']
            literal = redirected_locs[token, il]['literal_file_offset']
        assert dll[f] == 114
        index = u32(dll, f + 1) & 16777215
        assert decode_us(dll, us['offset'] + index)[0] == row['target']
        address = u32(native, literal)
        slot = (address - got_base) // 4
        assert address == got_base + slot * 4 and current_got_index(slot) == index
        assert slot in final_init[token], (hex(token), il, slot)
    for row in inventory:
        if (row['method_token'], row['il_offset']) not in planned:
            f = row['file_offset']
            assert dll[f:f + 5] == original_dll[f:f + 5]
            if row['us_index'] not in {r['us_index'] for r in retired_heap}:
                assert decode_us(dll, us['offset'] + row['us_index'])[0] == row['text']
            else:
                assert re.match('^Sqt\\.tips(?:_|$)', row['owner'])
    assert len(dll) == len(original_dll) and len(native) == len(original_native)
    assert metadata_streams(dll) == streams
    for name, record in streams.items():
        if name != '#US':
            a, b = (record['offset'], record['offset'] + record['size'])
            assert dll[a:b] == original_dll[a:b], name

    def verify_extents(before, after, intervals):
        mask = bytearray(len(before))
        for a, b in intervals:
            mask[a:b] = b'\x01' * (b - a)
        count = 0
        for index, (old, new) in enumerate(zip(before, after)):
            if old != new:
                assert mask[index], hex(index)
                count += 1
        return count
    dll_changed = verify_extents(original_dll, dll, allowed_dll)
    native_changed = verify_extents(original_native, native, allowed_native)
    destination = output / 'Media/Managed/Assembly-CSharp.dll'
    destination.parent.mkdir(parents=True)
    destination.write_bytes(dll)
    (output / 'MonoAssembliesPSP2.elf').write_bytes(native)
    result = {'status': 'PASS_FD_ORIGINAL_LAYOUT_UI_AND_AOT_REFERENCE_BUILD', 'ui_fields': len(plan), 'glossary_fields': sum((row.get('field') in ('word', 'explain') for row in plan)), 'default_name_initializers': 4, 'dll_sha256': sha(destination), 'elf_sha256': sha(output / 'MonoAssembliesPSP2.elf'), 'new_methods_types_external_helpers': 0, 'dll_bytes': len(dll), 'elf_bytes': len(native), 'changed_dll_bytes': dll_changed, 'changed_native_bytes': native_changed, 'direct_safe_allocations': len(safe), 'moved_scoped_strings': len(moved), 'new_heap_allocations': len(allocations), 'split_or_default_references': len(redirects), 'retired_private_got_records_reused': len(borrowed), 'free_heap_bytes_before': free_before, 'free_heap_bytes_after': sum((b - a for a, b, owner in gaps)), 'all_unplanned_il_and_all_live_literals_and_metadata_streams_unchanged': True, 'retired_private_root_heap_allocations_reused': len(retired_heap), 'all_actual_new_consumer_initializers_and_abs32_addends_synchronized': True, 'runtime_tested': False, 'compatibility': 'Exact FD active ALL/BV/FG/PR/AF tables. Dormant root Sqt.tips/tips_KEN exclusive #US allocations and private GOT records reused after zero static external-reference and heap-overlap audits; executing those obsolete root tables is unsupported.', 'limitations': 'Original cached-width/history-avatar alias logic retained, as in accepted MAIN; no new helper claims these were repaired.'}
    save(output / 'build_report.json', result)
    save(output / 'safe_heap_slots.json', safe)
    save(output / 'moved_scoped_strings.json', moved)
    save(output / 'new_heap_allocations.json', allocations)
    save(output / 'redirected_literals.json', redirects)
    save(output / 'borrowed_legacy_slots.json', borrowed)
    save(output / 'retired_private_heap_allocations.json', retired_heap)
    save(output / 'initializer_records.json', init_proof)
    save(output / 'allowed_dll_ranges.json', allowed_dll)
    save(output / 'allowed_elf_ranges.json', allowed_native)
    save(DURABLE / '原布局UI与AOT同步_构建回读.json', result)
    log(f"FD原布局文字/AOT候选完成：{len(plan)}{_ptp_config.value('text_data_b228da35ff')}")
    print(result)
if __name__ == '__main__':
    main()
