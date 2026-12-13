"""Preserve this CPK's original packed media and exact UTF/GTOC metadata."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import json
from pathlib import Path
import struct
import sys
WORK = Path(__file__).resolve().parent.parent
SCRIPTS = Path(_ptp_config.value('input_e349c6a641'))
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, _ptp_config.value('input_8f33fec21b'))
from cpk import CPK, UTF, TYPE_SIZE, utf_decrypt, crilayla_decompress
from crilayla_write import compress

def patch_utf(encoded, updates):
    encrypted = not encoded.startswith(b'@UTF')
    raw = bytearray(utf_decrypt(encoded) if encrypted else encoded)
    table = UTF(raw)
    cols = {}
    row = 0
    col = 32
    for c in table.columns:
        size = TYPE_SIZE[c['type']]
        col += 5
        if c['storage'] == 48:
            cols[c['name']] = (c['type'], col, 0)
            col += size
        elif c['storage'] == 80:
            cols[c['name']] = (c['type'], table.rows_off + row, table.row_len)
            row += size
    assert row == table.row_len
    for index, fields in updates.items():
        for name, value in fields.items():
            typ, start, stride = cols[name]
            if not stride:
                assert len(updates) == 1 or len({r.get(name) for r in updates.values()}) == 1
            off = start + stride * index
            raw[off:off + TYPE_SIZE[typ]] = value.to_bytes(TYPE_SIZE[typ], 'big')
    checked = UTF(raw)
    for i, fields in updates.items():
        assert all((checked.rows[i][k] == v for k, v in fields.items()))
    return utf_decrypt(raw) if encrypted else bytes(raw)

def pack_one(path):
    path = Path(path)
    data = path.read_bytes()
    relative = path.relative_to(WORK / 'build/members')
    output = WORK / 'build/packed' / relative
    output.parent.mkdir(parents=True, exist_ok=True)
    fingerprint = hashlib.sha256(data).hexdigest()
    meta = output.with_name(output.name + '.meta.json')
    if output.exists() and meta.exists():
        old = json.loads(meta.read_text('utf-8'))
        if old['plain_sha256'] == fingerprint:
            packed = output.read_bytes()
            assert hashlib.sha256(packed).hexdigest() == old['packed_sha256']
            back = crilayla_decompress(packed) if packed.startswith(b'CRILAYLA') else packed
            assert back == data
            return old
    packed = compress(data)
    assert crilayla_decompress(packed) == data if packed.startswith(b'CRILAYLA') else packed == data
    if len(packed) >= len(data):
        packed = data
    output.write_bytes(packed)
    row = dict(member=relative.as_posix(), plain_bytes=len(data), packed_bytes=len(packed), plain_sha256=fingerprint, packed_sha256=hashlib.sha256(packed).hexdigest())
    meta.write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding='utf-8')
    return row

def main():
    paths = [p for p in (WORK / 'build/members').rglob('*') if p.is_file()]
    packed_rows = []
    with ProcessPoolExecutor(max_workers=3) as pool:
        jobs = [pool.submit(pack_one, str(p)) for p in paths]
        for job in as_completed(jobs):
            packed_rows.append(job.result())
            if len(packed_rows) % 20 == 0:
                print('Compressed and independently decoded', len(packed_rows), '/', len(paths), flush=True)
    packed = {r['member']: r for r in packed_rows}
    source = WORK / 'original/INSTALL.DNS.decrypt'
    old = CPK(str(source))
    h = old.hdr
    assert h['CpkMode'] == 3 and h['Align'] == 2048 and (not any((h.get(k, 0) for k in ['ItocOffset', 'TocCrc', 'GtocCrc', 'EnableFileCrc'])))
    assert h['EtocOffset'] == h['ContentOffset'] + h['ContentSize']
    assert set(packed) <= {e['name'] for e in old.entries}
    gtoc = old._read(h['GtocOffset'], h['GtocSize'])
    gt = UTF(gtoc)
    assert gt.table_name == 'CpkGtocInfo'
    nested = {k: UTF(v) for k, v in gt.rows[0].items() if isinstance(v, bytes) and v.startswith(b'@UTF')}
    for key, t in nested.items():
        assert not any(('Offset' in c['name'] or c['name'] == 'ExtractSize' for c in t.columns)), (key, t.columns)
        if key == 'AttrData':
            assert len(t.rows) == 1 and t.rows[0] == dict(Aname='', Align=h['Align'], Files=0, FileSize=0), t.rows
        else:
            assert not any((c['name'] == 'FileSize' for c in t.columns))
    prefix = bytearray(old._read(0, h['ContentOffset']))
    cursor = h['ContentOffset']
    updates = {}
    plain = total_packed = 0
    target = WORK / 'build/INSTALL.rebuilt.cpk'
    with target.open('wb') as out:
        out.write(prefix)
        for i, e in sorted(enumerate(old.entries), key=lambda row: row[1]['offset']):
            if e['name'] in packed:
                meta = packed[e['name']]
                data = (WORK / 'build/packed' / e['name']).read_bytes()
                unpacked = meta['plain_bytes']
            else:
                data = old._read(e['offset'], e['FileSize'])
                unpacked = e['ExtractSize']
            assert out.tell() == cursor
            updates[i] = dict(FileOffset=cursor - h['TocOffset'], FileSize=len(data), ExtractSize=unpacked)
            out.write(data)
            out.write(b'\x00' * (-len(data) % h['Align']))
            cursor = out.tell()
            plain += unpacked
            total_packed += len(data)
        tail = old._read(h['EtocOffset'], source.stat().st_size - h['EtocOffset'])
        out.write(tail)
        assert h['EnabledPackedSize'] == 2 * sum((e['ExtractSize'] for e in old.entries))
        header = dict(ContentSize=cursor - h['ContentOffset'], EtocOffset=cursor, EnabledPackedSize=2 * plain, EnabledDataSize=plain + total_packed)
        hdr_length = struct.unpack_from('<Q', prefix, 8)[0]
        toc = h['TocOffset']
        toc_length = struct.unpack_from('<Q', prefix, toc + 8)[0]
        prefix[16:16 + hdr_length] = patch_utf(bytes(prefix[16:16 + hdr_length]), {0: header})
        prefix[toc + 16:toc + 16 + toc_length] = patch_utf(bytes(prefix[toc + 16:toc + 16 + toc_length]), updates)
        out.seek(0)
        out.write(prefix)
    new = CPK(str(target))
    assert len(old.entries) == len(new.entries) == 1765
    unchanged = 0
    for a, b in zip(old.entries, new.entries):
        assert a['name'] == b['name'] and a['id'] == b['id']
        if a['name'] in packed:
            raw = new.raw(b)
            expected = (WORK / 'build/members' / a['name']).read_bytes()
            assert raw == expected, a['name']
        else:
            assert (a['FileSize'], a['ExtractSize']) == (b['FileSize'], b['ExtractSize'])
            assert old._read(a['offset'], a['FileSize']) == new._read(b['offset'], b['FileSize'])
            unchanged += 1
    assert new._read(h['GtocOffset'], h['GtocSize']) == gtoc
    assert new._read(new.hdr['EtocOffset'], len(tail)) == tail
    report = dict(members=1765, replaced=len(packed), unchanged_packed_members=unchanged, bytes=target.stat().st_size, sha256=hashlib.file_digest(target.open('rb'), 'sha256').hexdigest(), members_rebuilt=packed_rows, gtoc_identical=True, etoc_identical=True, runtime_tested=False)
    (WORK / 'reports/cpk_rebuild_proof.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k != 'members_rebuilt'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
