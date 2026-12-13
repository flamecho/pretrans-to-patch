"""闇色の魔珠 SCRIPT.PAK 探查 2：按 rq 布局 24 03|X|Y|Z|n|str|0000|TT"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys, collections
SRC = sys.argv[1] if len(sys.argv) > 1 else '_w_W3_yamiiro/romfs/SCRIPT.PAK'
d = open(SRC, 'rb').read()
N = len(d)

def rd(ts, n):
    raw = d[ts:ts + 2 * n]
    if d[ts + 2 * n:ts + 2 * n + 2] != b'\x00\x00':
        return None
    try:
        s = raw.decode('utf-16le')
    except Exception:
        return None
    if '\x00' in s or '�' in s:
        return None
    if any((ord(c) < 32 and c != '\n' for c in s)):
        return None
    return s
recs = []
bad = 0
pos = []
i = 0
while True:
    i = d.find(b'$\x03', i)
    if i < 0:
        break
    pos.append(i)
    i += 1
for p in pos:
    q = p + 8
    if q + 2 > N:
        continue
    n = struct.unpack_from('<H', d, q)[0]
    if not 1 <= n <= 900 or q + 2 + 2 * n + 2 > N:
        bad += 1
        continue
    s = rd(q + 2, n)
    if s is None:
        bad += 1
        continue
    mark = d[q + 2 + 2 * n + 2]
    X, Y, Z = struct.unpack_from('<HHH', d, p + 2)
    recs.append((p, X, Y, Z, mark, s))
print('total 2403', len(pos), 'valid', len(recs), 'bad', bad)
print('marks', collections.Counter((r[4] for r in recs)).most_common())
print('Z=0 count', sum((1 for r in recs if r[3] == 0)))
for r in recs[:10]:
    print(hex(r[0]), 'X=%d Y=%d Z=%d mark=%02x' % (r[1], r[2], r[3], r[4]), repr(r[5][:70]))
print('...')
for r in recs[-5:]:
    print(hex(r[0]), 'X=%d Y=%d Z=%d mark=%02x' % (r[1], r[2], r[3], r[4]), repr(r[5][:70]))
pre = collections.Counter()
for r in recs:
    s = r[5]
    if s.startswith('@'):
        e = s.find('@', 1)
        pre[s[:e + 1] if e > 0 else s[:6]] += 1
print('@name top', pre.most_common(12))
