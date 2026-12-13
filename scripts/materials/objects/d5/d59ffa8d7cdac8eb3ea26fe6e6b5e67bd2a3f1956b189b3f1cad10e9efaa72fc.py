"""Recursively walk CDAR nesting; report leaves that look like font atlases
(large, low entropy, high zero ratio)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import collections
import math
import struct
import sys
import zlib
sys.path.insert(0, _ptp_config.value('input_79b76b13dd'))
from cdar2 import CDAR

def parse_cdar_bytes(blob):
    if blob[:4] != b'CDAR' or len(blob) < 16:
        return None
    magic, unk1, cnt, unk2 = struct.unpack('<4sIII', blob[:16])
    if cnt < 1 or cnt > 4000:
        return None
    for base in (16 + 4 * cnt, 16 + 4 * cnt + 15 & ~15):
        if base + 12 * cnt > len(blob):
            continue
        ents, prev, ok = ([], -1, True)
        for k in range(cnt):
            o, d, s = struct.unpack_from('<III', blob, base + 12 * k)
            if o < prev or o > len(blob):
                ok = False
                break
            prev = o
            ents.append((o, d, s))
        if ok and ents:
            return ents
    return None

def decode(blob, e):
    o, d, s = e
    seg = blob[o:o + s]
    if seg[:1] == b'x':
        try:
            return zlib.decompress(seg)
        except Exception:
            return None
    return seg
a = CDAR('DATA.BIN')
seen = []
queue = []
for i in range(a.count):
    o, d, s = a.entries[i]
    a.f.seek(o)
    if a.f.read(4) == b'CDAR':
        queue.append((i, a.data(i)))
cand = []
processed = 0
while queue:
    pid, blob = queue.pop()
    ents = parse_cdar_bytes(blob)
    if not ents:
        continue
    processed += 1
    for k, e in enumerate(ents):
        data = decode(blob, e)
        if data is None:
            continue
        if data[:4] == b'CDAR':
            if processed < 600:
                queue.append((pid, data))
            continue
        if data[:4] == b'RIFF':
            continue
        n = len(data)
        if n < 60000:
            continue
        z = data.count(0) / n
        if 0.45 <= z <= 0.92:
            cnt = collections.Counter(data)
            ent = -sum((c / n * math.log2(c / n) for c in cnt.values()))
            cand.append((n, pid, k, z, ent))
print('cdars processed', processed, 'candidates', len(cand))
cand.sort(reverse=True)
for n, pid, k, z, ent in cand[:50]:
    print('parent=%-6d leaf=%-3d size=%-9d zero=%.3f ent=%.2f' % (pid, k, n, z, ent))
