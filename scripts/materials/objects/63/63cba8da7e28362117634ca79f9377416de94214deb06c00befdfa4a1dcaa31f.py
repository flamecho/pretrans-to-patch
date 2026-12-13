raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, glob, collections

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
        if s + 2 > len(p) or n < 0:
            continue
        tl = struct.unpack_from('<H', p, s)[0]
        if s + 2 + tl <= len(p) and p[s + 2 + tl:] == b'\x00' * (len(p) - s - 2 - tl) and (tl > 0):
            return (p[12:12 + vl - 1], p[q + 2:s], p[s + 2:s + 2 + tl])
    return None
tot = 0
bad = 0
samp = []
for f in sorted(glob.glob(_ptp_config.value('input_be2ddf5aa0'))):
    for t, p in recs(open(f, 'rb').read()):
        if t != 16:
            continue
        m = msg(p)
        if m:
            tot += 1
        else:
            bad += 1
print('ok', tot, 'bad', bad)
