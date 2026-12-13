raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, re, collections
PSARC = _ptp_config.value('input_03f5d00c9d')
f = open(PSARC, 'rb')
h = f.read(32)
toc_size, ent_size, ent_cnt, blk_size, flags = struct.unpack('>IIIII', h[12:32])
f.seek(32)
toc = f.read(toc_size - 32)
ENTS = []
for i in range(ent_cnt):
    e = toc[i * ent_size:(i + 1) * ent_size]
    idx = struct.unpack('>i', e[16:20])[0]
    big = int.from_bytes(e[20:25], 'big')
    off = int.from_bytes(e[25:30], 'big')
    ENTS.append((idx, big, off))
BT = 32 + ent_cnt * ent_size

def blk(i):
    f.seek(BT + i * 2)
    return struct.unpack('>H', f.read(2))[0]

def get(i):
    idx, size, off = ENTS[i]
    out = bytearray()
    pos = off
    nb = (size + blk_size - 1) // blk_size
    for k in range(nb):
        v = blk(idx + k)
        sz = blk_size if v == 0 else v
        f.seek(pos)
        raw = f.read(sz)
        pos += sz
        if len(raw) >= 2 and raw[0] == 120 and (raw[1] in (218, 156, 1)):
            out += zlib.decompress(raw)
        else:
            out += raw
    return bytes(out)
names = [n for n in open(_ptp_config.value('input_4eae30e4da'), encoding='utf-8', errors='replace').read().split('\n') if n.strip()]

def jpdensity(b):
    n = 0
    i = 0
    while i < len(b) - 1:
        c = b[i]
        if 129 <= c <= 159 or 224 <= c <= 252:
            if 64 <= b[i + 1] <= 252 and b[i + 1] != 127:
                n += 1
                i += 2
                continue
        i += 1
    return n
if __name__ == '__main__':
    pats = sys.argv[1:]
    for pat in pats:
        cands = [n for n in names if pat in n][:2]
        for n in cands:
            i = names.index(n) + 1
            d = get(i)
            print('==', n, 'entry', i, 'size', len(d), 'jp', jpdensity(d))
            print('   hex', d[:64].hex())
            print('   asc', ''.join((chr(c) if 32 <= c < 127 else '.' for c in d[:96])))
