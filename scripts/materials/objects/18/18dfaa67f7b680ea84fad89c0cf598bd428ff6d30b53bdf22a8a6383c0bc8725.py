"""Build bounded text-table replacements and exact-build native data-only IPS32."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import native_context as native
from rebuild_scripts import codec
HERE = Path(__file__).resolve().parent

def main():
    encode, decode = codec()
    rows = json.loads((HERE / 'reports/table_layout_frozen.json').read_text('utf-8'))
    groups = defaultdict(list)
    for row in rows:
        groups[row['file']].append(row)
    proofs = {}
    for name, fields in groups.items():
        original = (HERE / 'original_members/GAME' / name).read_bytes()
        count, offset = struct.unpack_from('<II', original)
        assert offset == 8
        if fields[0]['format'] == 'u16_relative_pool':
            assert len(fields) == count
            offsets = []
            pool = bytearray()
            for row in fields:
                offsets.append(len(pool))
                pool.extend(encode(row['translation']) + b'\x00')
            assert max(offsets) < 65536
            output = struct.pack('<II', count, 8) + struct.pack('<' + 'H' * count, *offsets) + pool
            for row, at in zip(fields, offsets):
                start = 8 + count * 2 + at
                end = output.index(0, start)
                assert decode(output[start:end]) == row['translation']
            untouched = 'Header count/order retained; relative u16 pool offsets rebuilt and read back'
        else:
            output = bytearray(original)
            reverse = bytearray(original)
            for row in fields:
                start = row['offset']
                cap = row['capacity']
                value = encode(row['translation']) + b'\x00'
                assert len(value) <= cap, (name, row['row'], len(value), cap)
                output[start:start + cap] = value + b'\xff' * (cap - len(value))
                assert decode(bytes(output[start:start + len(value) - 1])) == row['translation']
                reverse[start:start + cap] = output[start:start + cap]
            allowed = set((i for row in fields for i in range(row['offset'], row['offset'] + row['capacity'])))
            assert all((a == b or i in allowed for i, (a, b) in enumerate(zip(original, output))))
            untouched = 'Fixed stride and all bytes outside owned string cells identical'
        target = HERE / 'scripts_ready' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(output)
        proofs[name] = {'fields': len(fields), 'original_bytes': len(original), 'output_bytes': len(output), 'output_sha256': hashlib.sha256(output).hexdigest(), 'preservation': untouched}
    native_rows = json.loads((HERE / 'reports/native_translations_frozen.json').read_text('utf-8'))
    patched = bytearray(native.RAW)
    edits = []
    refs = json.loads((HERE / 'reports/native_address_references.json').read_text('utf-8'))
    for row in native_rows:
        at = row['offset']
        size = row['bytes'] + 1
        old = row['source'].encode('utf-8') + b'\x00'
        assert native.RAW[at:at + size] == old
        new = row['translation'].encode('utf-8') + b'\x00'
        assert len(new) <= size
        value = new.ljust(size, b'\x00')
        machine_refs = []
        for ref in refs:
            pc = ref['pc']
            if ref['add'] != pc + 4 or not at <= ref['target'] < at + size:
                continue
            first = list(native.MD.disasm(native.RAW[pc:pc + 8], pc))
            if len(first) != 2 or first[0].mnemonic != 'adrp' or first[1].mnemonic != 'add':
                continue
            if first[1].op_str.split(',')[1].strip() != first[0].op_str.split(',')[0].strip():
                continue
            actual_target = int(first[0].op_str.split('#')[1], 16) + int(first[1].op_str.split('#')[1], 16)
            if not at <= actual_target < at + size:
                continue
            assert actual_target == at, ('Interior reference needs shared literal treatment', row, ref)
            machine_refs.append(pc)
        assert machine_refs, (row['source'], 'No verified display consumer')
        assert not any((r['resolved'] and at < r['resolved'] < at + size for r in native.RELOCATIONS))
        patched[at:at + size] = value
        edits.append({'offset': at, 'length': size, 'source_hex': old.hex(), 'output_hex': value.hex(), 'source': row['source'], 'translation': row['translation'], 'direct_native_references': [hex(p) for p in machine_refs]})
    nso = (HERE / 'main').read_bytes()
    assert nso[:4] == b'NSO0'
    assert struct.unpack_from('<I', nso, 16)[0] >= 256
    loader = (HERE / 'reports/atmosphere_ldr_patcher.cpp').read_text('utf-8')
    parser = (HERE / 'reports/atmosphere_patcher_api.cpp').read_text('utf-8')
    assert 'NsoPatchesProtectedOffset = sizeof(NsoHeader)' in loader
    assert 'sizeof(NsoHeader) == 0x100' in (HERE / 'reports/atmosphere_ldr_types.hpp').read_text('utf-8')
    assert 'patch_offset -= offset;' in parser
    ips = bytearray(b'IPS32')
    for row in edits:
        value = bytes.fromhex(row['output_hex'])
        ips.extend(struct.pack('>IH', row['offset'] + 256, len(value)))
        ips.extend(value)
    ips.extend(b'EEOF')
    check = bytearray(native.RAW)
    pos = 5
    while ips[pos:pos + 4] != b'EEOF':
        at, length = struct.unpack_from('>IH', ips, pos)
        pos += 6
        assert at >= 256 and at - 256 + length <= len(check)
        check[at - 256:at - 256 + length] = ips[pos:pos + length]
        pos += length
    assert pos + 4 == len(ips) and check == patched
    allowed = set((i for r in edits for i in range(r['offset'], r['offset'] + r['length'])))
    assert all((a == b or i in allowed for i, (a, b) in enumerate(zip(native.RAW, check))))
    reverse = bytearray(check)
    for row in edits:
        reverse[row['offset']:row['offset'] + row['length']] = bytes.fromhex(row['source_hex'])
    assert reverse == native.RAW
    build = nso[64:96].hex().upper()
    output = HERE / 'native_patch'
    output.mkdir(exist_ok=True)
    (output / (build + '.ips')).write_bytes(ips)
    report = {'tables': proofs, 'native': {'build_id': build, 'source_offset_bias': 256, 'literal_edits': edits, 'patched_analysis_sha256': hashlib.sha256(patched).hexdigest(), 'ips_sha256': hashlib.sha256(ips).hexdigest(), 'executable_instructions_changed': 0, 'inverse_byte_identity': True, 'source_flat_sha256': hashlib.sha256(native.RAW).hexdigest()}, 'runtime_tested': False}
    (HERE / 'reports/tables_native_proof.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print({'tables': len(proofs), 'fields': len(rows), 'native_prompts': len(edits), 'ips_bytes': len(ips)})
if __name__ == '__main__':
    main()
