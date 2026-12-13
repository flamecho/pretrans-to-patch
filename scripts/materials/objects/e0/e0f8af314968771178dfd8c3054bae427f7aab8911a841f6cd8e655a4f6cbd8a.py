raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_a5a9106c32'))
from cdar import CDAR
import collections
cd = CDAR(_ptp_config.value('input_ba0c8fd87f'))
print('count =', cd.count)

def magic(b):
    if b[:4] == b'GXT\x00' or b[:4] == b'GXTf' or b[:3] == b'GXT':
        return 'GXT'
    if b[:4] == b'\x89PNG':
        return 'PNG'
    if b[:4] == b'CRID' or b[:4] == b'CRIL':
        return 'CRI'
    if b[:4] == b'GT1G' or b[:4] == b'G1TG' or b[:4] == b'G1Tf':
        return 'GT1G/G1T'
    if b[:4] == b'PFS\x00' or b[:4] == b'PFS ':
        return 'PFS'
    if b[:4] == b'CDAR' or b[:4] == b'CDAR\x00':
        return 'CDAR'
    if b[:4] == b'\x00\x00\x00\x00':
        return 'ZERO?'
    return b[:4].hex()
hits = collections.defaultdict(list)
for i in range(cd.count):
    try:
        d = cd.data(i)
    except Exception as e:
        continue
    m = magic(d[:8])
    if m in ('GXT', 'GT1G/G1T', 'CRI'):
        hits[m].append((i, len(d)))
    if i <= 60:
        print('entry %4d size=%9d magic=%s' % (i, len(d), m))
print('--- GXT-like entries ---')
for k, v in hits.items():
    print(k, 'count=', len(v), 'first few:', v[:15])
