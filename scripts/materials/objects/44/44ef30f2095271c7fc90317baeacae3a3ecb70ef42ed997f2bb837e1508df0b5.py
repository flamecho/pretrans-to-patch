raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, collections
sys.path.insert(0, _ptp_config.value('input_6604f6edc7'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_40e9a03893'))
mag = collections.Counter()
others = collections.defaultdict(list)
for i in range(c.count):
    try:
        raw = c.raw(i)
        if len(raw) < 16:
            mag['tiny'] += 1
            continue
        data = zlib.decompress(raw) if raw[0] == 120 else raw
    except Exception:
        mag['decomp_fail'] += 1
        continue
    if len(data) < 8:
        mag['tiny'] += 1
        continue
    h = data[:4]
    key = h.decode('latin1').replace('\x00', '\\0')
    mag[key] += 1
    if key not in ('GXT', 'CDAR'):
        others[key].append((i, len(data), data[:16].hex()))
print(mag.most_common(20))
print()
for k, v in others.items():
    if k in ('GXT', 'CDAR'):
        continue
    print(f'=== {k!r}: {len(v)} entries')
    for i, sz, h in v[:6]:
        print(f'   entry {i}: {sz}B {h}')
