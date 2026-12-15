"""Read the ISO9660 directory and build a stable member inventory."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


SECTOR = 2048
IMAGE_NAME = 'Kohitsuji Hokaku Keekaku! Sweet Boys Life (Japan).iso'
IMAGE_HASH = '300a3db3bbc1001a0159d2d7c0462b6560a30f2526481b6e424742dc1d51d505'
ZIP_NAME = '[PS2-JP]仔羊捕獲ケーカク！ スイートボーイズライフ.zip'


def both(data: bytes, offset: int) -> tuple[int, int]:
    little = int.from_bytes(data[offset:offset + 4], 'little')
    big = int.from_bytes(data[offset + 4:offset + 8], 'big')
    if little != big:
        raise ValueError(('dual-endian field', offset, little, big))
    return little, big


def parse_record(data: bytes, offset: int) -> dict:
    length = data[offset]
    if length < 34 or offset + length > len(data) or offset % SECTOR + length > SECTOR:
        raise ValueError(('directory record', offset, length))
    row = data[offset:offset + length]
    extent = both(row, 2)[0]
    size = both(row, 10)[0]
    flags = row[25]
    name_length = row[32]
    if not name_length or name_length + 33 > length or flags not in (0, 2) or row[1] or any(row[26:28]):
        raise ValueError(('unsupported directory record', offset))
    if row[28:32] != b'\x01\x00\x00\x01':
        raise ValueError(('volume sequence', offset))
    name = row[33:33 + name_length].decode('ascii')
    return {'offset': offset, 'length': length, 'extent': extent, 'size': size,
            'directory': bool(flags & 2), 'name': name}


def directory(iso, extent: int, size: int) -> list[dict]:
    iso.seek(extent * SECTOR)
    data = iso.read(size)
    if len(data) != size:
        raise ValueError(('short directory', extent, size, len(data)))
    result = []
    pos = 0
    while pos < size:
        length = data[pos]
        if not length:
            end = min(((pos // SECTOR) + 1) * SECTOR, size)
            if any(data[pos:end]):
                raise ValueError(('directory padding', extent, pos))
            pos = end
            continue
        result.append(parse_record(data, pos))
        pos += length
    return result


def normalize(name: str) -> str:
    if name in ('\x00', '\x01'):
        return ''
    if ';' in name:
        name = name.split(';', 1)[0]
    return name.rstrip('.')


def path_table(iso, sector, length, order):
    iso.seek(sector * SECTOR)
    data = iso.read(length)
    paths = []
    pos = 0
    while pos < length:
        size = data[pos]
        if not size or data[pos + 1] or pos + 8 + size > length:
            raise ValueError(('path table entry', sector, pos))
        lba = int.from_bytes(data[pos + 2:pos + 6], order)
        parent = int.from_bytes(data[pos + 6:pos + 8], order)
        name = data[pos + 8:pos + 8 + size].decode('ascii')
        if not paths:
            if parent != 1 or name != '\x00':
                raise ValueError(('root path table', sector))
            full = ''
        else:
            if not 1 <= parent <= len(paths):
                raise ValueError(('parent directory number', sector, parent))
            full = (paths[parent - 1][0] + '/' + name).lstrip('/')
        paths.append((full, lba))
        pos += 8 + size + size % 2
    if pos != length or len(dict(paths)) != len(paths):
        raise ValueError(('path table size', sector))
    return paths


def inspect_disc(path: str | Path):
    result = {}
    directories = {}
    with Path(path).open('rb') as iso:
        iso.seek(16 * SECTOR)
        pvd = iso.read(SECTOR)
        if pvd[:7] != b'\x01CD001\x01':
            raise ValueError('primary volume descriptor')
        sectors = both(pvd, 80)[0]
        if sectors * SECTOR != Path(path).stat().st_size or pvd[128:132] != b'\0\x08\x08\0':
            raise ValueError('logical block size or volume length')
        if iso.read(SECTOR)[:7] != b'\xffCD001\x01':
            raise ValueError('expected ISO descriptor terminator')
        length = both(pvd, 132)[0]
        orders = ['little', 'little', 'big', 'big']
        positions = [int.from_bytes(pvd[pos:pos + 4], order) for pos, order in zip(range(140, 156, 4), orders)]
        tables = [path_table(iso, sector, length, order) for sector, order in zip(positions, orders)]
        if any(table != tables[0] for table in tables):
            raise ValueError('inconsistent path tables')
        root = parse_record(pvd, 156)

        def visit(prefix: str, record: dict, parent: dict):
            if prefix in directories or dict(tables[0]).get(prefix) != record['extent']:
                raise ValueError(('directory path', prefix))
            directories[prefix] = (record['extent'], record['size'])
            children = directory(iso, record['extent'], record['size'])
            if [child['name'] for child in children[:2]] != ['\x00', '\x01']:
                raise ValueError(('directory links', prefix))
            for child, expected in zip(children[:2], (record, parent)):
                if not child['directory'] or any(child[key] != expected[key] for key in ('extent', 'size')):
                    raise ValueError(('directory link extent', prefix))
            for child in children[2:]:
                name = normalize(child['name'])
                if not name or child['extent'] * SECTOR + child['size'] > sectors * SECTOR:
                    raise ValueError(('invalid child', prefix, name))
                child_path = f'{prefix}/{name}' if prefix else name
                if child['directory']:
                    visit(child_path, child, record)
                else:
                    if child_path in result:
                        raise ValueError(('duplicate path', child_path))
                    result[child_path] = (child['extent'], child['size'])

        visit('', root, root)
        if len(directories) != len(tables[0]):
            raise ValueError('unvisited directories')
        previous = 0
        for lba, size in sorted([*directories.values(), *result.values()]):
            if lba < previous:
                raise ValueError(('overlapping file or directory', lba))
            previous = lba + (size + SECTOR - 1) // SECTOR
    return result, {'sectors': sectors, 'path_table_lbas': positions, 'path_table_bytes': length,
                    'directories': [{'path': name, 'lba': lba, 'bytes': size}
                                    for name, (lba, size) in directories.items()]}


def entries(path: str | Path) -> dict[str, tuple[int, int]]:
    return inspect_disc(path)[0]


def manifest(path: str | Path, source_zip: str | Path | None = None) -> dict:
    path = Path(path)
    result, volume = inspect_disc(path)
    files = []
    with path.open('rb') as iso:
        if hashlib.file_digest(iso, 'sha256').hexdigest() != IMAGE_HASH:
            raise ValueError('different image edition')
        for name in sorted(result):
            extent, size = result[name]
            if (extent + (size + SECTOR - 1) // SECTOR) * SECTOR > path.stat().st_size:
                raise ValueError(('member outside ISO', name, extent, size))
            digest = hashlib.sha256()
            iso.seek(extent * SECTOR)
            remaining = size
            while remaining:
                chunk = iso.read(min(1024 * 1024, remaining))
                if not chunk:
                    raise ValueError(('short file', name))
                digest.update(chunk)
                remaining -= len(chunk)
            files.append({'path': name, 'lba': extent, 'bytes': size, 'sha256': digest.hexdigest()})
    if source_zip and Path(source_zip).name != ZIP_NAME:
        raise ValueError('unexpected ZIP filename')
    document = {'format': 'ISO9660 PVD', 'sector_bytes': SECTOR, 'volume': volume,
                'iso': {'name': IMAGE_NAME, 'bytes': path.stat().st_size,
                        'sha256': IMAGE_HASH, 'crc32': '1B00B478'},
                'zip': {'name': ZIP_NAME, 'bytes': 1096788882, 'member_compressed_bytes': 1096788656,
                        'source': 'recorded during ZIP extraction',
                        'sha256': 'd4282870b77c54fb433fa09510898d639e47528f940457ea09a3dc4be5be3e09'},
                'files': files, 'file_count': len(files)}
    return document


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('iso', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--source-zip', type=Path)
    args = parser.parse_args()
    document = manifest(args.iso, args.source_zip)
    with args.output.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(document, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
    print(json.dumps({'file_count': document['file_count'], 'output': str(args.output)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
