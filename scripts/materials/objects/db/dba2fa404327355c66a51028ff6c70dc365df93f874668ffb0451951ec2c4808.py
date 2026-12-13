raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, struct, collections
sys.path.insert(0, _ptp_config.value('input_30d4fb5883'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_42bae94b38'))
d179 = open(_ptp_config.value('input_a9b4ecdafd'), 'rb').read()
m = len(d179) // 2
vals = struct.unpack_from('<%dH' % m, d179, 0)
cs = frozenset(vals)
pua_set = frozenset((v for v in vals if 57408 <= v <= 60068))
b = None
for i in range(c.count):
    try:
        raw = c.raw(i)
        if len(raw) < 16:
            continue
        data = zlib.decompress(raw) if raw[0] == 120 else raw
    except Exception:
        continue
    if data[:4] == b'GT1G':
        b = data
        break
n = len(b) // 2
vv = struct.unpack_from('<%dH' % n, b, 0)
rng = collections.Counter()
for v in vv:
    if v == 0:
        rng['zero'] += 1
    elif v in pua_set:
        rng['charset_pua'] += 1
    elif 33088 <= v <= 40956:
        rng['sjis_range'] += 1
    elif 57344 <= v <= 65535:
        rng['pua_other'] += 1
    elif v < 256:
        rng['small'] += 1
    else:
        rng['other'] += 1
print('GT1G u16 histogram:', rng.most_common())
print('head 32 u16:', [hex(v) for v in vv[:32]])
dist = set((v for v in vv if v in pua_set))
print('distinct charset-PUA:', len(dist))
run = []
for j, v in enumerate(vv):
    if 33088 <= v <= 40956:
        run.append((j, v))
        if len(run) > 20:
            break
print('first sjis-ish:', [(j, hex(v)) for j, v in run[:20]])
