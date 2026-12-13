import struct, zlib

def read_cdar(data, base=0):
    if data[:4] != b'CDAR':
        raise ValueError('not cdar')
    cnt = struct.unpack_from('<I', data, 8)[0]
    ent = 16 + 4 * cnt + 15 & ~15
    out = []
    for i in range(cnt):
        o, d, s = struct.unpack_from('<III', data, ent + 12 * i)
        out.append((o, d, s))
    return (cnt, out)

def entry_data(data, e):
    o, d, s = e
    blob = data[o:o + s]
    if len(blob) >= 2 and blob[0] == 120:
        try:
            return zlib.decompress(blob)
        except Exception:
            pass
    return blob
