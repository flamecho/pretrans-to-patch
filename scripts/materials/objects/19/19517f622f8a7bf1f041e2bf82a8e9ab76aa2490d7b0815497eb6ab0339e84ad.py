"""Build a diagnostic DLL by modifying only safe original #US allocations.

No metadata writer, new method, heap relocation, IL edit or native-code edit is
used. This deliberately leaves unresolved fields untouched for separate work.
"""
from collections import defaultdict
from pathlib import Path
import hashlib
import json
import struct
import sys
WORK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORK))
from project import log
OUT = Path(__file__).resolve().parent
SOURCE = WORK / 'dec/Media/Managed/Assembly-CSharp.dll'
EXPECTED_SHA = 'eb9a3ee10ce1caa7a4701508eaa79e94853f9fe2ac981eb4b980a7c716c1b472'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def u16(data, offset):
    return struct.unpack_from('<H', data, offset)[0]

def u32(data, offset):
    return struct.unpack_from('<I', data, offset)[0]

def compressed_uint(data, offset):
    first = data[offset]
    if first < 128:
        return (first, 1)
    if first < 192:
        return ((first & 63) << 8 | data[offset + 1], 2)
    if first < 224:
        return ((first & 31) << 24 | int.from_bytes(data[offset + 1:offset + 4], 'big'), 4)
    raise ValueError('Invalid compressed integer')

def encode_uint(value):
    if value < 128:
        return bytes([value])
    if value < 16384:
        return (value | 32768).to_bytes(2, 'big')
    if value < 536870912:
        return (value | 3221225472).to_bytes(4, 'big')
    raise ValueError('Compressed integer overflow')

def metadata_streams(data):
    pe = u32(data, 60)
    assert data[pe:pe + 4] == b'PE\x00\x00'
    section_count = u16(data, pe + 6)
    optional_size = u16(data, pe + 20)
    optional = pe + 24
    assert u16(data, optional) == 267
    sections = pe + 24 + optional_size

    def rva_to_file(rva):
        for i in range(section_count):
            s = sections + 40 * i
            virtual_size, virtual_address, raw_size, raw_offset = struct.unpack_from('<IIII', data, s + 8)
            if virtual_address <= rva < virtual_address + max(virtual_size, raw_size):
                return raw_offset + rva - virtual_address
        raise ValueError(f'RVA not mapped: {rva:x}')
    cli_rva = u32(data, optional + 96 + 14 * 8)
    cli = rva_to_file(cli_rva)
    md = rva_to_file(u32(data, cli + 8))
    assert data[md:md + 4] == b'BSJB'
    version_length = u32(data, md + 12)
    cursor = md + 16 + version_length
    stream_count = u16(data, cursor + 2)
    cursor += 4
    streams = {}
    for _ in range(stream_count):
        offset, length = struct.unpack_from('<II', data, cursor)
        end = data.index(0, cursor + 8)
        name = data[cursor + 8:end].decode('ascii')
        streams[name] = {'offset': md + offset, 'size': length}
        cursor = end + 4 & ~3
    return streams

def decode_us(data, position):
    length, prefix = compressed_uint(data, position)
    assert length >= 1 and length % 2 == 1
    return (data[position + prefix:position + prefix + length - 1].decode('utf-16le'), prefix + length)

