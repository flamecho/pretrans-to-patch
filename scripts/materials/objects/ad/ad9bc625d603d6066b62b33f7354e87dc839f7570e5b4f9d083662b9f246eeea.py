raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys, collections
SRC = '_w_W3_yamiiro/romfs/SCRIPT.PAK'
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
i = 0
while True:
    i = d.find(b'$\x03', i)
    if i < 0:
        break
    q = i + 8
    if q + 2 > N:
        break
    n = struct.unpack_from('<H', d, q)[0]
    if 1 <= n <= 900 and q + 2 + 2 * n + 2 <= N:
        s = rd(q + 2, n)
        if s is not None:
            mark = d[q + 2 + 2 * n + 2]
            X, Y, Z = struct.unpack_from('<HHH', d, i + 2)
            recs.append((i, X, Y, Z, mark, s))
    i += 2
runs = collections.Counter()
cur = 0
for r in recs:
    if r[4] == 3:
        cur += 1
    else:
        if cur:
            runs[cur] += 1
        cur = 0
print('03-run-length', sorted(runs.items())[:15], 'total 03', sum((runs[k] * k for k in runs)))
nl3 = sum((1 for r in recs if r[4] == 3 and r[5].endswith('\n')))
nl0 = sum((1 for r in recs if r[4] != 3 and r[5].endswith('\n')))
print('03 ends with \\n', nl3, '/', sum((1 for r in recs if r[4] == 3)))
print('0b ends with \\n', nl0, '/', sum((1 for r in recs if r[4] != 3)))
print('X sorted?', all((recs[i][1] <= recs[i + 1][1] for i in range(len(recs) - 1))))
ys = [r[2] for r in recs]
print('Y range', min(ys), max(ys), 'unique', len(set(ys)))
print('Y dups', len(ys) - len(set(ys)))
idx = [k for k, r in enumerate(recs) if r[4] == 3]
print('sample windows:')
for k in idx[:6]:
    for j in range(max(0, k - 1), min(len(recs), k + 3)):
        r = recs[j]
        print('   ', hex(r[0]), 'X=%d Y=%d Z=%d %02x' % (r[1], r[2], r[3], r[4]), repr(r[5][:60]))
    print('   ---')
