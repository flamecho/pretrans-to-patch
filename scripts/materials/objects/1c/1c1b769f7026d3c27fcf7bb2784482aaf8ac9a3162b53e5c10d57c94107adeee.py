raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, collections
sys.path.insert(0, _ptp_config.value('input_80a7ee67ba'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_b24c6c4f17'))

def probe(blob, want=4096):
    if len(blob) >= 2 and blob[0] == 120:
        try:
            return zlib.decompressobj().decompress(blob, want)
        except Exception:
            return b''
    return blob[:want]
kinds = collections.Counter()
by = collections.defaultdict(list)
for i in range(c.count):
    o, d, s = c.entries[i]
    if s == 0:
        continue
    c.f.seek(o)
    blob = c.f.read(s)
    data = probe(blob)
    if len(data) < 16:
        k = 'tiny'
    elif data[:3] == b'GXT':
        k = 'GXT'
    elif data[:4] == b'CDAR':
        k = 'CDAR'
    elif data[:4] == b'GT1G':
        k = 'GT1G'
    else:
        k = data[:4].hex()
    kinds[k] += 1
    if k not in ('GXT',):
        by[k].append((i, d))
for k, v in kinds.most_common(40):
    lst = by[k][:8]
    print('%-10s %-5d  %s' % (k, v, lst))
