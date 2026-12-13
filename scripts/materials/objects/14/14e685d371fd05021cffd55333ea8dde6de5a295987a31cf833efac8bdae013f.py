"""Append only the two growing archives; preserve every unrelated ISO byte."""
import _ptp_source_config_b6c2b3bce3 as _ptp_config
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import struct
import sys
from script_native import W
sys.path.insert(0, str(W / 'deps'))
import pycdlib
SOURCE = Path(_ptp_config.value('input_de18aafefa'))
SECTOR = 2048

def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def both32(raw, at):
    a = struct.unpack_from('<I', raw, at)[0]
    b = struct.unpack_from('>I', raw, at + 4)[0]
    assert a == b
    return a

def pack32(value):
    return struct.pack('<I', value) + struct.pack('>I', value)

def iso_records(path):
    records = {}
    with Path(path).open('rb') as f:
        f.seek(SECTOR * 16)
        descriptor = f.read(SECTOR)
        assert descriptor[:7] == b'\x01CD001\x01'
        root = descriptor[156:190]

        def read_dir(extent, size, parent):
            f.seek(extent * SECTOR)
            raw = f.read(size)
            at = 0
            while at < len(raw):
                n = raw[at]
                if n == 0:
                    at = (at + SECTOR) // SECTOR * SECTOR
                    continue
                r = raw[at:at + n]
                assert n >= 34 and len(r) == n
                name = r[33:33 + r[32]]
                position = extent * SECTOR + at
                child_extent, child_size = (both32(r, 2), both32(r, 10))
                assert not r[26] and (not r[27]) and (not r[25] & 128)
                if name not in (b'\x00', b'\x01'):
                    filename = name.decode('ascii').split(';')[0]
                    key = parent + '/' + filename
                    records[key] = dict(record_offset=position, extent=child_extent, size=child_size, directory=bool(r[25] & 2), record_hex=r.hex())
                    if r[25] & 2:
                        read_dir(child_extent, child_size, key)
                at += n
        read_dir(both32(root, 2), both32(root, 10), '')
    return records

