"""Discover FD's original v67 symbols/tables; no MAIN addresses are reused."""
from collections import Counter, defaultdict
from pathlib import Path
import re
import struct
import sys
from fd_common import ROOT, OLD, MAIN, load, save, sha, log

def u32(data, position):
    return struct.unpack_from('<I', data, position)[0]

def decode(data, position):
    first = data[position]
    if first < 128:
        return (first, position + 1)
    if first < 192:
        return ((first & 63) << 8 | data[position + 1], position + 2)
    if first != 255:
        return ((first & 31) << 24 | int.from_bytes(data[position + 1:position + 4], 'big'), position + 4)
    return (int.from_bytes(data[position + 1:position + 5], 'big', signed=True), position + 5)

def offset_table(data, position):
    count, group_size, groups, index_size = struct.unpack_from('<4I', data, position)
    assert group_size and groups == (count + group_size - 1) // group_size and (index_size in (2, 4))
    indices = struct.unpack_from('<' + ('H' if index_size == 2 else 'I') * groups, data, position + 16)
    base = position + 16 + groups * index_size
    result = []
    for group, relative in enumerate(indices):
        value, cursor = decode(data, base + relative)
        result.append(value)
        for index in range(1, min(group_size, count - group * group_size)):
            delta, cursor = decode(data, cursor)
            value += delta
            result.append(value)
    assert len(result) == count
    return {'count': count, 'group_size': group_size, 'groups': groups, 'index_size': index_size, 'offsets': result}

