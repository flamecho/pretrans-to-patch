raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, io, re
from collections import Counter

def parse_mrgd00(buf, base=0):
    if buf[base:base + 6] != b'mrgd00':
        return None
    cnt = struct.unpack('<H', buf[base + 6:base + 8])[0]
    ds = 6 + 2 + cnt * 8
    ents = []
    for j in range(cnt):
        so, of, ssu, sz = struct.unpack('<HHHH', buf[base + 8 + j * 8:base + 16 + j * 8])
        rs = (ssu - 1) // 32 * 65536 + sz
        ro = base + ds + so * 2048 + of
        ents.append((ro, rs))
    return ents

def walk(buf, base, depth, path, out, maxdepth=4):
    if depth > maxdepth:
        return
    ents = parse_mrgd00(buf, base)
    if ents is None:
        out.append((path, base, buf[base:base + 16]))
        return
    for j, (ro, rs) in enumerate(ents):
        walk(buf, ro, depth + 1, path + '/m%d' % j, out, maxdepth)
buf = open(_ptp_config.value('input_43893e7af9'), 'rb').read()
out = []
walk(buf, 0, 0, 'D', out)
print('total leaf nodes (as mrgd00-chain leaves):', len(out))
for path, base, head in out[:60]:
    print('%-40s off=0x%X head=%s %r' % (path, base, head.hex(), head))
