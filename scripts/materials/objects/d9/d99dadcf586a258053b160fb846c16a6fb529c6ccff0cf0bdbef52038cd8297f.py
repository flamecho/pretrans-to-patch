"""收集 (gap -> 补齐文本) 的对照样本。
对每个 gap, 用 LM 推断其应填的 kana (1-3 字), 然后按 gap 首字节分组, 观察编码规律。
这里先输出: 所有 4 字节且以 22 开头的 gap + 上下文, 人工/自动推断。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections, json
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
samples = []
for kk, C, sz in ents:
    d = blob[C:C + sz]
    R = runs(d)
    for a in range(len(R) - 1):
        g = d[R[a][1]:R[a + 1][0]]
        lb = R[a][2][-6:]
        rb = R[a + 1][2][:6]
        samples.append((g, lb, rb, kk))
q = [(g, lb, rb) for g, lb, rb, kk in samples if len(g) == 4 and g[0] == 34 and (g[3] in (1, 2, 3, 4, 5, 6, 7))]
print('22 XXXX (4B) 样本数:', len(q))
seen = collections.Counter()
for g, lb, rb in q:
    seen[g.hex()] += 1
for gx, c in seen.most_common(40):
    ex = [(lb, rb) for g, lb, rb in q if g.hex() == gx][:3]
    print('  %s x%-4d  %s' % (gx, c, ' | '.join(('%s[?]%s' % (a, b) for a, b in ex[:2]))))
