raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections
SRC = '_w_W3_yamiiro/romfs/SCRIPT.PAK'
d = open(SRC, 'rb').read()
N = len(d)

def rd(ts, n):
    if d[ts + 2 * n:ts + 2 * n + 2] != b'\x00\x00':
        return None
    try:
        s = d[ts:ts + 2 * n].decode('utf-16le')
    except Exception:
        return None
    if '\x00' in s or '�' in s:
        return None
    if any((ord(c) < 32 and c != '\n' for c in s)):
        return None
    return s
i = 0
bad = []
while True:
    i = d.find(b'$\x03', i)
    if i < 0:
        break
    q = i + 8
    n = struct.unpack_from('<H', d, q)[0]
    ok = False
    if 1 <= n <= 900 and q + 2 + 2 * n + 2 <= N:
        ok = rd(q + 2, n) is not None
    if not ok:
        bad.append((i, n, d[i:i + 24].hex(' ')))
    i += 2
print('bad', len(bad))
for b in bad[:8]:
    print(hex(b[0]), b[1], b[2])
print('--- choose op 61 6d ---')
q = 0
cnt = 0
samples = []
while True:
    q = d.find(b'am', q)
    if q < 0:
        break
    n = struct.unpack_from('<H', d, q + 8)[0]
    if 1 <= n <= 900 and q + 10 + 2 * n + 2 <= N:
        s = rd(q + 10, n)
        if s and ('$d' in s or n < 200):
            cnt += 1
            if len(samples) < 6:
                samples.append((q, s[:80]))
    q += 2
print('candidate am', cnt)
for s in samples:
    print(hex(s[0]), repr(s[1]))
print('--- all op candidates with utf16 payload ---')
hits = collections.Counter()
for p in range(2536, N - 16):
    n = struct.unpack_from('<H', d, p + 2)[0]
    if not 3 <= n <= 400:
        continue
    if p + 4 + 2 * n + 2 > N:
        continue
    s = rd(p + 4, n)
    if not s:
        continue
    jp = sum((1 for c in s if '\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿'))
    if jp >= max(2, len(s) // 3):
        hits[d[p:p + 2].hex(' ')] += 1
print(hits.most_common(15))
