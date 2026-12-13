raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, struct
sys.path.insert(0, _ptp_config.value('input_8f688c098a'))
from cdar import CDAR
d179 = open(_ptp_config.value('input_c3483f728d'), 'rb').read()
m = len(d179) // 2
cs = frozenset(struct.unpack_from('<%dH' % m, d179, 0))
cs2 = None
try:
    d2 = open(_ptp_config.value('input_015bff8ad1'), 'rb').read()
    m2 = len(d2) // 2
    cs2 = frozenset(struct.unpack_from('<%dH' % m2, d2, 0))
except:
    pass
c = CDAR(_ptp_config.value('input_f8104483e9'))

def max_run(vv):
    best = 0
    cur = 0
    bestpos = 0
    pos = 0
    for v in vv:
        if v in cs or (cs2 and v in cs2) or v == 0:
            cur += 1
            if cur > best:
                best = cur
                bestpos = pos - cur + 1
        else:
            cur = 0
        pos += 1
    return (best, bestpos)
res = []
for i in range(c.count):
    try:
        raw = c.raw(i)
        if len(raw) < 16:
            continue
        data = zlib.decompress(raw) if raw[0] == 120 else raw
    except Exception:
        continue
    if len(data) < 256:
        continue
    n = len(data) // 2
    if n > 400000:
        nn = 400000
    else:
        nn = n
    vv = struct.unpack_from('<%dH' % nn, data, 0)
    best, pos = max_run(vv)
    if best >= 24:
        res.append((best, i, len(data), pos))
res.sort(reverse=True)
print('entries with charset run >=24:', len(res))
for best, i, sz, pos in res[:20]:
    print(f'  entry {i}: {sz}B run {best} @u16[{pos}]')
