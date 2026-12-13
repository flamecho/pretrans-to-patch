"""Patch proven UTF-8 UI storage and relocated pointers; preserve all code."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
WORK = Path(__file__).resolve().parent

def sha(data):
    return hashlib.sha256(data).hexdigest()

def encode_ips32(before, after):
    assert len(before) == len(after)
    output = bytearray(b'IPS32')
    position = 0
    segments = []
    while position < len(before):
        if before[position] == after[position]:
            position += 1
            continue
        start = position
        while position < len(before) and position - start < 65535 and (before[position] != after[position]):
            position += 1
        data = after[start:position]
        output.extend(struct.pack('>IH', start + 256, len(data)))
        output.extend(data)
        segments.append({'offset': start, 'length': len(data)})
    output.extend(b'EEOF')
    return (bytes(output), segments)

def apply_ips32(before, patch):
    assert patch[:5] == b'IPS32'
    after = bytearray(before)
    position = 5
    while patch[position:position + 4] != b'EEOF':
        offset, size = struct.unpack_from('>IH', patch, position)
        position += 6
        assert size and offset >= 256
        target = offset - 256
        assert target + size <= len(after)
        after[target:target + size] = patch[position:position + size]
        position += size
    assert position + 4 == len(patch)
    return bytes(after)

def main():
    original = (WORK / 'main.flat').read_bytes()
    nso = (WORK / 'main').read_bytes()
    records = json.loads((WORK / 'native_translation_ledger.json').read_text('utf-8'))
    active = [r for r in records if r.get('wording_frozen')]
    assert len({r['offset'] for r in active}) == len(active)
    patched = bytearray(original)
    free = []
    redirect = []
    allowed = set()
    ledger = []
    for row in active:
        start = row['offset']
        source = row['source'].encode('utf-8') + b'\x00'
        target = row['translation'].encode('utf-8') + b'\x00'
        assert original[start:start + len(source)] == source
        assert not row.get('interior_references'), row
        assert row['references'], row
        if len(target) <= len(source):
            patched[start:start + len(source)] = target + b'\x00' * (len(source) - len(target))
            if len(source) > len(target):
                free.append([start + len(target), len(source) - len(target)])
            destination = start
        else:
            assert all((ref['kind'] == 'relr_pointer' for ref in row['references'])), row
            redirect.append((row, target))
            destination = None
        allowed.update(range(start, start + len(source)))
        ledger.append({'source_offset': start, 'source': row['source'], 'translation': row['translation'], 'destination': destination, 'source_bytes': len(source), 'target_bytes': len(target), 'classification': row['classification'], 'references': row['references']})
    by_offset = {r['source_offset']: r for r in ledger}
    for row, target in sorted(redirect, key=lambda pair: len(pair[1]), reverse=True):
        choices = [(size, index, offset) for index, (offset, size) in enumerate(free) if size >= len(target)]
        assert choices, ('no_owned_literal_capacity', row, len(target), sorted(free, key=lambda x: x[1])[-5:])
        size, index, destination = min(choices)
        patched[destination:destination + len(target)] = target
        free[index] = [destination + len(target), size - len(target)]
        by_offset[row['offset']]['destination'] = destination
        for ref in row['references']:
            field = ref['field']
            assert struct.unpack_from('<Q', original, field)[0] == row['offset']
            struct.pack_into('<Q', patched, field, destination)
            allowed.update(range(field, field + 8))
    assert all((a == b or i in allowed for i, (a, b) in enumerate(zip(original, patched))))
    code_size = struct.unpack_from('<I', nso, 24)[0]
    assert patched[:code_size] == original[:code_size]
    for row in ledger:
        start = row['destination']
        end = patched.index(0, start)
        assert patched[start:end].decode('utf-8') == row['translation']
        for ref in row['references']:
            if ref['kind'] == 'relr_pointer':
                assert struct.unpack_from('<Q', patched, ref['field'])[0] == start
            else:
                assert start == row['source_offset']
    inverse = bytearray(patched)
    for row in ledger:
        start = row['source_offset']
        size = row['source_bytes']
        inverse[start:start + size] = original[start:start + size]
        for ref in row['references']:
            if ref['kind'] == 'relr_pointer':
                field = ref['field']
                inverse[field:field + 8] = original[field:field + 8]
    assert inverse == original
    patch, segments = encode_ips32(original, patched)
    assert apply_ips32(original, patch) == patched
    out = WORK / 'native_ready'
    out.mkdir(exist_ok=True)
    build_id = nso[64:96].hex().upper()
    path = out / (build_id + '.ips')
    assert not path.exists()
    path.write_bytes(patch)
    (out / 'main.patched.flat').write_bytes(patched)
    report = {'status': 'PASS', 'build_id': build_id, 'source_nso_sha256': sha(nso), 'source_flat_sha256': sha(original), 'patched_flat_sha256': sha(patched), 'ips32_sha256': sha(patch), 'ips32_bytes': len(patch), 'ips_segments': segments, 'visible_entries': len(active), 'relocated_entries': len(redirect), 'translations': ledger, 'code_bytes_unchanged': True, 'relocation_directory_unchanged': True, 'owned_literal_and_declared_pointer_inverse_equals_source': True, 'no_nso_header_changes': True, 'no_emulator_configuration': True, 'runtime_tested': False}
    (out / 'proof.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: report[k] for k in ['status', 'visible_entries', 'relocated_entries', 'ips32_bytes', 'code_bytes_unchanged', 'build_id']}, ensure_ascii=False))
if __name__ == '__main__':
    main()
