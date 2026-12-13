raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, collections
sys.path.insert(0, _ptp_config.value('input_2b879c7d6c'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_c25bd929fe'))

def is_sjis_list(b):
    """detect array of uint16 SJIS codes"""
    if len(b) < 200 or len(b) % 2 != 0:
        return None
    n = len(b) // 2
    vals = struct.unpack('<%dH' % n, b[:n * 2])
    ok = 0
    for v in vals:
        if 33088 <= v <= 40956 or 57408 <= v <= 61436 or 32 <= v <= 126 or (161 <= v <= 223) or (v == 0):
            ok += 1
    if ok / n > 0.95:
        return vals
    return None
hits = []
for i in range(cd.count):
    off, decomp, comp = cd.entries[i]
    if decomp > 4000000 or decomp < 100:
        continue
    try:
        d = cd.data(i)
    except Exception:
        continue
    vals = is_sjis_list(d)
    if vals:
        hits.append((i, len(d), vals))
print('SJIS-list-like entries:', len(hits))
for i, sz, vals in hits:
    nz = [v for v in vals if v]
    print('entry %5d size=%8d items=%6d nonzero=%6d  first20=%s' % (i, sz, len(vals), len(nz), ' '.join(('%04x' % v for v in vals[:20]))))
