"""Build local test images from a user's ISO. Never included as game data.

Reorders directories/files, changes their positions, uppercases names, supplies
a Joliet mirror sharing file extents and packs INSTALL before later live files.
No proprietary bytes are in this script; tests require the user's own ISO.
"""
from pathlib import Path
import struct
from iso_reader import inventory, SECTOR

def both(value):
    return struct.pack('<I', value) + struct.pack('>I', value)

def rec(name, lba, size, directory=False):
    raw = bytearray(33 + len(name) + (not len(name) % 2))
    raw[0] = len(raw)
    raw[2:10] = both(lba)
    raw[10:18] = both(size)
    raw[18:25] = bytes([100, 2, 3, 4, 5, 6, 0])
    raw[25] = 2 if directory else 0
    raw[28:32] = b'\x01\x00\x00\x01'
    raw[32] = len(name)
    raw[33:33 + len(name)] = name
    return bytes(raw)

def reordered(source, target, joliet=True):
    old = inventory(source)
    files = old['files']
    directories = {''}
    for name in files:
        bits = name.split('/')[:-1]
        directories.update(('/'.join(bits[:i + 1]) for i in range(len(bits))))
    directories = sorted(directories, key=lambda x: (x.count('/') if x else -1, x))
    indices = {name: i + 1 for i, name in enumerate(directories)}
    dir_lbas = [{name: 48 + i for i, name in enumerate(directories)}]
    if joliet:
        dir_lbas.append({name: 96 + i for i, name in enumerate(directories)})
    positions, cursor = ({}, 192)
    install = 'PSP_GAME/INSDIR/INSTALL.DNS'
    order = [install] + sorted(set(files) - {install}, reverse=True)
    for name in order:
        positions[name] = cursor
        cursor += (files[name]['size'] + SECTOR - 1) // SECTOR
    volume = cursor + 11
    paths = []
    for view in range(len(dir_lbas)):
        pair = []
        for endian in ['<', '>']:
            data = bytearray()
            for name in directories:
                raw_name = name.rsplit('/', 1)[-1].encode('utf-16-be' if view else 'ascii') if name else b'\x00'
                parent = name.rsplit('/', 1)[0] if '/' in name else ''
                data += bytes([len(raw_name), 0]) + struct.pack(endian + 'IH', dir_lbas[view][name], indices[parent])
                data += raw_name + b'\x00' * (len(raw_name) % 2)
            assert len(data) < SECTOR
            pair.append(bytes(data))
        paths.append(pair)
    with Path(target).open('xb') as out, Path(source).open('rb') as inp:
        out.truncate(volume * SECTOR + 123)
        for view in range(len(dir_lbas)):
            data = bytearray(SECTOR)
            data[0:7] = bytes([1 if view == 0 else 2]) + b'CD001\x01'
            data[8:40] = b'PSP GAME'.ljust(32, b' ')
            data[40:72] = b'JEWELIC_LAYOUT_TEST'.ljust(32, b' ')
            data[80:88] = both(volume)
            if view:
                data[88:91] = b'%/E'
            data[120:128] = b'\x01\x00\x00\x01' * 2
            data[128:132] = struct.pack('<H', SECTOR) + struct.pack('>H', SECTOR)
            data[132:140] = both(len(paths[view][0]))
            data[140:144] = struct.pack('<I', 32 + view * 2)
            data[148:152] = struct.pack('>I', 33 + view * 2)
            data[156:190] = rec(b'\x00', dir_lbas[view][''], SECTOR, True)
            data[881] = 1
            out.seek((16 + view) * SECTOR)
            out.write(data)
            for t in range(2):
                out.seek((32 + view * 2 + t) * SECTOR)
                out.write(paths[view][t])
            for name in directories:
                parent = name.rsplit('/', 1)[0] if '/' in name else ''
                raw = bytearray(rec(b'\x00', dir_lbas[view][name], SECTOR, True) + rec(b'\x01', dir_lbas[view][parent], SECTOR, True))
                for child in sorted(set(directories) - {''}, reverse=True):
                    p = child.rsplit('/', 1)[0] if '/' in child else ''
                    if p == name:
                        label = child.rsplit('/', 1)[-1].encode('utf-16-be' if view else 'ascii')
                        raw += rec(label, dir_lbas[view][child], SECTOR, True)
                for child in sorted(files, reverse=True):
                    p = child.rsplit('/', 1)[0] if '/' in child else ''
                    if p == name:
                        label = (child.rsplit('/', 1)[-1] + ';1').encode('utf-16-be' if view else 'ascii')
                        raw += rec(label, positions[child], files[child]['size'])
                assert len(raw) <= SECTOR
                out.seek(dir_lbas[view][name] * SECTOR)
                out.write(raw.ljust(SECTOR, b'\x00'))
        out.seek((16 + len(dir_lbas)) * SECTOR)
        out.write(b'\xffCD001\x01' + bytes(SECTOR - 7))
        for name in order:
            row = files[name]
            inp.seek(row['lba'] * SECTOR)
            out.seek(positions[name] * SECTOR)
            remain = row['size']
            while remain:
                data = inp.read(min(remain, 4 * 1024 * 1024))
                assert data
                out.write(data)
                remain -= len(data)
        out.seek(cursor * SECTOR)
        out.write(bytes([90]) * (11 * SECTOR) + b'TRAILING_TEST_BYTES'.ljust(123, b'!'))
    result = inventory(target)
    assert result['files'][install]['lba'] != files[install]['lba']
    return result
