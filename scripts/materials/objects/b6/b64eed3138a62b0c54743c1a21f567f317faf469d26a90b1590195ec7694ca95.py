"""Independent ISO fixture/readback helpers, locally adapted for Hyakki.

Generic fixture functions retained from the verified Alice PSP helper; all
identity, target bytes, and current payload checks belong to this project.
"""
from pathlib import Path, PurePosixPath
from contextlib import ExitStack
import hashlib
import io
import re
import struct
import pycdlib
from hyakki_intake import WORK
import sys
sys.path.insert(0, str(WORK / 'patcher_v0_1_0'))
from iso_files import ISOImage
SECTOR = 2048

def independent_key(path):
    return '/' + '/'.join((re.sub(';\\d+$', '', part).upper() for part in path.strip('/').split('/')))

def independently_read(path):
    image = pycdlib.PyCdlib()
    image.open(str(path))
    views = {}
    try:
        for label, argument in (('primary', 'iso_path'), ('joliet', 'joliet_path')):
            if label == 'joliet' and (not image.has_joliet()):
                continue
            files = {}
            for directory, _, names in image.walk(**{argument: '/'}):
                for name in names:
                    actual = directory.rstrip('/') + '/' + name

                    class DigestSink:

                        def __init__(self):
                            self.digest = hashlib.sha256()
                            self.size = 0

                        def write(self, block):
                            self.digest.update(block)
                            self.size += len(block)
                            return len(block)
                    sink = DigestSink()
                    image.get_file_from_iso_fp(sink, blocksize=8 << 20, **{argument: actual})
                    key = independent_key(actual)
                    assert key not in files
                    files[key] = {'size': sink.size, 'sha256': sink.digest.hexdigest()}
            views[label] = files
    finally:
        image.close()
    return views

def assert_inventory(path, rows):
    expected = {r['path']: {'size': r['size'], 'sha256': r['sha256']} for r in rows}
    views = independently_read(path)
    assert views and all((files == expected for files in views.values())), str(path)
    return list(views)

