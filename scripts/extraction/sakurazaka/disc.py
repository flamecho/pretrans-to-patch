"""Read the verified SBZ_GAME.img edition of 桜坂一丁目一番地 with Python 3.10+.

Use load(image_path) for the 15 selected members in memory. The CLI checks every
InstallShield file and can create a new inventory. It never runs the installer.
"""

import argparse
import hashlib
import json
import mmap
import struct
import zlib
from pathlib import Path


TITLE = '[JP]桜坂一丁目一番地'
IMAGE_SHA256 = '3b79f6c1ec3d368ff004f636ea4253b3d3ddd261ab2287829f54a969838f3b62'
SOURCE_SHA256 = 'bbe4a74421ec184f0a0a69ca7b5715a7eb704b5112b7286343b192b48f04e293'
OUTER = [
    ('cue', 71, 125, 'AB4BC6FC'),
    ('ccd', 772, 205, '2559BAA0'),
    ('img', 640214400, 602430945, 'C95661D2'),
    ('sub', 26131200, 1719889, 'EB17502B'),
]
OUTER_HASHES = {
    'cue': 'b1b86094b3eaf04e6f64d0229dfcde7523d8e0ef354de915f565727b906165d1',
    'ccd': '521e91ee1ad0103325052e78d25bb8c45a72201a9b273740a80a53fadcfda961',
    'img': IMAGE_SHA256,
}
SELECTED = {'play.bin'} | {
    f'{stem}/{stem}.{extension}' for stem in ('title', 'main')
    for extension in ('cf', 'cg', 'el', 'ev', 'lb', 'sd', 'sw')
}


def require(condition, context):
    if not condition:
        raise ValueError(context)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def source_identity(source):
    with Path(source).open('rb') as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
        require(len(data) == 623055325 and sha256(data) == SOURCE_SHA256, 'Source edition mismatch')
        require(data[298496:298504] == b'Rar!\x1a\x07\x01\x00', 'RAR5 signature')
    return {
        'name': TITLE + '.exe', 'size': 623055325, 'sha256': SOURCE_SHA256,
        'container': 'RAR5 solid SFX', 'offset': 298496, 'directory': TITLE,
        'listing_origin': '7-Zip 26.05 l -slt on this SHA-256. CRC32 values from RAR metadata. '
                          'CUE and CCD digests recorded at intake. SUB not extracted.',
        'files': [dict(path=f'{TITLE}/SBZ_GAME.{ext}', size=size, packed=packed, crc32=crc,
                       sha256=OUTER_HASHES.get(ext))
                  for ext, size, packed, crc in OUTER],
        'cue_reference': 'SZ_GAME.img', 'actual_image': 'SBZ_GAME.img',
        'ccd_track': {'mode': 1, 'index1': 0, 'lead_out': 272200},
    }


