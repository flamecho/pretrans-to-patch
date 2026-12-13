"""Bounded inspection of real PSV ABS32 records and tips literal loads."""
from collections import Counter, defaultdict
import hashlib
import json
import struct
import sys
from project import WORK, log, save

def u32(raw, p):
    return struct.unpack_from('<I', raw, p)[0]

def main():
    root = WORK / 'diagnostic_aot_v67_20261205'
    out = WORK / 'revision_ui_outline_20261205'
    raw = (WORK / 'diagnostic_native_source_20261205/MonoAssembliesPSP2.elf').read_bytes()
    headers = [struct.unpack_from('<8I', raw, 52 + 32 * i) for i in range(5)]

    def fileoff(va):
        for typ, offset, addr, _, size, _, _, _ in headers:
            if typ == 1 and addr <= va < addr + size:
                return offset + va - addr
        raise ValueError(hex(va))
    source_got_addr = 2211476208 - 18395136
    got = u32(raw, fileoff(source_got_addr))
    assert headers[1][2] <= got < got + 96300 <= headers[1][2] + headers[1][5], hex(got)
    reloc = headers[2]
    assert reloc[4] % 12 == 0
    kinds = Counter()
    short = Counter()
    abs_checked = 0
    abs_matches = 0
    mismatch = []
    rows = []
    for pos in range(reloc[1], reloc[1] + reloc[4], 12):
        bits, addend, offset = struct.unpack_from('<III', raw, pos)
        typ = bits & 15
        sym = bits >> 4 & 15
        code = bits >> 8 & 255
        dat = bits >> 16 & 15
        code2 = bits >> 20 & 255
        dist = bits >> 28
        short[typ] += 1
        kinds[code, code2] += 1
        if typ != 0:
            continue
        assert dat < 2 and sym < 2
        assert offset + 4 <= headers[dat][4]
        f = headers[dat][1] + offset
        if code == 2:
            abs_checked += 1
            actual = u32(raw, f)
            wanted = headers[sym][2] + addend & 4294967295
            if actual == wanted:
                abs_matches += 1
            elif len(mismatch) < 10:
                mismatch.append({'p': pos, 'bits': bits, 'addend': addend, 'offset': offset, 'actual': actual, 'wanted': wanted})
            rows.append({'record_file_offset': pos, 'source_file_offset': f, 'source_segment': dat, 'source_offset': offset, 'target_segment': sym, 'addend': addend, 'raw_target_va': actual, 'expected_va': wanted, 'code2': code2, 'dist2': dist})
    gotrows = json.loads((root / 'actual_v67_got_records.json').read_text('utf-8'))
    string_slots = {r['got_slot']: r['first_values'][2] for r in gotrows if r['first_values'][:2] == [17, 0]}
    strings_by_address = {got + slot * 4: (slot, us) for slot, us in string_slots.items()}
    managed = json.loads((WORK / 'managed_full/Assembly-CSharp.dll.json').read_text('utf-8-sig'))
    inventory = json.loads((WORK / 'source_ldstr_token_inventory.json').read_text('utf-8-sig'))
    bymethod = defaultdict(list)
    for r in inventory:
        bymethod[r['method_token']].append(r)
    bysource = defaultdict(list)
    for r in rows:
        bysource[r['source_file_offset']].append(r)
    result = []
    plan = json.loads((WORK / 'managed_layout_plan.json').read_text('utf-8'))
    tokens = {r['method_token'] for r in plan}
    selected = [(t, m) for t in managed for m in t['methods'] if m['token'] in tokens]
    for t, m in selected:
        i = (m['token'] & 16777215) - 1
        a, b = struct.unpack_from('<II', raw, 8415632 + i * 4)
        start, end = (358192 + a, 358192 + b)
        loads = []
        for f in range(start, end - 4, 4):
            word = u32(raw, f)
            if word not in strings_by_address:
                continue
            if u32(raw, f - 4) != 3925868544:
                continue
            ins = u32(raw, f - 8)
            reg = ins >> 12 & 15
            if ins != 3852402688 | reg << 12:
                continue
            if u32(raw, f + 4) != 3851419648 | reg << 16 | reg << 12:
                continue
            slot, us = strings_by_address[word]
            assert len(bysource[f]) == 1, (hex(f), bysource[f])
            rr = bysource[f][0]
            assert rr['target_segment'] == 1 and rr['code2'] == 0 and (rr['dist2'] == 0), rr
            loads.append({'literal_file_offset': f, 'got_slot': slot, 'us_index': us, 'register': reg, 'relocation': rr})
        il = sorted(bymethod[m['token']], key=lambda r: r['il_offset'])
        same = [r['us_index'] for r in il] == [r['us_index'] for r in loads]
        if same:
            for a, b in zip(il, loads):
                b.update(method_token=a['method_token'], il_offset=a['il_offset'], il_operand_file_offset=a['file_offset'] + 1, source=a['text'])
        result.append({'type': t['type'], 'method': m['signature'], 'token': m['token'], 'native_start': start, 'native_end': end, 'il_ldstr_count': len(il), 'native_literal_count': len(loads), 'exact_sequence_match': same, 'loads': loads})
    report = {'source_got_addr': source_got_addr, 'got_base': got, 'record_type_counts': dict(short), 'relocation_pair_type_counts': {str(k): v for k, v in kinds.items()}, 'abs32_checked': abs_checked, 'abs32_source_value_matches': abs_matches, 'mismatches': mismatch, 'methods': [{'type': r['type'], 'il': r['il_ldstr_count'], 'native': r['native_literal_count'], 'same_order': r['exact_sequence_match']} for r in result], 'runtime_tested': False, 'native_file_modified': False}
    if not (out / 'source_abs32_relocation_records.json').exists():
        save(out / 'source_abs32_relocation_records.json', rows)
    save(out / 'planned_native_literal_loads_v2.json', result)
    save(out / 'native_string_relocation_audit_v2.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    log(f"原生文字引用只读核验：主重定位表{sum(short.values())}条，ABS32原值匹配{abs_matches}/{abs_checked}；计划方法IL/原生文字加载顺序匹配{sum((r['exact_sequence_match'] for r in result))}/{len(result)}。仍未修改原生模块或安装。")
if __name__ == '__main__':
    main()
