"""Mode-0/ITOC adapter for Garnet's 521 ID-ordered members."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import json
from pathlib import Path
import struct
import sys
from script_native import W
sys.path.insert(0, _ptp_config.value('input_47624e3ff2'))
from cpk import CPK, UTF, TYPE_SIZE, utf_decrypt, crilayla_decompress
from crilayla_write import compress

def utf_table(name, columns, rows):
    strings = bytearray(b'\x00')
    offsets = {'': 0}

    def string(value):
        if value not in offsets:
            offsets[value] = len(strings)
            strings.extend(value.encode('ascii') + b'\x00')
        return offsets[value]
    table_name = string(name)
    cols = b''.join((struct.pack('>BI', 80 | kind, string(key)) for key, kind in columns))
    blobs = bytearray()
    data = bytearray()
    for row in rows:
        for key, kind in columns:
            value = row[key]
            if kind == 11:
                data.extend(struct.pack('>2I', len(blobs), len(value)))
                blobs.extend(value)
            else:
                data.extend(int(value).to_bytes(TYPE_SIZE[kind], 'big'))
    rows_off = 32 + len(cols)
    strings_off = rows_off + len(data)
    data_off = strings_off + len(strings) + 7 & ~7
    total = data_off + len(blobs) + 7 & ~7
    header = b'@UTF' + struct.pack('>5I2HI', total - 8, rows_off - 8, strings_off - 8, data_off - 8, table_name, len(columns), sum((TYPE_SIZE[kind] for _, kind in columns)), len(rows))
    output = (header + cols + data + strings).ljust(data_off, b'\x00') + blobs
    output = output.ljust(total, b'\x00')
    checked = UTF(output)
    assert checked.table_name == name and checked.rows == rows
    return output

def patch_header(encoded, fields):
    encrypted = not encoded.startswith(b'@UTF')
    raw = bytearray(utf_decrypt(encoded) if encrypted else encoded)
    table = UTF(raw)
    p, row = (32, 0)
    for col in table.columns:
        p += 5
        kind, store = (col['type'], col['storage'])
        if col['name'] in fields:
            assert store in (48, 80)
            at = p if store == 48 else table.rows_off + row
            raw[at:at + TYPE_SIZE[kind]] = int(fields[col['name']]).to_bytes(TYPE_SIZE[kind], 'big')
        if store == 48:
            p += TYPE_SIZE[kind]
        elif store == 80:
            row += TYPE_SIZE[kind]
    checked = UTF(raw)
    assert all((checked.rows[0][key] == value for key, value in fields.items()))
    assert {k: v for k, v in checked.rows[0].items() if k not in fields} == {k: v for k, v in table.rows[0].items() if k not in fields}
    return utf_decrypt(raw) if encrypted else bytes(raw)

def pack_member(path):
    source = Path(path)
    raw = source.read_bytes()
    fingerprint = hashlib.sha256(raw).hexdigest()
    dest = W / 'build/packed' / source.name
    meta = dest.with_suffix('.json')
    if dest.exists() and meta.exists():
        saved = json.loads(meta.read_text('utf8'))
        if saved['plain_sha256'] == fingerprint:
            packed = dest.read_bytes()
            assert hashlib.sha256(packed).hexdigest() == saved['packed_sha256']
            assert (crilayla_decompress(packed) if packed.startswith(b'CRILAYLA') else packed) == raw
            return saved
    packed = compress(raw)
    assert (crilayla_decompress(packed) if packed.startswith(b'CRILAYLA') else packed) == raw
    if len(packed) >= len(raw):
        packed = raw
    dest.write_bytes(packed)
    saved = dict(id=int(source.stem), plain_bytes=len(raw), packed_bytes=len(packed), plain_sha256=fingerprint, packed_sha256=hashlib.sha256(packed).hexdigest())
    meta.write_text(json.dumps(saved, indent=2), encoding='utf8')
    return saved

def main():
    (W / 'build/packed').mkdir(exist_ok=True)
    files = sorted((W / 'build/scripts').glob('*.stcm2'))
    assert len(files) == 521
    packed = []
    with ProcessPoolExecutor(max_workers=3) as pool:
        jobs = [pool.submit(pack_member, str(path)) for path in files]
        for future in as_completed(jobs):
            packed.append(future.result())
            if len(packed) % 50 == 0:
                print('Compressed and independently decoded', len(packed), '/521', flush=True)
    packed.sort(key=lambda row: row['id'])
    original_path = W / 'source/PSP_GAME/USRDIR/CPK/DATA0.CPK'
    old = CPK(str(original_path))
    h = old.hdr
    assert h['CpkMode'] == 0 and h['ContentOffset'] == 8192 and (h['ItocOffset'] == 2048)
    assert not any((h[k] for k in ('TocOffset', 'EtocOffset', 'GtocOffset', 'ItocCrc', 'TocCrc', 'EnableFileCrc') if k in h))
    assert [e['id'] for e in sorted(old.entries, key=lambda e: e['id'])] == [r['id'] for r in packed]
    rows = [dict(ID=r['id'], FileSize=r['packed_bytes'], ExtractSize=r['plain_bytes']) for r in packed]
    low = utf_table('CpkItocL', [('ID', 2), ('FileSize', 2), ('ExtractSize', 2)], [])
    high = utf_table('CpkItocH', [('ID', 2), ('FileSize', 4), ('ExtractSize', 4)], rows)
    outer = utf_table('CpkItocInfo', [('FilesL', 4), ('FilesH', 4), ('DataL', 11), ('DataH', 11)], [dict(FilesL=0, FilesH=len(rows), DataL=low, DataH=high)])
    original = original_path.read_bytes()
    old_itoc_packet = original[2048:2064]
    assert old_itoc_packet[:8] == b'ITOC\xff\x00\x00\x00'
    packet = old_itoc_packet[:8] + struct.pack('<Q', len(outer)) + outer
    assert 2048 + len(packet) <= 8192, len(packet)
    prefix = bytearray(original[:8192])
    prefix[2048:2048 + len(packet)] = packet
    if len(packet) < h['ItocSize']:
        prefix[2048 + len(packet):2048 + h['ItocSize']] = b'\x00' * (h['ItocSize'] - len(packet))
    payload = bytearray()
    for index, row in enumerate(packed):
        assert (8192 + len(payload)) % 2048 == 0
        payload.extend((W / 'build/packed' / f"{row['id']:04d}.stcm2").read_bytes())
        if index != len(packed) - 1:
            payload.extend(b'\x00' * (-len(payload) % 2048))
    header_size = struct.unpack_from('<Q', prefix, 8)[0]
    prefix[16:16 + header_size] = patch_header(bytes(prefix[16:16 + header_size]), dict(ItocSize=len(packet), ContentSize=len(payload) + 2047 & ~2047, EnabledPackedSize=sum((r['plain_bytes'] for r in packed)), EnabledDataSize=sum((r['packed_bytes'] for r in packed))))
    result = W / 'build/DATA0.rebuilt.CPK'
    result.write_bytes(prefix + payload)
    rebuilt = CPK(str(result))
    new = sorted(rebuilt.entries, key=lambda e: e['id'])
    assert len(new) == 521
    for row, entry in zip(packed, new):
        assert entry['id'] == row['id'] and entry['FileSize'] == row['packed_bytes'] and (entry['ExtractSize'] == row['plain_bytes'])
        assert rebuilt.raw(entry) == (W / 'build/scripts' / f"{entry['id']:04d}.stcm2").read_bytes()
    proof = dict(mode=0, members=521, all_members_independently_decoded=True, physical_order='ID ascending', itoc_32bit_rows=True, content_offset_preserved=True, itoc_packet_bytes=len(packet), bytes=result.stat().st_size, sha256=hashlib.sha256(result.read_bytes()).hexdigest(), members_detail=packed, runtime_tested=False)
    (W / 'build/cpk_rebuild_proof.json').write_text(json.dumps(proof, indent=2), encoding='utf8')
    print(json.dumps({k: v for k, v in proof.items() if k != 'members_detail'}, indent=2))
if __name__ == '__main__':
    main()
