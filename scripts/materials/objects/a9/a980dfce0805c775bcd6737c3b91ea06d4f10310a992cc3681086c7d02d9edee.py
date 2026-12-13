raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, pickle
sys.path.insert(0, _ptp_config.value('input_ca9a95b116'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_6eae757a5a'))
mp = pickle.load(open('h1_mapH.pkl', 'rb'))['mapping']

def u16(entry):
    raw = cd.data(entry)
    n = len(raw) // 2
    return list(struct.unpack('<%dH' % n, raw[:n * 2]))
c2768 = u16(2768)
c179 = u16(179)

def sjis(ch):
    return int.from_bytes(ch.encode('cp932'), 'big')
cp2g2768 = {}
for g, cp in enumerate(c2768):
    if cp and cp not in cp2g2768:
        cp2g2768[cp] = g
cp2g179 = {}
for g, cp in enumerate(c179):
    if cp and cp not in cp2g179:
        cp2g179[cp] = g
code2g = {}
miss = []
for c, ch in sorted(mp.items()):
    cp = sjis(ch)
    g = cp2g2768.get(cp)
    g2 = cp2g179.get(cp)
    if g is None:
        miss.append((c, ch, hex(cp), g2))
    else:
        code2g[c] = g
print('derived %d / known %d   misses %d' % (len(code2g), len(mp), len(miss)))
print('--- code -> glyph(2768)  char  (glyph in 179 if 2768 miss) ---')
for c in sorted(code2g):
    print('%02x -> g%-5d %s' % (c, code2g[c], mp[c]))
print('--- misses (code,char,cp,glyph179) ---')
for m in miss:
    print('  ', m)
gmax = max(code2g.values()) if code2g else 0
print('glyph max =', gmax, '(fits u8?', gmax < 256, ')')
print('glyph count distinct =', len(set(code2g.values())))
