raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, numpy as np
sys.path.insert(0, _ptp_config.value('input_a5f3b6636d'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_2e976b25b2'))

def nested_blob(pid, sub):
    d = cd.data(pid)
    _, _, cnt, _ = struct.unpack_from('<4sIII', d, 0)
    eo = 16 + 4 * cnt + 15 & ~15
    raw = d[eo:eo + 12 * cnt]
    o, ds, s = struct.unpack_from('<III', raw, 12 * sub)
    blob = d[o:o + s]
    if blob[:1] == b'x':
        try:
            blob = zlib.decompress(blob)
        except Exception:
            pass
    return blob

def parse_gxt(b):
    version, texCount, dataOffset, dataSize, p4c, p8c, z = struct.unpack_from('<IIIIIII', b, 4)
    ents = []
    for i in range(texCount):
        eo = 32 + 32 * i
        dOff, dSize, palIdx, flags, typ, fmt, w, h, mip = struct.unpack_from('<IIIiiiHHB', b, eo)
        ents.append(dict(dOff=dOff, dSize=dSize, palIdx=palIdx, typ=typ & 4294967295, fmt=fmt & 4294967295, w=w, h=h, mip=mip))
    return ents

def analyze(pid, sub, tex=0):
    b = nested_blob(pid, sub)
    e = parse_gxt(b)[tex]
    w, h = (e['w'], e['h'])
    idx = np.frombuffer(b[e['dOff']:e['dOff'] + w * h], dtype=np.uint8).reshape(h, w)
    print('### n%d.%d tex%d %dx%d' % (pid, sub, tex, w, h))
    vals, counts = np.unique(idx, return_counts=True)
    order = np.argsort(-counts)
    print('  top index values (idx:count):', [(int(vals[i]), int(counts[i])) for i in order[:8]])
    bg = int(vals[order[0]])
    print('  background idx =', bg)
    rowfrac = (idx != bg).mean(axis=1)
    colfrac = (idx != bg).mean(axis=0)
    zerorows = np.where(rowfrac == 0)[0]
    print('  rows total', h, ' all-zero rows:', len(zerorows), '/', h)
    nonempty = np.where(rowfrac > 0.01)[0]
    if len(nonempty):
        gaps = np.diff(nonempty)
        print('  nonempty row range', nonempty[0], '..', nonempty[-1], ' min gap', gaps.min(), ' max gap', gaps.max())
        ug, uc = np.unique(gaps, return_counts=True)
        print('  gap sizes:', list(zip(ug.tolist(), uc.tolist()))[:10])
    zerocols = np.where(colfrac == 0)[0]
    print('  all-zero cols:', len(zerocols), '/', w)
    nonemptyc = np.where(colfrac > 0.01)[0]
    if len(nonemptyc):
        gaps = np.diff(nonemptyc)
        ug, uc = np.unique(gaps, return_counts=True)
        print('  col nonempty', nonemptyc[0], '..', nonemptyc[-1], ' gap sizes:', list(zip(ug.tolist(), uc.tolist()))[:10])
for pid, sub in [(361, 0), (361, 2), (45, 59), (45, 4)]:
    analyze(pid, sub)
