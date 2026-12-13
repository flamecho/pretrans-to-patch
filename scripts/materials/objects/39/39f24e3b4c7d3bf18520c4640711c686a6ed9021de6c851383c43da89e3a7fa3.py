raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, json, math, string
LEAD = lambda c: 129 <= c <= 159 or 224 <= c <= 252

def sjis(a, b):
    if not LEAD(a):
        return None
    if not (64 <= b <= 252 and b != 127):
        return None
    try:
        return bytes([a, b]).decode('cp932')
    except:
        return None
d = open('out1/event.enc', 'rb').read()
cnt = struct.unpack('<I', d[0:4])[0]
E = []
for i in range(cnt):
    o = 16 + i * 12
    a, b, c = struct.unpack('<III', d[o:o + 12])
    E.append(d[c:c + (a & 2147483647)])
ALL = b''.join(E)
lm = json.load(open('lm3.json', encoding='utf-8'))
TRI = dict(lm['tri'])
BI = dict(lm['bi'])

def score(s):
    if len(s) < 3:
        return None
    t = 0.0
    for i in range(len(s) - 2):
        t += math.log((TRI.get(s[i:i + 3], 0) + 0.1) / (BI.get(s[i:i + 2], 0) + 1.0))
    return t / (len(s) - 2)

def build(kana):
    i = 0
    cur = []
    segs = []
    n = len(ALL)
    while i < n - 1:
        ch = sjis(ALL[i], ALL[i + 1])
        if ch:
            cur.append(ch)
            i += 2
            continue
        if ALL[i] in kana:
            try:
                cur.append(bytes([130, ALL[i]]).decode('cp932'))
                i += 1
                continue
            except:
                pass
        if cur:
            segs.append(''.join(cur))
            cur = []
        i += 1
    return [s for s in segs if len(s) >= 2]
FULL = set(range(160, 224))
CD = set((b for b in range(160, 224) if b & 15 in (12, 13)))
C = set((b for b in range(160, 224) if b & 15 == 12))
for nm, kana in [('A0-DF 全', FULL), ('去 ?C?D', FULL - CD), ('去 ?C', FULL - C)]:
    segs = build(kana)
    long = [s for s in segs if len(s) >= 8]
    sc = [score(s) for s in long[:6000]]
    sc = [x for x in sc if x is not None]
    print('%-9s segs=%6d >=8字=%5d  平均LM=%.4f' % (nm, len(segs), len(long), sum(sc) / max(1, len(sc))))
print()
segs = build(FULL - CD)
segs.sort(key=lambda s: -len(s))
print('=== 去?C?D 后最长 40 段 ===')
for s in segs[:40]:
    print('  ', s)