def main():
    path = ROOT / 'native_source/MonoAssembliesPSP2.elf'
    data = path.read_bytes()
    assert sha(path) == '1dfa4884f6ec136ad3e4d5d3a57ac9acbbb4e1b00a6bfc99bb07ff8c7524cb3e'
    headers = [struct.unpack_from('<8I', data, 52 + 32 * i) for i in range(5)]

    def off(va):
        for typ, start, addr, _, size, _, _, _ in headers:
            if typ == 1 and addr <= va < addr + size:
                return start + va - addr
        raise ValueError(hex(va))

    def va(position):
        for typ, start, addr, _, size, _, _, _ in headers:
            if typ == 1 and start <= position < start + size:
                return addr + position - start
        raise ValueError(hex(position))

    def cstring(addr):
        start = off(addr)
        end = data.index(0, start)
        assert end - start < 2048
        return data[start:end].decode('ascii')

    def references_to_name(name):
        refs = []
        for match in re.finditer(re.escape(name + b'\x00'), data):
            if match.start() and data[match.start() - 1] != 0:
                continue
            needle = struct.pack('<I', va(match.start()))
            refs.extend((m.start() for m in re.finditer(re.escape(needle), data[:headers[1][1] + headers[1][4]]) if m.start() % 4 == 0))
        return refs
    assembly_refs = references_to_name(b'mono_aot_assembly_name')
    matching = [p for p in assembly_refs if cstring(u32(data, p + 4)) == 'Assembly-CSharp']
    assert len(matching) == 1
    assembly_ref = matching[0]
    start = max((p for p in references_to_name(b'methods') if p < assembly_ref))
    symbols = {}
    cursor = start
    while True:
        name, value = struct.unpack_from('<II', data, cursor)
        if not name:
            break
        name = cstring(name)
        assert name and all((32 <= ord(c) < 127 for c in name)) and (name not in symbols)
        symbols[name] = value
        cursor += 8
    assert cstring(symbols['mono_aot_version']) == '67'
    assert cstring(symbols['mono_aot_assembly_name']) == 'Assembly-CSharp'
    metadata = load(ROOT / 'source_metadata_lock.json')
    assert cstring(symbols['mono_assembly_guid']).lower() == metadata['mvid'].lower()
    tables = {name: offset_table(data, off(symbols[name])) for name in ['method_info_offsets', 'got_info_offsets', 'ex_info_offsets', 'class_info_offsets']}
    info = struct.unpack_from('<20I', data, off(symbols['mono_aot_file_info']))
    assert info[0] == tables['got_info_offsets']['count'] and info[3] == tables['method_info_offsets']['count']
    inventory = load(ROOT / 'source_ldstr_inventory.json')
    strings_by_index = defaultdict(list)
    strings_by_method = defaultdict(list)
    for row in inventory:
        strings_by_index[row['us_index']].append(row)
        strings_by_method[row['method_token']].append(row)
    blob = off(symbols['blob'])
    got_rows = []
    for slot, relative in enumerate(tables['got_info_offsets']['offsets']):
        p = blob + relative
        values = []
        for _ in range(3):
            value, p = decode(data, p)
            values.append(value)
        got_rows.append({'got_slot': slot, 'file_offset': blob + relative, 'first_values': values})
    got_pointer = off(symbols['mono_aot_got_addr'])
    got_base = u32(data, got_pointer)
    print('symbols', {k: hex(v) for k, v in symbols.items()})
    print('file_info', list(info), 'got_base', hex(got_base))
    code_offsets = off(symbols['code_offsets'])
    methods_base = symbols.get('methods')
    assert methods_base is not None, 'Discover the actual methods base before consumer inspection.'
    code_base = off(methods_base)
    string_addresses = {got_base + row['got_slot'] * 4: row for row in got_rows if row['first_values'][:2] == [17, 0]}
    relocations = defaultdict(list)
    reloc = headers[2]
    assert reloc[4] % 12 == 0
    abs_count = 0
    for p in range(reloc[1], reloc[1] + reloc[4], 12):
        bits, addend, relative = struct.unpack_from('<III', data, p)
        form, target, code, source, code2, distance = (bits & 15, bits >> 4 & 15, bits >> 8 & 255, bits >> 16 & 15, bits >> 20 & 255, bits >> 28)
        if form != 0 or code != 2:
            continue
        assert source < 2 and target < 2 and (relative + 4 <= headers[source][4])
        f = headers[source][1] + relative
        assert u32(data, f) == headers[target][2] + addend & 4294967295
        abs_count += 1
        relocations[f].append({'record_file_offset': p, 'bits': bits, 'source_segment': source, 'target_segment': target, 'addend': addend, 'offset': relative, 'code2': code2, 'dist2': distance})
    planned_tokens = {row['method_token'] for row in load(OLD / 'build/managed_patch_plan.json')}
    methods = load(ROOT / 'source_method_headers.json')
    selected = [m for m in methods if m['token'] in planned_tokens or re.match('^Sqt\\.tips(?:_|$)', m['owner']) or m['owner'].endswith('.keyvalue')]
    consumers, mismatches = ([], [])
    for method in selected:
        rid = (method['token'] & 16777215) - 1
        a, b = struct.unpack_from('<II', data, code_offsets + rid * 4)
        begin, end = (code_base + a, code_base + b)
        loads = []
        for f in range(begin + 8, end - 4, 4):
            word = u32(data, f)
            if word not in string_addresses or u32(data, f - 4) != 3925868544:
                continue
            instruction = u32(data, f - 8)
            register = instruction >> 12 & 15
            if instruction != 3852402688 | register << 12:
                continue
            if u32(data, f + 4) != 3851419648 | register << 16 | register << 12:
                continue
            slot = string_addresses[word]
            assert len(relocations[f]) == 1
            loads.append({'literal_file_offset': f, 'got_slot': slot['got_slot'], 'us_index': slot['first_values'][2], 'register': register, 'relocation': relocations[f][0]})
        il = sorted(strings_by_method[method['token']], key=lambda row: row['il_offset'])
        same = [row['us_index'] for row in il] == [row['us_index'] for row in loads]
        if same:
            for row, native in zip(il, loads):
                native.update(method_token=row['method_token'], il_offset=row['il_offset'], source=row['text'], dll_file_offset=row['file_offset'])
        elif method['token'] in planned_tokens:
            mismatches.append({'method': method['signature'], 'il': len(il), 'native': len(loads)})
        consumers.append({'token': method['token'], 'owner': method['owner'], 'signature': method['signature'], 'native_start': begin, 'native_end': end, 'exact_sequence_match': same, 'loads': loads})
    save(ROOT / 'aot_symbols.json', symbols)
    save(ROOT / 'aot_offset_tables.json', tables)
    save(ROOT / 'aot_got_records.json', got_rows)
    save(ROOT / 'aot_native_consumers.json', consumers)
    save(ROOT / 'aot_audit.json', {'elf_sha256': sha(path), 'globals_file_offset': start, 'code_offsets_file_offset': code_offsets, 'code_base_file_offset': code_base, 'blob_file_offset': blob, 'got_base': got_base, 'file_info': list(info), 'program_headers': headers, 'abs32_records_checked': abs_count, 'planned_methods': len(planned_tokens), 'planned_sequence_mismatches': mismatches, 'got_types': dict(Counter((r['first_values'][0] for r in got_rows))), 'runtime_tested': False})
    assert not mismatches, mismatches
    log(f"FD源AOT v67已独立解析：GOT{len(got_rows)}槽，方法偏移{tables['method_info_offsets']['count']}项；{len(planned_tokens)}个界面方法IL/原生加载序列逐一一致，ABS32 {abs_count}条核对通过。未套用MAIN地址或新增helper。")
if __name__ == '__main__':
    main()
