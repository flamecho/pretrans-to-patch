"""Strict reader for the matched embedded AMF3 offset/size dictionary.

Contract: big-endian index position, raw-DEFLATE AMF3 dynamic object, inline
UTF-8 keys, inline dense arrays of exactly two AMF3 signed-29 integers.
All members must partition bytes [4,index_position) without gaps/overlap.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import struct
import zlib
W = Path(__file__).resolve().parent
R = W.parent / '解析报告' / '[JP]ジャンのためなら世界を壊す_提取记录_20261211'

def u29(data, at):
    value = 0
    for i in range(4):
        byte = data[at]
        at += 1
        if i == 3:
            return (value << 8 | byte, at)
        value = value << 7 | byte & 127
        if not byte & 128:
            return (value, at)
    raise AssertionError()

def inflate(blob):
    decoder = zlib.decompressobj(-15)
    data = decoder.decompress(blob) + decoder.flush()
    assert decoder.eof and (not decoder.unused_data) and (not decoder.unconsumed_tail)
    return data

def read_index(path):
    raw = path.read_bytes()
    index_at = struct.unpack_from('>I', raw)[0]
    assert 4 <= index_at < len(raw)
    index = inflate(raw[index_at:])
    assert index[:3] == b'\n\x0b\x01'
    at = 3
    entries = {}
    while at < len(index):
        ln, at = u29(index, at)
        assert ln & 1
        ln >>= 1
        if not ln:
            break
        name = index[at:at + ln].decode('utf-8', 'strict')
        at += ln
        assert name not in entries and index[at:at + 3] == b'\t\x05\x01'
        at += 3
        pair = []
        for _ in range(2):
            assert index[at] == 4
            value, at = u29(index, at + 1)
            value = value - (1 << 29) if value & 1 << 28 else value
            assert value >= 0
            pair.append(value)
        entries[name] = pair
    assert at == len(index)
    cursor = 4
    for name, (off, size) in sorted(entries.items(), key=lambda x: x[1][0]):
        assert off == cursor and size > 0 and (off + size <= index_at), (path.name, name, off, cursor)
        cursor += size
    assert cursor == index_at
    return (raw, index, index_at, entries)

def main():
    resources = W / 'selected' / 'GianTame.app' / 'Contents' / 'Resources'
    manifests = []
    for path in (W / 'selected' / 'package.dat', resources / 'stage.dat', resources / 'system.dat'):
        raw, index, index_at, entries = read_index(path)
        manifest = {'path': str(path), 'bytes': len(raw), 'sha256': sha256(raw).hexdigest(), 'index_offset': index_at, 'index_bytes': len(index), 'index_sha256': sha256(index).hexdigest(), 'entries': [], 'byte_partition_complete': True}
        print(path.name, len(entries), Counter((PurePosixPath(n).suffix.lower() for n in entries)))
        for name, (off, size) in sorted(entries.items(), key=lambda x: x[1][0]):
            member = {'name': name, 'offset': off, 'stored_bytes': size, 'stored_sha256': sha256(raw[off:off + size]).hexdigest()}
            suffix = PurePosixPath(name).suffix.lower()
            if suffix in ('.was', '.txt', '.dat', '.csv', '.json', '.xml'):
                dest = W / 'dat_members' / path.stem / name
                assert PurePosixPath(name).name == name and ':' not in name and ('\\' not in name)
                data = inflate(raw[off:off + size])
                dest.parent.mkdir(parents=True, exist_ok=True)
                if dest.exists():
                    assert dest.read_bytes() == data
                else:
                    dest.write_bytes(data)
                member.update(decoded_bytes=len(data), decoded_sha256=sha256(data).hexdigest(), output=str(dest))
                if suffix != '.xml':
                    try:
                        text = data.decode('utf-8', 'strict')
                        print('TEXT', path.name, name, len(data), repr(text[:250]))
                    except UnicodeError:
                        print('BINARY', path.name, name, len(data), data[:16].hex())
            manifest['entries'].append(member)
        manifests.append(manifest)
    (R / 'dat_manifests.json').write_text(json.dumps(manifests, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
if __name__ == '__main__':
    main()
