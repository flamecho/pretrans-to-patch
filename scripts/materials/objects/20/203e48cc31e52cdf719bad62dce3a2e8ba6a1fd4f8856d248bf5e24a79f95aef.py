# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
def _historical_source_entry():
    import struct, os, sys
    ARCH = __import__('os').environ.get('PRETRANS_PATH_693484C608B6', 'input/Game.rgssad')
    OUT = __import__('os').environ.get('PRETRANS_PATH_7D9908E731B6', 'work')
    os.makedirs(OUT, exist_ok=True)
    d = open(ARCH, 'rb').read()
    assert d[:8] == b'RGSSAD\x00\x01'
    pos = 8
    magic = 3735931646

    def adv():
        global magic
        old = magic
        magic = magic * 7 + 3 & 4294967295
        return old
    entries = []
    while pos + 4 <= len(d):
        ln = struct.unpack('<I', d[pos:pos + 4])[0]
        pos += 4
        ln ^= adv()
        if ln == 0 or ln > 100000:
            break
        name = bytearray()
        for i in range(ln):
            name.append(d[pos + i] ^ adv() & 255)
        pos += ln
        name = bytes(name).decode('cp932', 'replace').replace('\\', '/')
        size = struct.unpack('<I', d[pos:pos + 4])[0]
        pos += 4
        size ^= adv()
        data_start = pos
        entries.append((name, size, data_start, magic))
        pos += size
    print('entries', len(entries), 'end', pos, 'total', len(d))
    print('first', entries[:3])
    print('last', entries[-3:])
    for name, size, data_start, m in entries:
        buf = bytearray(d[data_start:data_start + size])
        k = m
        nfull = len(buf) // 4
        for i in range(nfull):
            w = int.from_bytes(buf[i * 4:i * 4 + 4], 'little') ^ k
            buf[i * 4:i * 4 + 4] = w.to_bytes(4, 'little')
            k = k * 7 + 3 & 4294967295
        for j in range(nfull * 4, len(buf)):
            buf[j] ^= k >> (j - nfull * 4) * 8 & 255
        dst = os.path.join(OUT, name)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, 'wb').write(buf)
    print('extracted', len(entries))
if __name__ == '__main__':
    import argparse
    _description = 'Historical source reference. Adapt explicit paths, dependencies and output handling before use; original entry is not invoked.'
    argparse.ArgumentParser(description=_description).parse_args()
    raise SystemExit(_description)
