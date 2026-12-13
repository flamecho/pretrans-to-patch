"""Independent ISO9660/Joliet reader for manifest generation and release tests.

Only ordinary contiguous 2048-byte ISO images. No game or emulator is launched.
Trailing bytes, timestamps, case and file positions are not content identities.
"""
import hashlib
from pathlib import Path
import struct
SECTOR = 2048

def both32(data, at):
    value = struct.unpack_from('<I', data, at)[0]
    assert value == struct.unpack_from('>I', data, at + 4)[0], 'endian copies differ'
    return value

def inventory(path):
    physical = Path(path).stat().st_size
    views, descriptors, directories = ([], [], [])
    with Path(path).open('rb') as stream:
        for sector in range(16, 80):
            stream.seek(sector * SECTOR)
            raw = stream.read(SECTOR)
            assert len(raw) == SECTOR and raw[1:7] == b'CD001\x01'
            kind = raw[0]
            descriptors.append({'type': kind, 'offset': sector * SECTOR})
            if kind == 255:
                break
            assert kind in (1, 2)
            joliet = kind == 2
            assert not joliet or raw[88:91] in (b'%/@', b'%/C', b'%/E')
            volume = both32(raw, 80) * SECTOR
            assert volume <= physical
            assert struct.unpack_from('<H', raw, 128)[0] == SECTOR
            files = {}
            seen = set()

            def descend(rec, prefix):
                lba, size = (both32(rec, 2), both32(rec, 10))
                assert (lba, size) not in seen and lba * SECTOR + size <= volume
                seen.add((lba, size))
                directories.append({'view': len(views), 'path': prefix, 'lba': lba, 'size': size})
                stream.seek(lba * SECTOR)
                data = stream.read(size)
                at = 0
                while at < size:
                    n = data[at]
                    if not n:
                        at = (at // SECTOR + 1) * SECTOR
                        continue
                    assert n >= 34 and at + n <= size and (at % SECTOR + n <= SECTOR)
                    row = data[at:at + n]
                    assert not row[1] and (not row[26]) and (not row[27]) and (not row[25] & 128)
                    extent, length = (both32(row, 2), both32(row, 10))
                    assert extent * SECTOR + length <= volume
                    name = row[33:33 + row[32]]
                    if name not in (b'\x00', b'\x01'):
                        label = name.decode('utf-16-be' if joliet else 'ascii').split(';')[0].upper()
                        full = (prefix + '/' + label).lstrip('/')
                        if row[25] & 2:
                            descend(row, full)
                        else:
                            assert full not in files, ('duplicate', full)
                            files[full] = {'lba': extent, 'size': length, 'record': lba * SECTOR + at}
                    at += n
            descend(raw[156:156 + raw[156]], '')
            views.append({'joliet': joliet, 'files': files, 'descriptor': sector * SECTOR, 'volume': volume})
        else:
            raise AssertionError('missing descriptor terminator')
    assert views and (not views[0]['joliet'])
    return {'files': views[0]['files'], 'views': views, 'descriptors': descriptors, 'directories': directories, 'physical': physical, 'volume': views[0]['volume']}

def member_hash(stream, row):
    stream.seek(row['lba'] * SECTOR)
    digest = hashlib.sha256()
    remain = row['size']
    while remain:
        data = stream.read(min(remain, 4 * 1024 * 1024))
        assert data
        digest.update(data)
        remain -= len(data)
    return digest.hexdigest()

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()
