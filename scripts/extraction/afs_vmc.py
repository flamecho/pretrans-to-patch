"""Inspect PSP AFS and chained PK members without creating game copies."""

import argparse
import gzip
import struct
from pathlib import Path


def afs_directory(stream, start, size):
    stream.seek(start)
    magic, count = struct.unpack('<4sI', stream.read(8))
    if magic != b'AFS\0' or not 0 < count <= (size - 16) // 56:
        raise ValueError('AFS header')
    table = stream.read(count * 8)
    names, length = struct.unpack('<II', stream.read(8))
    if length != count * 48 or names + length > size:
        raise ValueError('AFS name directory')
    stream.seek(start + names)
    previous = 16 + len(table)
    for index, (offset, used) in enumerate(struct.iter_unpack('<II', table)):
        if not previous <= offset <= offset + used <= names:
            raise ValueError(('AFS member', index))
        name = stream.read(48)[:32].split(b'\0')[0]
        yield index, name, start + offset, used
        previous = offset + used


def pk_entries(data):
    offset = 0
    while offset + 12 <= len(data):
        stride, used, original = struct.unpack_from('<III', data, offset)
        limit = offset + stride if stride else len(data)
        if limit > len(data) or limit <= offset + 12 or used != original:
            raise ValueError(('PK header', offset))
        end = data.index(b'\0', offset + 12, limit)
        name = data[offset + 12:end].decode('cp932')
        start = (end + 4) & ~3
        if not name or start + used > limit or limit - start - used > 3 or any(data[start + used:limit]):
            raise ValueError(('PK extent', offset, name))
        yield name, offset, data[start:start + used]
        if not stride:
            return
        offset = limit
    raise ValueError('Missing final PK member')


def load_iso(path):
    import pycdlib
    image = pycdlib.PyCdlib()
    image.open(str(path))
    resources = {}
    directories = {}
    try:
        with Path(path).open('rb') as stream:
            for archive in ('afs01.afs', 'afs02.afs'):
                entry = image.get_record(iso_path='/PSP_GAME/USRDIR/' + archive)
                records = list(afs_directory(stream, entry.extent_location() * 2048, entry.data_length))
                directories[archive] = records
                if archive == 'afs01.afs':
                    for index, name, start, size in records:
                        if name.endswith(b'.txt') or name == b'vmc.pk':
                            stream.seek(start)
                            key = name.decode('cp932')
                            if key in resources:
                                raise ValueError(('Repeated resource', index))
                            resources[key] = stream.read(size)
    finally:
        image.close()
    scripts = {}
    for name, offset, blob in pk_entries(resources['vmc.pk']):
        if name.endswith('.vmc.zp'):
            key = name.removesuffix('.vmc.zp')
            if key in scripts:
                raise ValueError(('Repeated script', key))
            scripts[key] = gzip.decompress(blob)
    return resources, directories, scripts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('iso', type=Path)
    resources, directories, scripts = load_iso(parser.parse_args().iso)
    for name, entries in directories.items():
        print(name, len(entries))
    print('VMC', len(scripts), sum(map(len, scripts.values())))