def read_extent(image, lba, size, offset=0):
    start = lba + offset // 2048
    skip = offset % 2048
    stop = start + (skip + size + 2047) // 2048
    require(0 <= start <= stop <= len(image) // 2352, (lba, size, offset))
    return b''.join(image[sector * 2352 + 16:sector * 2352 + 2064]
                    for sector in range(start, stop))[skip:skip + size]


def mirrored(data, offset, width=4):
    little = int.from_bytes(data[offset:offset + width], 'little')
    big = int.from_bytes(data[offset + width:offset + 2 * width], 'big')
    require(little == big, ('ISO endian mismatch', offset))
    return little


def directory(image, descriptor):
    joliet = descriptor == 17
    volume = read_extent(image, descriptor, 2048)
    require(volume[:7] == bytes([2 if joliet else 1]) + b'CD001\x01', 'ISO descriptor')
    require(not joliet or volume[88:91] == b'%/@', 'Joliet escape')
    encoding = 'utf-16-be' if joliet else 'cp932'
    require(volume[40:72].decode(encoding).strip() == 'SZ_GAME', 'Volume label')
    sectors = mirrored(volume, 80)
    require(sectors == 272050 and mirrored(volume, 128, 2) == 2048, 'ISO size')
    entries = []
    seen = set()

    def walk(prefix, lba, size):
        require(lba not in seen, 'Directory loop')
        seen.add(lba)
        records = read_extent(image, lba, size)
        pos = 0
        while pos < size:
            length = records[pos]
            if not length:
                pos += 2048 - pos % 2048
                continue
            record = records[pos:pos + length]
            require(len(record) == length >= 34 and length >= 33 + record[32], 'Directory record')
            require(not record[1] and not record[25] & 128 and not any(record[26:28]), 'ISO extent type')
            raw_name = record[33:33 + record[32]]
            if raw_name not in (b'\x00', b'\x01'):
                path = prefix + raw_name.decode(encoding).removesuffix(';1')
                child_lba, child_size = mirrored(record, 2), mirrored(record, 10)
                require(child_lba * 2048 + child_size <= sectors * 2048, path)
                is_dir = bool(record[25] & 2)
                entries.append(dict(path=path, name_hex=raw_name.hex(), parent_lba=lba,
                                    record_offset=pos, lba=child_lba, size=child_size, directory=is_dir))
                if is_dir:
                    walk(path + '/', child_lba, child_size)
            pos += length

    walk('', mirrored(volume, 158), mirrored(volume, 166))
    return entries


def unpack(raw, expected_size, expected_md5):
    pos = 0
    result = bytearray()
    while pos < len(raw):
        require(pos + 2 <= len(raw), 'Truncated block prefix')
        length, = struct.unpack_from('<H', raw, pos)
        pos += 2
        require(length and pos + length <= len(raw), 'Truncated block')
        decoder = zlib.decompressobj(-15)
        part = decoder.decompress(raw[pos:pos + length], 10241)
        require(decoder.eof and not decoder.unused_data and len(part) <= 10240, 'Deflate block')
        result.extend(part)
        pos += length
    require(len(result) == expected_size and hashlib.md5(result).digest() == expected_md5,
            'InstallShield member length or digest mismatch')
    return bytes(result)


def installshield(image, header, cabinet, full):
    require(header[:8] == read_extent(image, cabinet['lba'], 8) == b'ISc(\x01R\x00\x01', 'IS5 signature')
    base, relative, total = struct.unpack_from('<III', header, 12)
    require(total == len(header) and relative == struct.unpack_from('<I', header, base + 12)[0],
            'InstallShield header bounds')
    table = header[base + relative:]
    size1, size2, dir_count, file_count = struct.unpack_from('<III8xI', header, base + 20)
    require(size1 == size2 == len(table) and (dir_count, file_count) == (70, 8457), 'IS5 table')
    offsets = struct.unpack_from(f'<{dir_count + file_count}I', table)

    def name_at(offset):
        return table[offset:table.index(0, offset)].decode('cp932').replace('\\', '/')

    directories = [name_at(offset) for offset in offsets[:dir_count]]
    files = []
    selected = {}
    paths = set()
    end = 512
    for index, offset in enumerate(offsets[dir_count:]):
        require(offset == len(offsets) * 4 + 58 * index, ('IS5 record offset', index))
        pointer, parent, flags, size, packed, addr, digest = struct.unpack_from('<IIHII20xI16s', table, offset)
        require(parent < dir_count and flags == 4 and addr == end, ('IS5 record', index))
        end += packed
        require(end <= cabinet['size'], ('CAB overrun', index))
        name = name_at(pointer)
        path = '/'.join(filter(None, [directories[parent], name]))
        key = path.lower()
        require(key not in paths, ('Duplicate path', path))
        paths.add(key)
        row = dict(index=index, path=path, parent=parent, header_offset=base + relative + offset,
                   flags=flags, cab_offset=addr, packed=packed, size=size, md5=digest.hex(), selected=key in SELECTED)
        if full or key in SELECTED:
            payload = unpack(read_extent(image, cabinet['lba'], packed, addr), size, digest)
            row['sha256'] = sha256(payload)
            if key in SELECTED:
                selected[name.lower()] = payload
        files.append(row)
    require(end == cabinet['size'] and len(selected) == len(SELECTED), 'IS5 coverage')
    return selected, dict(format='InstallShield ISc( 0x01005201', directories=directories,
                          file_count=len(files), size=sum(row['size'] for row in files), files=files)


def inspect(image_path, full=False):
    with Path(image_path).open('rb') as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as image:
        require(len(image) == 640214400 and sha256(image) == IMAGE_SHA256, 'Image edition mismatch')
        primary = directory(image, 16)
        joliet = directory(image, 17)
        require(read_extent(image, 18, 7) == b'\xffCD001\x01', 'ISO terminator')
        require(sorted((row['lba'], row['size']) for row in primary if not row['directory']) ==
                sorted((row['lba'], row['size']) for row in joliet if not row['directory']), 'ISO tree mismatch')
        files = {row['path']: row for row in joliet if not row['directory']}
        header = files['sz/data1.hdr']
        cabinet = files['sz/data1.cab']
        if full:
            sync = b'\x00' + b'\xff' * 10 + b'\x00'
            for pos in range(0, len(image), 2352):
                require(image[pos:pos + 12] == sync and image[pos + 15] == 1, ('Mode 1 sector', pos // 2352))
            for row in files.values():
                digest = hashlib.sha256()
                for offset in range(0, row['size'], 1048576):
                    digest.update(read_extent(image, row['lba'], min(1048576, row['size'] - offset), offset))
                row['sha256'] = digest.hexdigest()
        selected, archive = installshield(image, read_extent(image, header['lba'], header['size']), cabinet, full)
        disc = dict(name='SBZ_GAME.img', sha256=IMAGE_SHA256, size=len(image), sectors=272200,
                    mode=1, sector_size=2352, user_offset=16, logical_size=2048, volume='SZ_GAME',
                    volume_sectors=272050, primary=primary, joliet=joliet, file_count=len(files))
        return selected, dict(disc=disc, installshield=archive, selected=sorted(SELECTED),
                              verified_all_members=full)


def load(image_path):
    return inspect(image_path)[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path, help='SBZ_GAME.img from the RAR5 package')
    parser.add_argument('--source', type=Path, help='Original SFX to verify for inventory generation')
    parser.add_argument('--inventory', type=Path, help='Create new UTF-8 JSON inventory, requires --source')
    args = parser.parse_args()
    if args.inventory and not args.source:
        parser.error('--inventory requires --source')
    source = source_identity(args.source) if args.source else None
    selected, inventory = inspect(args.image, full=True)
    if args.inventory:
        with args.inventory.open('x', encoding='utf-8', newline='\n') as stream:
            json.dump(dict(source=source, **inventory), stream, ensure_ascii=False, indent=2)
            stream.write('\n')
    print('ISO files', inventory['disc']['file_count'], 'CAB files', inventory['installshield']['file_count'],
          'selected', len(selected), 'all member lengths and MD5 verified')


if __name__ == '__main__':
    main()
