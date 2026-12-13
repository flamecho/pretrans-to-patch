raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, collections
sys.path.insert(0, _ptp_config.value('input_e0092b1ef7'))
sys.path.insert(0, _ptp_config.value('input_f5a91b5f11'))
from cdar import CDAR
from nested_scan import MemCDAR
cd = CDAR(_ptp_config.value('input_b1b8138c2f'))

def parse_gxt(b):
    if b[:4] != b'GXT\x00':
        return None
    version, texCount, dataOffset, dataSize, p4c, p8c, z = struct.unpack_from('<IIIIIII', b, 4)
    entries = []
    for i in range(texCount):
        eo = 32 + 32 * i
        dOff, dSize, palIdx, flags, typ, fmt, w, h, mip = struct.unpack_from('<IIIiiiHHB', b, eo)
        entries.append(dict(dataOff=dOff, dataSize=dSize, palIdx=palIdx, typ=typ & 4294967295, fmt=fmt & 4294967295, w=w, h=h, mip=mip))
    return dict(version=version, texCount=texCount, dataOffset=dataOffset, dataSize=dataSize, p4c=p4c, p8c=p8c, entries=entries)
nested = []
for i in range(cd.count):
    off, decomp, comp = cd.entries[i]
    if decomp > 20000000:
        continue
    d = cd.data(i)
    if d[:4] == b'CDAR':
        nested.append((i, d))
fmtw = collections.Counter()
cands = []
for pid, blob in nested:
    try:
        sub = MemCDAR(blob)
    except Exception:
        continue
    for j in range(sub.count):
        try:
            d = sub.data(j)
        except Exception:
            continue
        g = parse_gxt(d)
        if not g:
            continue
        for e in g['entries']:
            f = e['fmt'] >> 24
            fmtw[f, e['w'], e['h']] += 1
            if f in (148, 149, 152) and min(e['w'], e['h']) >= 128:
                cands.append((pid, j, e['w'], e['h'], f, e['typ'] >> 28))
print('format histogram (nested GXT):')
for k, v in fmtw.most_common(25):
    print('  fmt=%02x %5dx%-5d : %d' % (k[0], k[1], k[2], v))
print('\nfont candidates:')
for c in cands[:40]:
    print('  nested=%d sub=%d  %dx%d fmt=%02x type=%x' % c)
print('  total:', len(cands))
