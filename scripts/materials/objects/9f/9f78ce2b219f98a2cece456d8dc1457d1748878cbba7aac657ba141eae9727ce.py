"""间隙长度分布 — 判断"内联码"长度。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections
blob = open('out1/event.enc', 'rb').read()
n = struct.unpack('<I', blob[:4])[0]
ents = []
for k in range(n):
    A, B, C = struct.unpack('<3I', blob[16 + 12 * k:28 + 12 * k])
    sz = A & 2147483647
    if C and 40 <= sz <= len(blob):
        ents.append((k, C, sz))

def islead(c):
    return 129 <= c <= 159 or 224 <= c <= 252

def istrail(c):
    return 64 <= c <= 126 or 128 <= c <= 252

def isjp(ch):
    o = ord(ch)
    return 12353 <= o <= 12543 or 19968 <= o <= 40959 or 12289 <= o <= 12351 or (65281 <= o <= 65376) or (o == 8230) or (o == 12288)

def runs(d):
    res = []
    i = 0
    while i < len(d) - 1:
        if islead(d[i]) and istrail(d[i + 1]):
            j = i
            ch = []
            while j < len(d) - 1 and islead(d[j]) and istrail(d[j + 1]):
                try:
                    ch.append(d[j:j + 2].decode('cp932'))
                except:
                    break
                j += 2
            t = ''.join(ch)
            if len(t) >= 2 and sum((1 for x in t if isjp(x))) / len(t) >= 0.6:
                res.append((i, j, t))
            i = max(j, i + 1)
        else:
            i += 1
    return res
gl = collections.Counter()
short = []
for kk, C, sz in ents:
    d = blob[C:C + sz]
    R = runs(d)
    for a in range(len(R) - 1):
        g = d[R[a][1]:R[a + 1][0]]
        gl[len(g)] += 1
        if len(g) <= 4:
            short.append((g, R[a][2], R[a + 1][2]))
print('间隙长度分布:', sorted(gl.items())[:15])
tot = sum(gl.values())
print('1-3 字节间隙占比: %.1f%%' % (100 * sum((v for k, v in gl.items() if k <= 3)) / tot))
print()
print('=== 1-3 字节间隙 样例 (前文 [gap] 后文) ===')
for g, pre, post in short[:60]:
    print('  %-14s %s[·]%s' % (' '.join(('%02x' % b for b in g)), pre[-6:], post[:8]))
