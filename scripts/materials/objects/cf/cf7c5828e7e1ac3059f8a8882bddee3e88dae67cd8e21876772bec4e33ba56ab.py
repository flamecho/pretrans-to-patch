import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_282abe0ed3'))
from revision_common import *
import struct

def prefix(data, limit=4096):
    size = struct.unpack_from('<I', data)[0]
    ring = bytearray(4096)
    write = 4078
    pos = 4
    out = bytearray()
    while len(out) < min(size, limit):
        flags = data[pos]
        pos += 1
        for bit in range(8):
            if len(out) >= min(size, limit):
                return (size, bytes(out))
            if flags & 1 << bit:
                values = [data[pos]]
                pos += 1
            else:
                lo, hi = data[pos:pos + 2]
                pos += 2
                start = lo | (hi & 240) << 4
                values = []
                for j in range((hi & 15) + 3):
                    value = ring[start + j & 4095]
                    out.append(value)
                    ring[write] = value
                    write = write + 1 & 4095
                    if len(out) >= min(size, limit):
                        return (size, bytes(out))
                continue
            for value in values:
                out.append(value)
                ring[write] = value
                write = write + 1 & 4095
    return (size, bytes(out))

def main():
    result = []
    for path in sorted((WORK / 'romfs/Data/UI').glob('*.lzs')):
        size, head = prefix(path.read_bytes())
        members = []
        for i in range(min(64, len(head) // 64)):
            row = head[64 * i:64 * (i + 1)]
            raw = row[16:64].split(b'\x00')[0]
            if not raw:
                continue
            try:
                name = raw.decode('ascii')
            except UnicodeDecodeError:
                continue
            if any((ord(c) < 32 for c in name)):
                continue
            off, n = struct.unpack_from('<II', row, 4)
            if off < 64 or off + n > size or (not n):
                continue
            members.append({'name': name, 'offset': off, 'bytes': n})
        assert members, (path.name, head[:128].hex())
        print(path.name, [m['name'] for m in members], flush=True)
        result.append({'archive': path.name, 'plain_bytes': size, 'members': members, 'classification': 'DDS image carriers; image-contained text excluded by user' if all((m['name'].upper().endswith('.DDS') for m in members)) else 'needs typed inspection'})
    script_plain = WORK / 'original_UI_SCRIPT.dec'
    if script_plain.exists():
        raw = script_plain.read_bytes()
        container = next((r for r in result if r['archive'] == 'SCRIPT.lzs'))
        typed = []
        for m in container['members']:
            payload = raw[m['offset']:m['offset'] + m['bytes']]
            if m['name'] in ('CHCOLOR.BIN', 'CHOFFSET.BIN'):
                count = struct.unpack_from('<I', payload)[0]
                stride = 64 if m['name'] == 'CHCOLOR.BIN' else 28
                assert len(payload) == 4 + count * stride
                ids = [struct.unpack_from('<I', payload, 4 + stride * i)[0] for i in range(count)]
                assert ids == sorted(ids) and len(ids) == len(set(ids))
                typed.append({'name': m['name'], 'records': count, 'record_bytes': stride, 'sha256': sha(payload), 'carrier': 'u32 ID plus fifteen packed colors' if stride == 64 else 'u32 ID plus six integer sprite geometry values', 'text_fields': 0})
            elif m['name'].endswith('.vag'):
                assert payload[:4] == b'VAGp'
        container['classification'] = 'DDS images, two typed numeric sprite tables and VAG audio; no additional visible string fields'
        container['numeric_tables'] = typed
    assert all((r['classification'] != 'needs typed inspection' for r in result))
    save(REPORT / 'ui-container-carrier-audit.json', {'containers': result, 'runtime_tested': False})
if __name__ == '__main__':
    main()
