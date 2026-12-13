raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, glob, os, collections, re

def recs(b):
    o = 0
    while o + 4 <= len(b):
        t, sz = struct.unpack_from('<HH', b, o)
        if sz < 4 or o + sz > len(b):
            return
        yield (t, b[o + 4:o + sz])
        o += sz

def msg(p):
    if len(p) < 18:
        return None
    vl = struct.unpack_from('<H', p, 10)[0]
    q = 12 + vl
    if q + 2 > len(p):
        return None
    nl = struct.unpack_from('<H', p, q)[0]
    for dd in (0, -1, 1, -2, 2):
        n = nl + dd
        s = q + 2 + n
        if n < 0 or s + 2 > len(p):
            continue
        tl = struct.unpack_from('<H', p, s)[0]
        if tl > 0 and s + 2 + tl <= len(p) and (p[s + 2 + tl:] == b'\x00' * (len(p) - s - 2 - tl)):
            return (p[12:12 + vl - 1], p[q + 2:s], p[s + 2:s + 2 + tl])
    return None
lines = []
names = collections.Counter()
amp = 0
for f in sorted(glob.glob(_ptp_config.value('input_d3b4616fd3')), key=lambda x: int(os.path.basename(x)[:-4])):
    for t, p in recs(open(f, 'rb').read()):
        if t not in (16, 17):
            continue
        m = msg(p)
        if not m:
            continue
        v, nm, tx = m
        s = tx.decode('cp932', 'replace').replace('\\', '')
        nm = nm.decode('cp932', 'replace')
        names[nm] += 1
        if '&' in s:
            amp += 1
        lines.append(s)
print('lines', len(lines), 'amp', amp)
print('names', names.most_common(12))
print('sample:')
for s in lines[:6]:
    print(' ', s)
