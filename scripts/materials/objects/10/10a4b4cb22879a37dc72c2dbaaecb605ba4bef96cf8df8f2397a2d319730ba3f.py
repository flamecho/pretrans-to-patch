raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, pickle
sys.path.insert(0, _ptp_config.value('input_4b23800e22'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_9b68676ba7'))
mp = pickle.load(open('h1_mapH.pkl', 'rb'))['mapping']

def u16(entry):
    raw = cd.data(entry)
    n = len(raw) // 2
    return list(struct.unpack('<%dH' % n, raw[:n * 2]))
c2768 = u16(2768)

def sjis(ch):
    return int.from_bytes(ch.encode('cp932'), 'big')
cp2g = {}
for g, cp in enumerate(c2768):
    if cp and cp not in cp2g:
        cp2g[cp] = g
code2g = {c: cp2g[sjis(ch)] for c, ch in mp.items() if sjis(ch) in cp2g}
codes = sorted(code2g)
anchors = {14: 0, 4: 380, 39: 375, 20: 50, 22: 379, 62: 376, 29: 10}
ANC = [(c, code2g[c]) for c in anchors if c in code2g]
print('anchors used:', [(hex(c), g) for c, g in ANC])

def check_region(buf, off, le):
    for c in codes:
        p = off + 2 * c
        if p + 2 > len(buf):
            return False
        v = buf[p] | buf[p + 1] << 8 if le else buf[p] << 8 | buf[p + 1]
        if v != code2g[c]:
            return False
    return True

def scan(name, buf, out):
    if len(buf) < 512:
        return
    L = len(buf) - 512
    for le in (True, False):
        for off in range(0, L + 1):
            ok = True
            for c, g in ANC:
                p = off + 2 * c
                if p + 2 > len(buf):
                    ok = False
                    break
                v = buf[p] | buf[p + 1] << 8 if le else buf[p] << 8 | buf[p + 1]
                if v != g:
                    ok = False
                    break
            if ok:
                if check_region(buf, off, le):
                    out.append((name, off, le, len(buf)))
hits = []
for i in range(cd.count):
    try:
        d = cd.data(i)
    except Exception:
        continue
    if d[:4] == b'CDAR':
        try:
            _, _, cnt, _ = struct.unpack_from('<4sIII', d, 0)
            eo = 16 + 4 * cnt + 15 & ~15
            raw = d[eo:eo + 12 * cnt]
            for j in range(cnt):
                o, ds, s = struct.unpack_from('<III', raw, 12 * j)
                blob = d[o:o + s]
                if len(blob) >= 2 and blob[0] == 120:
                    try:
                        blob = zlib.decompress(blob)
                    except Exception:
                        pass
                scan('n%d.%d' % (i, j), blob, hits)
        except Exception:
            pass
    else:
        scan('top%d' % i, d, hits)
print('TOTAL HITS:', len(hits))
for h in hits:
    print('  ', h)
