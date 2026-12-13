raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, struct
sys.path.insert(0, _ptp_config.value('input_8bfddf47a7'))
from cdar import CDAR
d = open(_ptp_config.value('input_1ef9a13616'), 'rb').read()
n = len(d) // 2
vals = struct.unpack_from('<%dH' % n, d, 0)
charset = set(vals)
print('charset size', len(charset))
c = CDAR(_ptp_config.value('input_716a03a0a6'))
best = []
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
    nn = len(data) // 2
    vv = struct.unpack_from('<%dH' % nn, data, 0)
    step = max(1, nn // 4000)
    hit = 0
    tot = 0
    for j in range(0, nn, step):
        v = vv[j]
        tot += 1
        if v in charset or v == 0:
            hit += 1
    ratio = hit / tot if tot else 0
    if ratio > 0.55:
        best.append((ratio, i, len(data)))
best.sort(reverse=True)
print('entries with charset-hit ratio >0.55:', len(best))
for r, i, sz in best[:25]:
    print(f'  entry {i}: {sz}B ratio {r:.2f}')
