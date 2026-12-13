raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_faa8153d35'), 'rb').read()
cnt = struct.unpack_from('<I', d, 4)[0]
print('outer count', cnt)
entries = []
o = 8
for i in range(cnt):
    off = struct.unpack_from('<I', d, o)[0]
    sz = struct.unpack_from('<I', d, o + 4)[0]
    entries.append((off, sz))
    o += 8
print('entries', len(entries))
print('entry0', entries[0], 'hex', entries[0][0])
e0 = d[entries[0][0]:entries[0][0] + entries[0][1]]
print('entry0 len', len(e0))

def uniq(b):
    return len(set(b))
print('entry0 chunk entropies (per 512B):')
for k in range(0, len(e0), 512):
    ch = e0[k:k + 512]
    u = uniq(ch)
    flag = '' if u > 40 else '  <-- low (header/solid)'
    print(f'  +{k:#06x} uniq={u:3d} first={ch[:8].hex()}{flag}')
best = 0
bestpos = 0
cur = 1
for i in range(1, len(e0)):
    if e0[i] == e0[i - 1]:
        cur += 1
    else:
        if cur > best:
            best = cur
            bestpos = i - cur
        cur = 1
if cur > best:
    best = cur
    bestpos = len(e0) - cur
print('longest run', best, 'at', hex(bestpos), 'value', hex(e0[bestpos]))
