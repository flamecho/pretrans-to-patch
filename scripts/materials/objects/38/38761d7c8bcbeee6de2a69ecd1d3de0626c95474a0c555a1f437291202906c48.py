"""Decode the title's LZSS wrappers and inspect font/script headers."""
from pathlib import Path
import struct
import json
WORK = Path(__file__).resolve().parent

def unpack_lzss(data):
    if data[:4] != b'LZSS':
        return data
    length = struct.unpack_from('<I', data, 4)[0]
    ring = bytearray(4096)
    cursor = 4096 - 16
    src = 8
    out = bytearray()
    while len(out) < length:
        flags = data[src]
        src += 1
        for bit in range(8):
            if len(out) == length:
                break
            if flags & 1 << bit:
                value = data[src]
                src += 1
                out.append(value)
                ring[cursor] = value
                cursor = cursor + 1 & 4095
            else:
                a, b = data[src:src + 2]
                src += 2
                offset = a | (b & 240) << 4
                count = (b & 15) + 3
                assert len(out) + count <= length
                for k in range(count):
                    value = ring[offset + k & 4095]
                    out.append(value)
                    ring[cursor] = value
                    cursor = cursor + 1 & 4095
    assert src == len(data), (src, len(data))
    return bytes(out)

def main():
    target = WORK / 'decoded/font'
    target.mkdir(parents=True, exist_ok=True)
    for path in (WORK / 'source/font').glob('*'):
        data = unpack_lzss(path.read_bytes())
        (target / path.name).write_bytes(data)
        if path.suffix == '.HFD':
            print(path.name, len(data))
            for o in range(0, 256, 16):
                print(f'{o:04x}', data[o:o + 16].hex(' '))
            print('TAIL', data[-128:].hex(' '))
        elif path.name in ('MIDDLE_00.GIM', 'SMALL_00.GIM'):
            print(path.name, len(data), data[:256].hex(' '))
    inventory = []
    for path in (WORK / 'source/image/SCRIPT').rglob('*.SCE'):
        data = path.read_bytes()
        if data[:4] != b'YOX\x00':
            inventory.append({'path': path.relative_to(WORK).as_posix(), 'magic': data[:16].hex()})
            continue
        if struct.unpack_from('<I', data, 4)[0] == 268435458:
            count = struct.unpack_from('<I', data, 8)[0]
            assert len(data) == 32 + count * 76
            inventory.append({'path': path.relative_to(WORK).as_posix(), 'type': 'FID identifier table', 'count': count})
            continue
        code_length, pool_length = struct.unpack_from('<II', data, 8)
        assert 32 + code_length + pool_length == len(data), (path, code_length, pool_length, len(data))
        if struct.unpack_from('<I', data, 4)[0] == 268435457:
            assert pool_length % 128 == 0
            inventory.append({'path': path.relative_to(WORK).as_posix(), 'type': 'YOX native macro descriptors', 'code_length': code_length, 'descriptor_bytes': pool_length, 'descriptor_count': pool_length // 128})
            continue
        pool = data[32 + code_length:]
        strings = []
        offset = 0
        for raw in pool.split(b'\x00'):
            try:
                text = raw.decode('cp932')
            except UnicodeDecodeError:
                print('POOL_DECODE', path, offset, raw[:100].hex())
                text = raw.decode('cp932', errors='backslashreplace')
            if text:
                strings.append({'offset': offset, 'text': text})
            offset += len(raw) + 1
        inventory.append({'path': path.relative_to(WORK).as_posix(), 'code_length': code_length, 'pool_length': pool_length, 'strings': strings})
    out = WORK / 'script_inventory.json'
    out.write_text(json.dumps(inventory, ensure_ascii=False, indent=2), encoding='utf-8')
    print('scripts', len(inventory), 'strings', sum((len(r.get('strings', [])) for r in inventory)))
if __name__ == '__main__':
    main()
