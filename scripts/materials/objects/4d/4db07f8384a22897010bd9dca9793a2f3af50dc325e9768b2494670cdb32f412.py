"""扫描所有 gap, 统计 ASCII 可打印字符占比, 找出 ASCII 形式的指令/文本。"""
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

def asc(b):
    return 32 <= b <= 126
bygap = collections.defaultdict(list)
for kk, C, sz in ents:
    d = blob[C:C + sz]
    R = runs(d)
    for a in range(len(R) - 1):
        g = d[R[a][1]:R[a + 1][0]]
        if len(g) >= 2:
            bygap[g.hex()].append((R[a][2][-12:], R[a + 1][2][:12]))
rows = []
for gx, exs in bygap.items():
    g = bytes.fromhex(gx)
    r = sum((1 for b in g if asc(b))) / len(g)
    if r >= 0.6 and len(g) >= 2:
        rows.append((r, len(exs), gx, exs))
rows.sort(key=lambda x: (-x[1], -x[0]))
print('ASCII 主导且重复的 gap:', len(rows))
for r, cnt, gx, exs in rows[:50]:
    g = bytes.fromhex(gx)
    txt = ''.join((chr(b) if asc(b) else '·' for b in g))
    print('  %-22s x%-4d ascii=%s   e.g. %s[?]%s' % (txt, cnt, g.hex(), exs[0][0], exs[0][1]))