def encode_us(text):
    utf16 = text.encode('utf-16le')
    units = struct.unpack('<' + 'H' * (len(utf16) // 2), utf16)
    flag = any((unit >> 8 != 0 or unit & 255 in range(1, 9) or unit & 255 in range(14, 32) or (unit & 255 in (39, 45, 127)) for unit in units))
    payload = utf16 + bytes([int(flag)])
    return encode_uint(len(payload)) + payload

def main():
    source = SOURCE.read_bytes()
    assert sha(source) == EXPECTED_SHA
    streams = metadata_streams(source)
    assert '#~' in streams and '#-' not in streams
    us = streams['#US']
    inventory = json.loads((WORK / 'source_ldstr_token_inventory.json').read_text('utf-8-sig'))
    plan = json.loads((WORK / 'managed_layout_plan.json').read_text('utf-8-sig'))
    by_location = {(r['method_token'], r['il_offset']): r for r in inventory}
    by_slot = defaultdict(list)
    for row in inventory:
        by_slot[row['us_index']].append(row)
    planned = {}
    unsupported_op = []
    targets = defaultdict(list)
    for row in plan:
        location = (row['method_token'], row['il_offset'])
        assert location not in planned
        planned[location] = row
        if row.get('source_op', 'ldstr') != 'ldstr':
            unsupported_op.append(row)
            continue
        original = by_location[location]
        assert original['text'] == row['source']
        targets[original['us_index']].append(row)
    result = bytearray(source)
    approved = []
    deferred = []
    covered_locations = set()
    for index, rows in sorted(targets.items()):
        consumers = by_slot[index]
        target_set = {r['target'] for r in rows}
        unplanned = [r for r in consumers if (r['method_token'], r['il_offset']) not in planned]
        original_text, capacity = decode_us(source, us['offset'] + index)
        assert all((r['text'] == original_text for r in consumers))
        reasons = []
        if len(target_set) != 1:
            reasons.append('conflicting_frozen_targets')
        if unplanned:
            reasons.append('unscoped_shared_consumers')
        target = next(iter(target_set)) if len(target_set) == 1 else None
        encoded = encode_us(target) if target is not None else b''
        if target is not None and len(encoded) > capacity:
            reasons.append('target_exceeds_original_allocation')
        record = {'us_index': index, 'source': original_text, 'targets': sorted(target_set), 'original_allocation_bytes': capacity, 'target_encoded_bytes': len(encoded), 'planned_fields': [r.get('id', f"{r['method_token']:08x}:{r['il_offset']:x}") for r in rows], 'consumers': consumers, 'unscoped_consumers': unplanned}
        if reasons:
            record['reasons'] = reasons
            deferred.append(record)
            continue
        position = us['offset'] + index
        assert position + capacity <= us['offset'] + us['size']
        result[position:position + capacity] = encoded + bytes(capacity - len(encoded))
        assert decode_us(result, position)[0] == target
        record.update({'file_offset': position, 'allocated_bytes': capacity, 'padding_bytes': capacity - len(encoded), 'target': target})
        approved.append(record)
        covered_locations.update(((r['method_token'], r['il_offset']) for r in rows))
    changed_by_slot = {r['us_index']: r['target'] for r in approved}
    for index, consumers in by_slot.items():
        expected = changed_by_slot.get(index, consumers[0]['text'])
        assert decode_us(result, us['offset'] + index)[0] == expected
    assert len(result) == len(source)
    allowed = bytearray(len(source))
    last_end = 0
    for row in approved:
        start, size = (row['file_offset'], row['allocated_bytes'])
        assert start >= last_end
        last_end = start + size
        allowed[start:last_end] = b'\x01' * size
    differences = [i for i, (old, new) in enumerate(zip(source, result)) if old != new]
    assert all((allowed[i] for i in differences))
    assert metadata_streams(result) == streams
    candidate = OUT / 'Media/Managed/Assembly-CSharp.dll'
    candidate.parent.mkdir(parents=True, exist_ok=True)
    assert not candidate.exists(), 'Do not overwrite an existing diagnostic candidate'
    candidate.write_bytes(result)
    reread = candidate.read_bytes()
    assert reread == result
    report = {'status': 'static_verified_original_layout_diagnostic_not_complete_patch', 'source': str(SOURCE), 'source_sha256': sha(source), 'candidate': str(candidate), 'candidate_sha256': sha(reread), 'bytes': len(result), 'changed_bytes': len(differences), 'metadata_streams': streams, 'all_bytes_outside_approved_original_us_allocations_unchanged': True, 'all_original_il_type_method_tables_and_mvid_unchanged': True, 'all_original_ldstr_consumers_checked': len(inventory), 'safe_original_slots': len(approved), 'covered_planned_fields': len(covered_locations), 'planned_fields': len(plan), 'deferred_original_slots': len(deferred), 'unsupported_opcode_fields': len(unsupported_op), 'untranslated_planned_fields': len(plan) - len(covered_locations), 'new_methods': 0, 'native_aot_modified': False, 'runtime_tested': False, 'limitations': ['Deferred targets retain Japanese; no frozen translation shortened.', 'Default names, history alias helper and cached text width helper remain original.', 'This is an isolated startup compatibility candidate, not a complete release.']}
    (OUT / 'safe_slot_ledger.json').write_text(json.dumps(approved, ensure_ascii=False, indent=2) + '\n', 'utf8')
    (OUT / 'deferred_slot_ledger.json').write_text(json.dumps(deferred, ensure_ascii=False, indent=2) + '\n', 'utf8')
    (OUT / 'unsupported_opcode_fields.json').write_text(json.dumps(unsupported_op, ensure_ascii=False, indent=2) + '\n', 'utf8')
    (OUT / 'original_layout_candidate.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', 'utf8')
    log(f'原布局托管诊断候选完成：仅原#US槽内安全替换{len(approved)}槽/{len(covered_locations)}字段，原方法/IL/元数据/MVID及槽外字节不变；{len(plan) - len(covered_locations)}字段暂留待解。不安装、不称完整汉化，未运行游戏。')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