def main():
    assert SOURCE.stat().st_size == 1192558592
    source_hash = digest(SOURCE)
    old = iso_records(SOURCE)
    iso = pycdlib.PyCdlib()
    iso.open(str(SOURCE))
    replacements = {'/PSP_GAME/SYSDIR/EBOOT.BIN': W / 'build/EBOOT.rebuilt.BIN', '/PSP_GAME/USRDIR/CPK/DATA0.CPK': W / 'build/DATA0.disc.CPK', '/PSP_GAME/INSDIR/DATA0.DNS': W / 'build/DATA0.rebuilt.DNS'}
    for key, row in old.items():
        check = iso.get_record(iso_path=key)
        assert check.extent_location() == row['extent'] and check.data_length == row['size']
    iso.close()
    output = W / 'build/GarnetCradle_N2_v1.0.private.iso'
    assert not output.exists(), 'Preserve an existing private image; choose a new version.'
    source_size = SOURCE.stat().st_size
    shutil.copyfile(SOURCE, output)
    owners, members = ([], [])
    cursor = source_size
    with SOURCE.open('rb') as src, output.open('r+b') as dst:
        for key, replacement in replacements.items():
            row = old[key]
            original = W / 'source' / key.lstrip('/')
            src.seek(row['extent'] * SECTOR)
            assert src.read(row['size']) == original.read_bytes()
            value = replacement.read_bytes()
            if key.endswith('EBOOT.BIN'):
                assert len(value) == row['size']
                start = row['extent'] * SECTOR
                dst.seek(start)
                dst.write(value)
                owners.append((start, len(value), key))
            else:
                assert cursor % SECTOR == 0
                start = cursor
                dst.seek(start)
                dst.write(value)
                cursor = (dst.tell() + SECTOR - 1) // SECTOR * SECTOR
                dst.truncate(cursor)
                at = row['record_offset'] + 2
                dst.seek(at)
                dst.write(pack32(start // SECTOR) + pack32(len(value)))
                owners.append((at, 16, key + ':extent+size'))
                owners.append((start, len(value), key + ':appended'))
            members.append(dict(member=key, original_extent=row['extent'], extent=start // SECTOR, original_bytes=row['size'], bytes=len(value), sha256=hashlib.sha256(value).hexdigest()))
        for sector in range(16, 32):
            src.seek(sector * SECTOR)
            descriptor = src.read(SECTOR)
            assert descriptor[1:6] == b'CD001'
            if descriptor[0] == 255:
                break
            assert descriptor[0] in (1, 2)
            assert both32(descriptor, 80) * SECTOR == source_size
            at = sector * SECTOR + 80
            dst.seek(at)
            dst.write(pack32(cursor // SECTOR))
            owners.append((at, 8, 'volume-sector-count'))
        else:
            raise AssertionError('No ISO volume descriptor terminator')
    assert output.stat().st_size == cursor
    owners.sort()
    assert all((a + n <= b for (a, n, role), (b, _, _) in zip(owners, owners[1:])))
    with SOURCE.open('rb') as src, output.open('rb') as dst:
        at = 0
        for start, length, role in owners:
            if start >= source_size:
                break
            while at < start:
                n = min(1024 * 1024, start - at)
                assert src.read(n) == dst.read(n), (at, role)
                at += n
            src.seek(length, 1)
            dst.seek(length, 1)
            at += length
        while at < source_size:
            n = min(1024 * 1024, source_size - at)
            assert src.read(n) == dst.read(n), at
            at += n
    new = iso_records(output)
    assert old.keys() == new.keys()
    for key, before in old.items():
        after = new[key]
        if key not in replacements:
            assert before == after, key
    iso = pycdlib.PyCdlib()
    iso.open(str(output))
    for member in members:
        row = iso.get_record(iso_path=member['member'])
        assert row.extent_location() == member['extent'] and row.data_length == member['bytes']
        with output.open('rb') as f:
            f.seek(row.extent_location() * SECTOR)
            assert hashlib.sha256(f.read(row.data_length)).hexdigest() == member['sha256']
    iso.close()
    target_hash = digest(output)
    compressed = W / 'build/delta.gz'
    with SOURCE.open('rb') as src, output.open('rb') as dst, compressed.open('wb') as out:
        with gzip.GzipFile(filename='', fileobj=out, mode='wb', compresslevel=9, mtime=0) as delta:
            delta.write(b'GRCXOR01' + struct.pack('<Iqq', 1, source_size, cursor))
            delta.write(bytes.fromhex(source_hash) + bytes.fromhex(target_hash) + struct.pack('<I', len(owners)))
            for start, length, role in owners:
                delta.write(struct.pack('<qI', start, length))
                src.seek(min(start, source_size))
                dst.seek(start)
                remaining, pos = (length, start)
                while remaining:
                    n = min(1024 * 1024, remaining)
                    old_bytes = src.read(min(n, max(0, source_size - pos)))
                    old_bytes = old_bytes.ljust(n, b'\x00')
                    new_bytes = dst.read(n)
                    assert len(new_bytes) == n
                    delta.write(bytes((a ^ b for a, b in zip(old_bytes, new_bytes))))
                    remaining -= n
                    pos += n
    report = dict(title_id='ULJM05858', app_version='01.00', source_basename=SOURCE.name, source_bytes=source_size, source_sha256=source_hash, target_bytes=cursor, target_sha256=target_hash, delta_sha256=digest(compressed), delta_bytes=compressed.stat().st_size, changed_members=members, byte_ownership=[dict(offset=a, length=b, role=c) for a, b, c in owners], all_unowned_original_bytes_identical=True, all_other_file_records_identical=True, all_other_member_extents_preserved=True, filesystem_independently_reopened=True, source_unchanged=True, runtime_tested=False)
    (W / 'build/iso_delta_proof.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf8')
    template = (W / 'IsoPatch.cs').read_text('utf8')
    for key, value in dict(SOURCE_SIZE=source_size, TARGET_SIZE=cursor, SOURCE_HASH=source_hash, TARGET_HASH=target_hash).items():
        template = template.replace('__' + key + '__', str(value))
    (W / 'build/IsoPatch.generated.cs').write_text(template, encoding='utf-8-sig')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
