"""Create the metadata-only inventory for [PC]lesson -レッスン-."""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import subprocess
import zlib
from pathlib import Path


MARK_LENGTH = {0xED: 18, 0xEC: 13, 0xF0: 15}
ENTRY_STRUCT = struct.Struct('<BBIIQI')


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def murmur2(data: bytes, seed: int = 0) -> int:
    mask = 0xFFFFFFFF
    coefficient = 0x5BD1E995
    state = (seed ^ len(data)) & mask
    end = len(data) - (len(data) % 4)
    for offset in range(0, end, 4):
        word = int.from_bytes(data[offset:offset + 4], 'little')
        word = (word * coefficient) & mask
        word ^= word >> 24
        word = (word * coefficient) & mask
        state = ((state * coefficient) & mask) ^ word
    tail = data[end:]
    if tail:
        state ^= int.from_bytes(tail, 'little')
        state = (state * coefficient) & mask
    state ^= state >> 13
    state = (state * coefficient) & mask
    return (state ^ (state >> 15)) & mask


def outer_inventory(source: Path, seven_zip: str) -> list[dict]:
    listing = subprocess.check_output(
        [seven_zip, 'l', '-slt', '-sccUTF-8', str(source)],
        text=True,
        encoding='utf-8',
        errors='strict',
    )
    listing = listing.split('----------', 1)[1]
    records: list[dict] = []
    current: dict[str, str] = {}
    for line in listing.splitlines():
        if not line.strip():
            if current.get('Path') and current.get('Path') != str(source):
                records.append(current)
            current = {}
            continue
        if ' = ' in line:
            key, value = line.split(' = ', 1)
            current[key] = value
    if current.get('Path') and current.get('Path') != str(source):
        records.append(current)
    result = []
    for record in records:
        path = record['Path']
        result.append({
            'path': path,
            'folder': record.get('Folder', '-') == '+',
            'size': int(record.get('Size', '0')),
            'packed_size': int(record.get('Packed Size', '0')),
            'crc32': record.get('CRC'),
            'method': record.get('Method'),
        })
    return result


def parse_ypf(path: Path) -> dict:
    raw = path.read_bytes()
    if raw[:4] != b'YPF\x00':
        raise ValueError('not a YPF container')
    version, count, index_size, reserved1, reserved2, reserved3, reserved4 = struct.unpack_from('<7I', raw, 4)
    if version != 500 or count != 240 or index_size != 10804 or any((reserved1, reserved2, reserved3, reserved4)):
        raise ValueError((version, count, index_size))
    cursor = 32
    entries = []
    mask = None
    for index in range(count):
        name_hash, mark = struct.unpack_from('<IB', raw, cursor)
        cursor += 5
        name_length = MARK_LENGTH.get(mark)
        if name_length is None:
            raise ValueError((index, mark))
        encoded = raw[cursor:cursor + name_length]
        cursor += name_length
        if mask is None:
            mask = encoded[0] ^ ord('y')
        name_bytes = bytes(value ^ mask for value in encoded)
        name = name_bytes.decode('cp932')
        if not name.startswith('ysbin\\') or not name.endswith('.ybn'):
            raise ValueError((index, name))
        kind, compressed, unpacked_size, stored_size, offset, check_value = ENTRY_STRUCT.unpack_from(raw, cursor)
        cursor += ENTRY_STRUCT.size
        end = offset + stored_size
        if end + 4 > len(raw):
            raise ValueError((index, name, offset, stored_size))
        stored = raw[offset:end]
        tail = raw[end:end + 4]
        if kind != 0 or compressed not in (0, 1):
            raise ValueError((index, kind, compressed))
        if compressed:
            decoder = zlib.decompressobj()
            unpacked = decoder.decompress(stored) + decoder.flush()
            if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
                raise ValueError((index, name, 'zlib extent'))
        else:
            unpacked = stored
        if len(unpacked) != unpacked_size:
            raise ValueError((index, name, len(unpacked), unpacked_size))
        if tail != b'\0\0\0\0':
            raise ValueError((index, name, tail.hex()))
        if murmur2(name_bytes) != name_hash:
            raise ValueError((index, name, 'name hash'))
        if murmur2(stored) != check_value:
            raise ValueError((index, name, 'stored hash'))
        entries.append({
            'index': index,
            'name': name,
            'name_hash': f'0x{name_hash:08X}',
            'mark': f'0x{mark:02X}',
            'kind': kind,
            'compressed': bool(compressed),
            'offset': offset,
            'stored_end': end,
            'tail_offset': end,
            'gap_after': None,
            'unpacked_size': unpacked_size,
            'stored_size': stored_size,
            'stored_sha256': sha256(stored),
            'unpacked_sha256': sha256(unpacked),
            'check_value': f'0x{check_value:08X}',
            'tail_hex': tail.hex(),
            'tail_u32': 0,
            'magic': unpacked[:4].decode('ascii', errors='replace'),
        })
    if cursor != index_size:
        raise ValueError((cursor, index_size))
    by_offset = sorted(entries, key=lambda item: item['offset'])
    if by_offset[0]['offset'] != index_size or len({item['name'] for item in entries}) != count:
        raise ValueError('unexpected data start or duplicate name')
    for left, right in zip(by_offset, by_offset[1:]):
        left['gap_after'] = right['offset'] - left['stored_end']
        if left['gap_after'] != 4:
            raise ValueError((left['name'], left['gap_after']))
    by_offset[-1]['gap_after'] = len(raw) - by_offset[-1]['stored_end']
    if by_offset[-1]['gap_after'] != 4:
        raise ValueError(('final gap', by_offset[-1]['gap_after']))
    return {
        'path': r'pac\ysbin.ypf',
        'sha256': sha256(raw),
        'bytes': len(raw),
        'header': {'magic': 'YPF\\0', 'version': version, 'count': count, 'index_size': index_size},
        'checks': 'MurmurHash2 seed 0 for original CP932 names and stored extents. Every payload followed by four zero bytes. Exclusive end offsets.',
        'members': entries,
    }


