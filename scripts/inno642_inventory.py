import argparse
import hashlib
import json
import lzma
import mmap
from pathlib import Path
import struct
import zlib


def block(raw, offset):
    checksum, length, mode = struct.unpack_from('<IIB', raw, offset)
    if mode != 1 or zlib.crc32(raw[offset+4:offset+9]) != checksum:
        raise ValueError('Unsupported header or CRC')
    start = offset + 9
    end = start + length
    if end > len(raw):
        raise ValueError('Truncated block')
    packed = bytearray()
    for pos in range(start, end, 4100):
        chunk = raw[pos:min(pos+4100, end)]
        if len(chunk) <= 4 or zlib.crc32(chunk[4:]) != int.from_bytes(chunk[:4], 'little'):
            raise ValueError('Chunk CRC')
        packed.extend(chunk[4:])
    if len(packed) < 6 or packed[0] != 0x5d:
        raise ValueError('Unsupported LZMA properties')
    filters = [dict(id=lzma.FILTER_LZMA1, dict_size=int.from_bytes(packed[1:5], 'little'))]
    return lzma.decompress(packed[5:], format=lzma.FORMAT_RAW, filters=filters), end


def entries(header, records, start, stream):
    if not records or len(records) % 87 or start < 4:
        raise ValueError('Expected 87-byte records and first name offset')
    expected = 0
    result = []
    for index in range(len(records)//87):
        end = start + struct.unpack_from('<I', header, start-4)[0]
        original = header[start:end].decode('utf-16le')
        if not original.startswith('{app}\\') or struct.unpack_from('<I', header, end+52)[0] != index:
            raise ValueError('Unexpected filename layout')
        first, last, position, offset, size, packed, digest = struct.unpack_from('<IIIQQQ32s', records, index*87)
        if first or last or position or offset != expected or not packed:
            raise ValueError('Expected single solid stream')
        name = original[6:].replace('\\', '/')
        item = dict(index=index, name=name, original_name=original, offset=offset, size=size, sha256=digest.hex())
        if '/scripts/' in name.lower() and name.endswith('.bundle'):
            stream.seek(offset)
            data = stream.read(size)
            if len(data) != size or not data.startswith(b'UnityFS\0') or hashlib.sha256(data).digest() != digest:
                raise ValueError(name)
            item['verified'] = True
        result.append(item)
        expected += size
        start = end + 83
    if stream.seek(0, 2) != expected:
        raise ValueError('Stream size mismatch')
    return result


def main():
    parser = argparse.ArgumentParser(description='Inno 6.4.2 single solid stream inventory to stdout. Supply setup, decompressed stream and first UTF-16 name offset in decoded header.')
    parser.add_argument('--setup', type=Path)
    parser.add_argument('--stream', type=Path)
    parser.add_argument('--first-name', type=int)
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test:
        from io import BytesIO
        name = '{app}\\x\\scripts\\test.bundle'.encode('utf-16le')
        data = b'UnityFS\0test'
        record = struct.pack('<IIIQQQ32s', 0, 0, 0, 0, len(data), 1, hashlib.sha256(data).digest()) + bytes(19)
        if not entries(struct.pack('<I', len(name))+name+bytes(56), record, 4, BytesIO(data))[0]['verified']:
            raise ValueError('Self-test failed')
        print('OK')
        return
    if not args.setup or not args.stream or args.first_name is None:
        parser.error('Supply --setup --stream --first-name')
    with args.setup.open('rb') as handle, mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ) as raw:
        offset = raw.rfind(b'Inno Setup Setup Data (6.4.2)')
        if offset < 0:
            raise ValueError('Missing Inno 6.4.2 signature')
        header, offset = block(raw, offset+64)
        records, _ = block(raw, offset)
    with args.stream.open('rb') as stream:
        print(json.dumps(entries(header, records, args.first_name, stream)))


if __name__ == '__main__':
    main()
