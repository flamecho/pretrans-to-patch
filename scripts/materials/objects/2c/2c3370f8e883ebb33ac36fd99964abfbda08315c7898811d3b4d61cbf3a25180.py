raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections
d = open(_ptp_config.value('input_6a52093e4c'), 'rb').read()
n = len(d) // 2
vv = struct.unpack_from('<%dH' % n, d, 0)
print('entries:', n)
rng = collections.Counter()
for v in vv:
    if v == 0:
        rng['zero'] += 1
    elif 33088 <= v <= 40956:
        rng['sjis'] += 1
    elif 57344 <= v <= 63743:
        rng['pua'] += 1
    elif v < 256:
        rng['small'] += 1
    else:
        rng['other'] += 1
print(rng.most_common())
print('first 40:', [hex(v) for v in vv[:40]])
pp = [i for i, v in enumerate(vv) if 57344 <= v <= 63743]
print('PUA positions first/last:', pp[0] if pp else '-', pp[-1] if pp else '-')
print('around first PUA:', [hex(v) for v in vv[max(0, pp[0] - 8):pp[0] + 12]] if pp else '')
