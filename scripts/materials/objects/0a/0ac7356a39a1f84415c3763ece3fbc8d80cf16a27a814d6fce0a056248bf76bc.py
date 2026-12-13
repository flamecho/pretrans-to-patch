raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, collections, struct
sys.path.insert(0, _ptp_config.value('input_a2227114f6'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_a78e756383'))

def probe(blob, want=1 << 20):
    if len(blob) >= 2 and blob[0] == 120:
        try:
            return zlib.decompressobj().decompress(blob, want)
        except Exception:
            return b''
    return blob[:want]
rows = []
for i in range(c.count):
    o, d, s = c.entries[i]
    if s == 0:
        continue
    c.f.seek(o)
    blob = c.f.read(s)
    data = probe(blob)
    if len(data) < 2048:
        continue
    if data[:3] == b'GXT' or data[:4] == b'GT1G' or data[:4] == b'XF1G':
        continue
    n = len(data) // 2 * 2
    vals = struct.unpack('<%dH' % (n // 2), data[:n])
    cnt = collections.Counter(vals)
    tot = len(vals)
    top10 = sum((v for _, v in cnt.most_common(10)))
    distinct = len(cnt)
    small = sum((1 for v in vals if v < 32768))
    rows.append((top10 / tot, distinct, i, d, small / tot, min(vals), max(vals), data[:4].hex()))
rows.sort(reverse=True)
print('probed', len(rows), flush=True)
for r in rows[:30]:
    print('top10=%.3f distinct=%-6d entry=%-5d decomp=%-9d small=%.2f min=%d max=%d head=%s' % r, flush=True)
