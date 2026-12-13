raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, collections, io
sys.path.insert(0, _ptp_config.value('input_19134d834b'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_a9cfb06e68'))

class MemCDAR:
    """CDAR reader from bytes"""

    def __init__(self, b):
        self.b = b
        magic, unk1, cnt, unk2 = struct.unpack_from('<4sIII', b, 0)
        if magic != b'CDAR':
            raise ValueError('not CDAR')
        self.count = cnt
        ent_off = 16 + 4 * cnt + 15 & ~15
        raw = b[ent_off:ent_off + 12 * cnt]
        self.entries = []
        for i in range(cnt):
            o, ds, s = struct.unpack_from('<III', raw, 12 * i)
            self.entries.append((o, ds, s))

    def data(self, i):
        o, ds, s = self.entries[i]
        blob = self.b[o:o + s]
        if len(blob) >= 2 and blob[0] == 120:
            try:
                return zlib.decompress(blob)
            except Exception:
                pass
        return blob

def magic_of(d):
    if d[:4] == b'GXT\x00':
        return 'GXT'
    if d[:4] == b'GT1G':
        return 'GT1G'
    if d[:4] == b'CDAR':
        return 'CDAR'
    if d[:4] == b'\x89PNG':
        return 'PNG'
    if d[:2] == b'BM':
        return 'BMP'
    return d[:4].hex()
nested = []
for i in range(cd.count):
    off, decomp, comp = cd.entries[i]
    if decomp > 20000000:
        continue
    d = cd.data(i)
    if d[:4] == b'CDAR':
        nested.append((i, d))
print('nested CDARs:', len(nested), [n[0] for n in nested])
magics = collections.Counter()
samples = collections.defaultdict(list)
for pid, blob in nested:
    try:
        sub = MemCDAR(blob)
    except Exception as e:
        print('nested %d parse fail: %s' % (pid, e))
        continue
    for j in range(sub.count):
        d = sub.data(j)
        m = magic_of(d)
        magics[m] += 1
        if len(samples[m]) < 8:
            samples[m].append((pid, j, len(d)))
print('\nnested contents magic histogram:')
for m, c in magics.most_common(30):
    print('  %-10s %6d   e.g. %s' % (m, c, samples[m][:6]))
