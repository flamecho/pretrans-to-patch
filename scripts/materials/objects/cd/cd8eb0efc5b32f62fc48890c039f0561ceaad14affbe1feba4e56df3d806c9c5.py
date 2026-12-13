raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct, zlib
p = sys.argv[1]
f = open(p, 'rb')
h = f.read(32)
toc_size, ent_size, ent_cnt, blk_size, flags = struct.unpack('>IIIII', h[12:32])
f.seek(32)
toc = f.read(toc_size - 32)
ents = []
for i in range(ent_cnt):
    e = toc[i * ent_size:(i + 1) * ent_size]
    idx = struct.unpack('>i', e[16:20])[0]
    big = int.from_bytes(e[20:25], 'big')
    off = int.from_bytes(e[25:30], 'big')
    ents.append((idx, big, off))

def blockattrs(i):
    f.seek(32 + ent_cnt * ent_size + i * 2)
    v = struct.unpack('>H', f.read(2))[0]
    return v

def get_entry(i, maxbytes=None):
    idx, size, off = ents[i]
    out = bytearray()
    nb = (size + blk_size - 1) // blk_size
    pos = off
    for k in range(nb):
        v = blockattrs(idx + k)
        sz = blk_size if v == 0 else v
        f.seek(pos)
        raw = f.read(sz)
        pos += sz
        if len(raw) >= 2 and raw[0] == 120 and (raw[1] in (218, 156, 1)):
            out += zlib.decompress(raw)
        else:
            out += raw
        if maxbytes and len(out) >= maxbytes:
            break
    return bytes(out)
if __name__ == '__main__':
    a = int(sys.argv[2])
    b = int(sys.argv[3])
    for i in range(a, b):
        d = get_entry(i, 4096)
        print(i, ents[i][1], ents[i][2], d[:64].hex())
        print('   ascii:', ''.join((chr(c) if 32 <= c < 127 else '.' for c in d[:64])))
