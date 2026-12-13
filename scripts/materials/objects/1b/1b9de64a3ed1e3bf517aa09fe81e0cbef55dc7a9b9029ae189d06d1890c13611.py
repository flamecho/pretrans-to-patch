"""对 event.enc 全库尝试各种逐字节/逐字映射, 看哪种能显著提高 "干净 cp932 覆盖率" """
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract_v14 as V
ents = V.entries('out1')
BLOCK = b''.join(ents)

def cover(d, sup):
    n = len(d)
    i = 0
    txt = 0
    while i < n - 1:
        a, b = (d[i], d[i + 1])
        if (129 <= a <= 159 or 224 <= a <= 252) and (64 <= b <= 126 or 128 <= b <= 252):
            try:
                c = bytes([a, b]).decode('cp932')
            except Exception:
                c = None
            if c and c in sup:
                txt += 2
                i += 2
                continue
        i += 1
    return txt / max(1, n)
sup = V.support_set_only = None
import struct
sup = set()
for fn in ('FontData.l', 'FullFontData.l', 'IndDivFontData.l'):
    p = os.path.join('out1', fn)
    d = open(p, 'rb').read()
    for o in range(8, len(d) - 11, 12):
        v = struct.unpack('<6H', d[o:o + 12])
        if v[0]:
            sup.add(chr(v[0]))
sample = BLOCK[:800000]
base = cover(sample, sup)
print('baseline cover = %.2f%%' % (100 * base))
rev = bytes((int('{:08b}'.format(b)[::-1], 2) for b in range(256)))
nib = bytes(((b & 15) << 4 | b >> 4 for b in range(256)))
cands = {'identity': bytes(range(256)), 'bitrev8': rev, 'nibbleswap': nib, 'xor40': bytes((b ^ 64 for b in range(256))), 'xor80': bytes((b ^ 128 for b in range(256))), 'add0c': bytes((b + 12 & 255 for b in range(256))), 'sub0c': bytes((b - 12 & 255 for b in range(256))), 'bitshift_l1': bytes(((b << 1 | b >> 7) & 255 for b in range(256))), 'bitshift_r1': bytes(((b >> 1 | b << 7) & 255 for b in range(256))), 'minus_highnib': bytes((b - (b >> 4) for b in range(256)))}
res = []
for name, tab in cands.items():
    res.append((cover(sample.translate(tab), sup), name))
res.append((cover(b''.join((sample[i:i + 2][::-1] for i in range(0, len(sample) - 1, 2))), sup), 'byteswap16'))
res.append((cover(b''.join((sample[i:i + 4][::-1] for i in range(0, len(sample) - 3, 4))), sup), 'byteswap32'))
res.append((cover(sample[1:], sup), 'offset1'))
res.sort(reverse=True)
for c, n in res:
    print('  %-14s %.2f%%  %s' % (n, 100 * c, '<<<' if c > base * 1.1 else ''))
