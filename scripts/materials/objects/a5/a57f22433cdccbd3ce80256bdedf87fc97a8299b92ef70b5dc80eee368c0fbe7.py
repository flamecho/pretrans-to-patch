raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, struct
p = _ptp_config.value('input_f52a0aca0b')
d = open(p, 'rb').read()
print('size', len(d), hex(len(d)))
print('magic', d[:4])
print('first 128 bytes hex:')
print(d[:128].hex())
offs = []
o = 4
while o + 4 <= len(d):
    v = struct.unpack_from('<I', d, o)[0]
    if v == 0:
        break
    offs.append(v)
    o += 4
    if len(offs) > 200:
        break
print('num offsets parsed', len(offs))
print('first 12 offsets', [hex(x) for x in offs[:12]])
if len(offs) >= 3:
    s1 = offs[1] - offs[0]
    s2 = offs[2] - offs[1]
    print('stride1', hex(s1), 'stride2', hex(s2))
if offs:
    e0 = d[offs[0]:offs[0] + 26112]
    import collections
    c = collections.Counter(e0)
    print('entry0 byte range min/max', min(e0), max(e0), 'nonzero frac', sum((1 for x in e0 if x)) / len(e0))
