"""Read actual v67 AOT tables from a user-generated ELF dump; never patch it."""
import _ptp_source_config_af7950bb33 as _ptp_config
from collections import Counter, defaultdict
from pathlib import Path
import json
import struct
import sys
OUT = Path(__file__).resolve().parent
WORK = OUT.parent
sys.path.insert(0, str(WORK))
from project import log
ELF = Path(_ptp_config.value('input_8120ac5e2e'))

def read_u32(data, offset):
    return struct.unpack_from('<I', data, offset)[0]

def decode_value(data, offset):
    b = data[offset]
    if b < 128:
        return (b, offset + 1)
    if b < 192:
        return ((b & 63) << 8 | data[offset + 1], offset + 2)
    if b != 255:
        value = (b & 31) << 24 | int.from_bytes(data[offset + 1:offset + 4], 'big')
        return (value, offset + 4)
    return (int.from_bytes(data[offset + 1:offset + 5], 'big', signed=True), offset + 5)

def offset_table(data, position):
    count, group_size, groups, index_size = struct.unpack_from('<IIII', data, position)
    assert groups == (count + group_size - 1) // group_size
    assert index_size in (2, 4)
    cursor = position + 16
    fmt = 'H' if index_size == 2 else 'I'
    indices = struct.unpack_from('<' + fmt * groups, data, cursor)
    start = cursor + groups * index_size
    offsets = []
    for group in range(groups):
        p = start + indices[group]
        current, p = decode_value(data, p)
        offsets.append(current)
        for _ in range(1, min(group_size, count - group * group_size)):
            delta, p = decode_value(data, p)
            current += delta
            offsets.append(current)
    assert len(offsets) == count
    return {'count': count, 'group_size': group_size, 'groups': groups, 'index_entry_size': index_size, 'offsets': offsets}

