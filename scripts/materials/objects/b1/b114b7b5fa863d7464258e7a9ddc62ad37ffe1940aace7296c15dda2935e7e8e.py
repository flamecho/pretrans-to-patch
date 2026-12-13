"""Translate the 1.0.2 native display dictionary without changing puzzle keys or IDs."""
import argparse
from bisect import bisect_right
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import struct
TABLE, END = (532572, 533772)
BUILD_ID = 'aceb26eaf5c8d5401de04c6e5024dabd7393ea7d000000000000000000000000'
PADDING = ((371424, 372736), (527960, 528384), (561484, 565248))

def u(data, p):
    return struct.unpack_from('<I', data, p)[0]

def string(data, p):
    return data[p:data.index(0, p)].decode('utf-8')

def references(native):
    result = defaultdict(set)
    for field, info in struct.iter_unpack('<II', native[372788:372788 + 52080]):
        if info == 23:
            result[u(native, field)].add(field)
    words = struct.unpack_from('<%dI' % (371424 // 4), native)
    for i, x in enumerate(words):
        a = i * 4
        if x & 259981312 != 85917696:
            continue
        ptr = a + 8 + (x & 4095 if x & 1 << 23 else -(x & 4095))
        if not 0 <= ptr < len(native) - 4:
            continue
        register = x >> 12 & 15
        relative = u(native, ptr)
        for j in range(i + 1, min(i + 42, len(words))):
            y = words[j]
            if y >> 16 & 15 != 15 or y & 15 != register or y & 267325424 not in (9371648, 126812160, 127860736):
                continue
            absolute = j * 4 + 8 + relative & 4294967295
            result[absolute].add(j * 4)
    return result

def ips(records):
    out = bytearray(b'PATCH')
    for offset, blob in sorted(records.items()):
        assert offset >= 0 and offset + 256 < 16777216 and (0 < len(blob) <= 65535)
        out.extend((offset + 256).to_bytes(3, 'big'))
        out.extend(len(blob).to_bytes(2, 'big'))
        out.extend(blob)
    out.extend(b'EOF')
    return bytes(out)

def apply_ips(native, patch, mapped_size=565248):
    out = bytearray(native)
    out.extend(b'\x00' * (mapped_size - len(out)))
    assert patch[:5] == b'PATCH' and patch[-3:] == b'EOF'
    p = 5
    last = 0
    while p < len(patch) - 3:
        addr = int.from_bytes(patch[p:p + 3], 'big') - 256
        size = int.from_bytes(patch[p + 3:p + 5], 'big')
        p += 5
        assert addr >= last and size and (addr + size <= len(out))
        out[addr:addr + size] = patch[p:p + size]
        p += size
        last = addr + size
    assert p == len(patch) - 3
    return out

def original_puzzle_labels(native):
    old, limit = (108048, 108224)
    start = 371424
    helper = start + limit - old
    terms = helper + 12
    code = bytearray(native[old:limit])

    def at(address):
        return start + address - old

    def p32(address, value):
        struct.pack_into('<I', code, address - old, value)

    def branch(source, target, link=False):
        rel = target - source - 8
        assert rel % 4 == 0 and -(1 << 25) <= rel < 1 << 25
        return (3942645760 if link else 3925868544) | rel // 4 & 16777215
    for addr in (108084, 108148, 108160, 108192):
        raw = u(native, addr)
        assert raw >> 24 == 235
        dest = addr + 8 + ((raw & 16777215) - (1 << 24 if raw & 1 << 23 else 0)) * 4
        p32(addr, branch(at(addr), dest, True))
    for literal, reader, target in ((108208, 108072, None), (108212, 108092, None), (108216, 108128, terms), (108220, 108180, None)):
        source = reader + 8 + u(native, literal) & 4294967295
        if target is not None:
            assert source == TABLE
        p32(literal, (target if target is not None else source) - at(reader) - 8 & 4294967295)
    assert u(native, 108120) == 3766812805
    p32(108120, 3785359365)
    p32(108132, branch(at(108132), helper))
    code.extend(struct.pack('<III', u(native, 108132), u(native, 108128), branch(helper + 8, at(108136))))
    assert start + len(code) == terms
    for addr in range(TABLE, END, 12):
        code.extend(struct.pack('<I', u(native, addr) - (helper + 4 + 8) & 4294967295))
    edits = {start: bytes(code)}
    for addr in (108460, 108496):
        assert u(native, addr) == branch(addr, old, True)
        edits[addr] = struct.pack('<I', branch(addr, start, True))
    return (start + len(code), edits)

def build(work):
    nso = (work / 'main').read_bytes()
    native = (work / 'main.flat').read_bytes()
    assert nso[64:96].hex() == BUILD_ID
    assert len(native) == 561484 and u(native, 4) + u(native, 16) == 565248
    rows = json.loads((work / 'translation_audit.json').read_text('utf-8'))['glossary']
    assert len(rows) == 105
    assigned = {}
    by_field = {}
    expected = {}
    adaptations = []
    for row in rows:
        record = row['record']
        assert TABLE <= record < END and (record - TABLE) % 12 == 0
        match = re.fullmatch('【([^】]+)】(.+)', row['translation'])
        assert match
        word, desc = match.groups()
        if '%s' in row['term']:
            assert (record - TABLE) // 12 == 10 and word == '远野纱夜'
            word = '远野%s'
        if '%s' in row['desc']:
            assert (record - TABLE) // 12 == 33 and desc.count('远野纱夜') == 1
            desc = desc.replace('远野纱夜', '远野%s')
        assert word.count('%s') == row['term'].count('%s') and desc.count('%s') == row['desc'].count('%s')
        desc_field = next((p for p in (record + 4, record + 8) if u(native, p) == row['desc_offset']))
        for field, text in ((record, word), (desc_field, desc)):
            assert field not in by_field or by_field[field] == text
            by_field[field] = text
        expected[record] = (word, desc)
        if row['match'] == 'supplemental':
            adaptations.append(row)
    assert len(by_field) == 205
    refs = references(native)
    desc_starts = sorted({row['desc_offset'] for row in rows})
    intervals = [(p, native.index(0, p) + 1) for p in desc_starts]
    assert all((b <= c for (a, b), (c, d) in zip(intervals, intervals[1:])))
    protected = set()
    for pointer, fields in refs.items():
        ix = bisect_right(desc_starts, pointer) - 1
        if ix < 0:
            continue
        start, end = intervals[ix]
        if start <= pointer < end and any((not TABLE <= f < END for f in fields)):
            protected.add(start)
    end_shadow, shadow = original_puzzle_labels(native)
    safe = [pair for pair in intervals if pair[0] not in protected]
    for start, end in PADDING:
        assert start >= len(native) or not any(native[start:end])
        if start == 371424:
            start = end_shadow
        safe.append((start, end))
    free = [list(pair) for pair in safe]
    writes = dict(shadow)
    location = {}
    string_ranges = []
    for text in sorted(set(by_field.values()), key=lambda s: (-len(s.encode()), s)):
        value = text.encode('utf-8') + b'\x00'
        candidates = [(end - start, i) for i, (start, end) in enumerate(free) if end - start >= len(value)]
        assert candidates, ('No verified string storage', len(value), len(writes))
        _, index = min(candidates)
        addr = free[index][0]
        free[index][0] += len(value)
        assert addr not in writes
        writes[addr] = value
        location[text] = addr
        string_ranges.append([addr, len(value)])
    for field, text in by_field.items():
        writes[field] = struct.pack('<I', location[text])
    patch = ips(writes)
    actual = apply_ips(native, patch)
    for field, text in by_field.items():
        assert string(actual, u(actual, field)) == text
    assert actual[END:534384] == native[END:534384], 'Puzzle tables changed'
    for pointer, fields in refs.items():
        if 372736 <= pointer < 527960 and any((not TABLE <= f < END for f in fields)):
            length = native.find(0, pointer) - pointer + 1
            assert length > 0 and actual[pointer:pointer + length] == native[pointer:pointer + length], hex(pointer)
    for p, info in struct.iter_unpack('<II', native[372788:372788 + 52080]):
        assert actual[p:p + 4] == native[p:p + 4] or TABLE <= p < END, hex(p)
    out = work / 'dictionary_candidate'
    out.mkdir(exist_ok=True)
    (out / (BUILD_ID + '.ips')).write_bytes(patch)
    result = {'build_id': BUILD_ID, 'display_fields': len(by_field), 'strings': len(location), 'protected_description_strings': len(protected), 'used_bytes': sum((n for p, n in string_ranges)), 'table_offset': TABLE, 'display_translations': {str(k): v for k, v in by_field.items()}, 'storage': string_ranges, 'puzzle_heads_preserved': True, 'supplemental': adaptations, 'ips_sha256': hashlib.sha256(patch).hexdigest(), 'unlock_tables_preserved': True}
    (out / 'dictionary_summary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Dictionary IPS data readback PASS', len(by_field), 'fields', len(location), 'strings', len(patch), 'IPS bytes', flush=True)
    return (actual, result)
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    build(p.parse_args().work)