def independent_outside_check(source, target, baseline):
    """Derive owned source fields using pycdlib and raw parent directories."""
    image = pycdlib.PyCdlib()
    image.open(str(source))
    changed = {r['path']: r for r in baseline['changed_files']}
    ranges = []
    try:
        with source.open('rb') as stream:
            for label, argument in (('primary', 'iso_path'), ('joliet', 'joliet_path')):
                if label == 'joliet' and (not image.has_joliet()):
                    continue
                for directory, _, names in image.walk(**{argument: '/'}):
                    for name in names:
                        actual = directory.rstrip('/') + '/' + name
                        key = independent_key(actual)
                        if key not in changed:
                            continue
                        row = changed[key]
                        if row['source_size'] == row['target_size']:
                            ranges.extend(((at, at + size) for at, size in image.get_file_byte_extents(**{argument: actual})))
                        else:
                            record = image.get_record(**{argument: actual})
                            parent = record.parent
                            at = parent.extent_location() * SECTOR
                            stream.seek(at)
                            data = stream.read(parent.data_length)
                            position, found = (0, 0)
                            while position < len(data):
                                size = data[position]
                                if not size:
                                    position = (position // SECTOR + 1) * SECTOR
                                    continue
                                raw = data[position:position + size]
                                if raw[33:33 + raw[32]] == record.file_ident:
                                    ranges.extend(((at + position + 1, at + position + 18), (at + position + 26, at + position + 28)))
                                    found += 1
                                position += size
                            assert found > 0
            if any((r['source_size'] != r['target_size'] for r in changed.values())):
                for sector in range(16, 272):
                    stream.seek(sector * SECTOR)
                    block = stream.read(SECTOR)
                    if block[0] in (1, 2):
                        ranges.append((sector * SECTOR + 80, sector * SECTOR + 88))
                    if block[0] == 255:
                        break
    finally:
        image.close()
    merged = []
    for a, b in sorted(set(ranges)):
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    cursor, outside = (0, 0)
    with source.open('rb') as a, target.open('rb') as b:
        while (block := a.read(8 << 20)):
            other = b.read(len(block))
            assert len(other) == len(block)
            left = 0
            for start, end in merged:
                lo, hi = (max(cursor, start), min(cursor + len(block), end))
                if lo < hi:
                    assert block[left:lo - cursor] == other[left:lo - cursor], f'Unowned source bytes at {cursor + left:x}'
                    outside += lo - cursor - left
                    left = hi - cursor
            assert block[left:] == other[left:], f'Unowned source bytes at {cursor + left:x}'
            outside += len(block) - left
            cursor += len(block)
    return {'status': 'PASS', 'independently_derived_owned_ranges': [{'offset': a, 'size': b - a} for a, b in merged], 'source_bytes_outside_owned_resources_and_metadata_unchanged': outside}

def remake_iso(source, target):
    image, original = (pycdlib.PyCdlib(), pycdlib.PyCdlib())
    original.open(str(source))
    image.new(interchange_level=4, joliet=3, vol_ident='SAME_GAME_FILES')
    with ISOImage(source) as parsed:
        rows = list(parsed.files.values())
    directories = sorted({str(parent) for row in rows for parent in PurePosixPath(row['path']).parents if str(parent) != '/'}, key=lambda s: (s.count('/'), s))
    for name in directories:
        image.add_directory(iso_path=name, joliet_path=name)
    handles = ExitStack()
    try:
        for row in sorted(rows, key=lambda r: r['path'], reverse=True):
            handle = handles.enter_context(original.open_file_from_iso(iso_path=row['actual_path']))
            image.add_fp(handle, row['size'], iso_path=row['path'] + ';1', joliet_path=row['path'])
        image.write(str(target))
    finally:
        image.close()
        handles.close()
        original.close()

def update_volume(stream, descriptors):
    stream.seek(0, 2)
    end = stream.tell()
    stream.write(bytes(-end % SECTOR))
    blocks = (end + SECTOR - 1) // SECTOR
    for offset in descriptors:
        stream.seek(offset + 80)
        stream.write(struct.pack('<I', blocks) + struct.pack('>I', blocks))

def separate_joliet_copy(path, member):
    with ISOImage(path) as image:
        entries = image.aliases[member]
        primary_at = image.files[member]['records'][0]['record_at']
        chosen = next((e for e in entries if e['records'][0]['record_at'] != primary_at))
        assert len(chosen['records']) == 1
        value = image.read_entry(chosen, 0, chosen['size'])
        record_at = chosen['records'][0]['record_at']
        descriptors = image.descriptors[:]
    with path.open('r+b') as stream:
        stream.seek(0, 2)
        stream.write(bytes(-stream.tell() % SECTOR))
        at = stream.tell()
        stream.write(value)
        stream.seek(record_at + 2)
        stream.write(struct.pack('<I', at // SECTOR) + struct.pack('>I', at // SECTOR))
        update_volume(stream, descriptors)

def split_extent(path, member, cut):
    with ISOImage(path) as image:
        entries = image.aliases[member]
        assert all((len(e['records']) == 1 and len(e['spans']) == 1 for e in entries))
        assert all((e['spans'] == entries[0]['spans'] for e in entries))
        size = entries[0]['size']
        old = entries[0]['spans'][0]['physical']
        record_positions = sorted({e['records'][0]['record_at'] for e in entries})
        descriptors = image.descriptors[:]
    assert 0 < cut < size and cut % SECTOR == 0
    with path.open('rb') as source, path.open('r+b') as stream:
        stream.seek(0, 2)
        stream.write(bytes(-stream.tell() % SECTOR))
        tail_at = stream.tell()
        source.seek(old + cut)
        remaining = size - cut
        while remaining:
            value = source.read(min(remaining, 8 << 20))
            assert value
            stream.write(value)
            remaining -= len(value)
        for at in record_positions:
            sector = at // SECTOR * SECTOR
            offset = at - sector
            stream.seek(sector)
            directory = bytearray(stream.read(SECTOR))
            length = directory[offset]
            assert directory[-length:] == bytes(length), 'Fixture directory needs another sector'
            first = bytearray(directory[offset:offset + length])
            second = bytearray(first)
            first[25] |= 128
            first[10:18] = struct.pack('<I', cut) + struct.pack('>I', cut)
            second[25] &= 127
            second[2:10] = struct.pack('<I', tail_at // SECTOR) + struct.pack('>I', tail_at // SECTOR)
            second[10:18] = struct.pack('<I', size - cut) + struct.pack('>I', size - cut)
            directory = directory[:offset] + first + second + directory[offset + length:-length]
            assert len(directory) == SECTOR
            stream.seek(sector)
            stream.write(directory)
        update_volume(stream, descriptors)

def split_directory_aware(path, member, cut):
    """Repack each complete parent directory; records never cross sectors."""
    image = pycdlib.PyCdlib()
    image.open(str(path))
    parents = {}
    try:
        for argument in ['iso_path', 'joliet_path']:
            record = image.get_record(**{argument: member + (';1' if argument == 'iso_path' else '')})
            parent = record.parent
            parents[parent.extent_location() * 2048, parent.data_length] = record.file_ident
    finally:
        image.close()
    with ISOImage(path) as parsed:
        entries = parsed.aliases[member]
        assert all((len(e['spans']) == 1 and e['spans'] == entries[0]['spans'] for e in entries))
        old, size = (entries[0]['spans'][0]['physical'], entries[0]['size'])
        descriptors = parsed.descriptors[:]
    assert 0 < cut < size and cut % 2048 == 0
    with path.open('rb') as source, path.open('r+b') as stream:
        stream.seek(0, 2)
        stream.write(bytes(-stream.tell() % 2048))
        tail = stream.tell()
        source.seek(old + cut)
        remaining = size - cut
        while remaining:
            chunk = source.read(min(remaining, 8 << 20))
            assert chunk
            stream.write(chunk)
            remaining -= len(chunk)
        for (at, capacity), identity in parents.items():
            stream.seek(at)
            data = stream.read(capacity)
            rows, pos, found = ([], 0, 0)
            while pos < capacity:
                length = data[pos]
                if not length:
                    pos = (pos // 2048 + 1) * 2048
                    continue
                row = bytearray(data[pos:pos + length])
                assert len(row) == length and pos % 2048 + length <= 2048
                if row[33:33 + row[32]] == identity:
                    first, second = (bytearray(row), bytearray(row))
                    first[25] |= 128
                    first[10:18] = struct.pack('<I', cut) + struct.pack('>I', cut)
                    second[2:10] = struct.pack('<I', tail // 2048) + struct.pack('>I', tail // 2048)
                    second[10:18] = struct.pack('<I', size - cut) + struct.pack('>I', size - cut)
                    rows.extend([first, second])
                    found += 1
                else:
                    rows.append(row)
                pos += length
            assert found == 1
            rebuilt = bytearray()
            for row in rows:
                if len(rebuilt) % 2048 + len(row) > 2048:
                    rebuilt.extend(bytes(-len(rebuilt) % 2048))
                rebuilt.extend(row)
            assert len(rebuilt) <= capacity
            stream.seek(at)
            stream.write(rebuilt.ljust(capacity, b'\x00'))
        update_volume(stream, descriptors)