def selected_record(path: Path, entry: dict) -> dict:
    data = path.read_bytes()
    crc = f'{zlib.crc32(data):08X}'
    if crc != entry['crc32'] or len(data) != entry['size']:
        raise ValueError((entry['path'], 'selected member mismatch'))
    return {'path': entry['path'], 'selected_basename': path.name, 'bytes': len(data), 'sha256': sha256(data), 'crc32': crc}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--selected-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--seven-zip', default=__import__('os').environ.get('SEVEN_ZIP', '7z'))
    args = parser.parse_args()
    outer = outer_inventory(args.source, args.seven_zip)
    if len(outer) != 30 or sum(item['folder'] for item in outer) != 2:
        raise ValueError(len(outer))
    outer_by_name = {entry['path']: entry for entry in outer}
    with args.source.open('rb') as stream:
        source_hash = hashlib.file_digest(stream, 'sha256').hexdigest()
    if source_hash != '5c9863c0f31b5568a0aa5aa81d60360201875480941ca687e53650f667baffe0':
        raise ValueError('source edition mismatch')
    selected = args.selected_dir
    ypf = selected / 'ysbin.ypf'
    lesson_dl = selected / 'lesson_dl.exe'
    if not ypf.is_file() or not lesson_dl.is_file():
        raise FileNotFoundError('selected lesson_dl.exe and ysbin.ypf are required')
    document = {
        'title': '[PC]lesson -レッスン-',
        'source': {'name': args.source.name, 'bytes': args.source.stat().st_size, 'sha256': source_hash},
        'outer': {'format': 'RAR5 self-extracting archive', 'offset': 298496, 'file_count': 28, 'folder_count': 2, 'files': outer},
        'selected': {
            'files': [selected_record(lesson_dl, outer_by_name[lesson_dl.name]), selected_record(ypf, outer_by_name[r'pac\ysbin.ypf'])],
            'ypf': parse_ypf(ypf),
        },
        'scope': 'Only lesson_dl.exe and pac/ysbin.ypf were selected. Other external packages were not decoded.',
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(json.dumps(document, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'output': str(args.output), 'outer_entries': len(outer), 'ypf_members': 240}, ensure_ascii=False))


if __name__ == '__main__':
    main()
