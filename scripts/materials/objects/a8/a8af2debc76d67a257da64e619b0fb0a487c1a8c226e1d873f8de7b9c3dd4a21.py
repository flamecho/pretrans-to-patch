raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, struct
sys.path.insert(0, _ptp_config.value('input_57e00695c3'))
from cdar import CDAR
d179 = open(_ptp_config.value('input_dbe0c67c51'), 'rb').read()
m = len(d179) // 2
vals = struct.unpack_from('<%dH' % m, d179, 0)
cs = frozenset(vals)
pua_set = frozenset((v for v in vals if 57408 <= v <= 60068))
print('charset PUA distinct:', len(pua_set))
c = CDAR(_ptp_config.value('input_9ceb5dbbba'))
res = []
for i in range(c.count):
    try:
        raw = c.raw(i)
        if len(raw) < 16:
            continue
        data = zlib.decompress(raw) if raw[0] == 120 else raw
    except Exception:
        continue
    if len(data) < 512:
        continue
    n = min(len(data) // 2, 300000)
    vv = struct.unpack_from('<%dH' % n, data, 0)
    dist = set()
    cnt = 0
    for v in vv:
        if v in pua_set:
            dist.add(v)
            cnt += 1
    if len(dist) >= 40:
        res.append((len(dist), cnt, i, len(data)))
res.sort(reverse=True)
print('files with >=40 distinct charset-PUA:', len(res))
for dc, cnt, i, sz in res[:20]:
    print(f'  entry {i}: {sz}B distinct {dc} total {cnt}')