def main():
    raw = ELF.read_bytes()
    assert raw[:4] == b'\x7fELF' and raw[4:6] == b'\x01\x01'
    phoff = read_u32(raw, 28)
    phsize, phnum = struct.unpack_from('<HH', raw, 42)
    segments = [struct.unpack_from('<IIIIIIII', raw, phoff + i * phsize) for i in range(phnum)]

    def file_offset(va):
        for typ, offset, vaddr, _, filesize, _, _, _ in segments:
            if typ == 1 and vaddr <= va < vaddr + filesize:
                return offset + va - vaddr
        raise ValueError(f'Unmapped address {va:x}')

    def cstring(va):
        p = file_offset(va)
        return raw[p:raw.index(0, p)].decode('ascii')
    symbols = {}
    cursor = 28822324
    while True:
        name, value = struct.unpack_from('<II', raw, cursor)
        if name == 0:
            break
        text = cstring(name)
        assert text and all((32 <= ord(c) < 127 for c in text))
        symbols[text] = value
        cursor += 8
    assert cstring(symbols['mono_aot_version']) == '67'
    assert cstring(symbols['mono_aot_assembly_name']) == 'Assembly-CSharp'
    assert cstring(symbols['mono_assembly_guid']) == '251D69EB-7309-4781-B5CD-2871E674D4D7'
    blob_file = file_offset(symbols['blob'])
    tables = {}
    for name in ['method_info_offsets', 'got_info_offsets', 'ex_info_offsets', 'class_info_offsets']:
        tables[name] = offset_table(raw, file_offset(symbols[name]))
    file_info = struct.unpack_from('<' + 'I' * 20, raw, file_offset(symbols['mono_aot_file_info']))
    assert file_info[0] == tables['got_info_offsets']['count'] == 19115
    assert file_info[3] == tables['method_info_offsets']['count'] == 14816
    p = file_offset(symbols['mono_image_table'])
    image_count = read_u32(raw, p)
    p += 4
    images = []
    for _ in range(image_count):
        strings = []
        for field in range(4):
            end = raw.index(0, p)
            strings.append(raw[p:end].decode('ascii'))
            p = end + 1
        p = p + 7 & ~7
        version = struct.unpack_from('<IIIII', raw, p)
        p += 20
        images.append({'name': strings[0], 'guid': strings[1], 'culture': strings[2], 'public_key_token': strings[3], 'flags_and_version': version})
    assert images[0]['name'] == 'Assembly-CSharp'
    assert images[0]['guid'] == cstring(symbols['mono_assembly_guid'])
    inventory = json.loads((WORK / 'source_ldstr_token_inventory.json').read_text('utf-8-sig'))
    us_to_refs = defaultdict(list)
    for row in inventory:
        us_to_refs[row['us_index']].append(row)
    got_records = []
    types = Counter()
    matches_by_type = Counter()
    for slot, offset in enumerate(tables['got_info_offsets']['offsets']):
        p = blob_file + offset
        values = []
        for _ in range(4):
            value, p = decode_value(raw, p)
            values.append(value)
        types[values[0]] += 1
        record = {'got_slot': slot, 'blob_offset': offset, 'file_offset': blob_file + offset, 'first_values': values}
        if values[1] == 0 and values[2] in us_to_refs:
            matches_by_type[values[0]] += 1
            record['matching_original_us_index'] = values[2]
            record['text'] = us_to_refs[values[2]][0]['text']
        got_records.append(record)
    matches = [r for r in got_records if r['first_values'][0] == 17 and r['first_values'][1] == 0 and (r['first_values'][2] in us_to_refs)]
    unmatched_type17 = [r for r in got_records if r['first_values'][0] == 17 and (not (r['first_values'][1] == 0 and r['first_values'][2] in us_to_refs))]
    il_by_method = defaultdict(list)
    for row in inventory:
        il_by_method[row['method_token']].append(row)
    method_records = []
    for token, il_rows in sorted(il_by_method.items()):
        index = (token & 16777215) - 1
        blob_offset = tables['method_info_offsets']['offsets'][index]
        p = blob_file + blob_offset
        klass, p = decode_value(raw, p)
        if klass >= 16777216:
            method_records.append({'method_token': token, 'method': il_rows[0]['method'], 'status': 'unsupported_generic_class_reference', 'klass_value': klass})
            continue
        image = None
        if klass:
            image, p = decode_value(raw, p)
            assert image < len(images)
        patch_count, p = decode_value(raw, p)
        assert 0 <= patch_count < 30000
        slots = []
        for _ in range(patch_count):
            slot, p = decode_value(raw, p)
            assert 0 <= slot < len(got_records)
            slots.append(slot)
        string_slots = [s for s in slots if got_records[s]['first_values'][:2] == [17, 0]]
        native_us = {got_records[s]['first_values'][2] for s in string_slots}
        il_us = {r['us_index'] for r in il_rows}
        method_records.append({'method_token': token, 'method': il_rows[0]['method'], 'status': 'exact_string_set_match' if native_us == il_us else 'string_set_difference', 'method_info_blob_offset': blob_offset, 'klass_index': klass, 'klass_image': image, 'patch_count': patch_count, 'got_slots': slots, 'native_string_got_slots': string_slots, 'original_il_us': sorted(il_us), 'native_us': sorted(native_us), 'only_in_il': sorted(il_us - native_us), 'only_in_native': sorted(native_us - il_us)})
    method_status = Counter((r['status'] for r in method_records))
    plan = json.loads((WORK / 'managed_layout_plan.json').read_text('utf-8-sig'))
    planned_methods = {r['method_token'] for r in plan}
    planned_method_records = [r for r in method_records if r['method_token'] in planned_methods]
    slot_by_us = defaultdict(list)
    for row in matches:
        slot_by_us[row['first_values'][2]].append(row['got_slot'])
    report = {'elf': str(ELF), 'version': '67', 'symbols': {k: f'0x{v:08x}' for k, v in symbols.items()}, 'file_info_first20_u32': file_info, 'table_headers': {k: {f: v for f, v in row.items() if f != 'offsets'} for k, row in tables.items()}, 'images': images, 'got_patch_type_counts': dict(sorted(types.items())), 'image0_known_original_us_matches_by_type': dict(sorted(matches_by_type.items())), 'type17_image0_matching_original_us_records': len(matches), 'type17_unmatched_records': unmatched_type17, 'method_consumer_status_counts': dict(method_status), 'planned_method_consumer_status_counts': dict(Counter((r['status'] for r in planned_method_records))), 'distinct_image0_us_got_entries': len(slot_by_us), 'us_entries_with_multiple_got_slots': sum((len(s) > 1 for s in slot_by_us.values())), 'caution': 'Dump virtual addresses are not source SELF offsets. No native patch built or installed.', 'native_file_modified': False}
    for filename, data in [('actual_v67_tables.json', report), ('actual_v67_got_records.json', got_records), ('actual_v67_offset_tables.json', tables), ('actual_v67_method_consumers.json', method_records), ('actual_v67_planned_method_consumers.json', planned_method_records)]:
        (OUT / filename).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', 'utf8')
    log(f'已实际解析本作AOT v67全局符号及偏移表：GOT {len(got_records)}槽，方法表14816项；纠正旧总结错位符号地址，type17/image0有{len(matches)}项指向原DLL已知#US索引，继续核对原生方法消费者，尚不修改原生程序。')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
