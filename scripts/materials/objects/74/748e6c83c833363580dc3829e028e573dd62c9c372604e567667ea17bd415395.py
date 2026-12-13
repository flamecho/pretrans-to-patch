raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, json, math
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
        return 0.0
    t = 0.0
    for i in range(len(s) - 2):
        t += math.log((TRI.get(s[i:i + 3], 0) + 0.1) / (BI.get(s[i:i + 2], 0) + 1.0))
    return t / (len(s) - 2)

def build(kanarange, fb=False):
    i = 0
    cur = []
    segs = []
    n = len(ALL)
    while i < n - 1:
        a = ALL[i]
        b = ALL[i + 1]
        ch = sjis(a, b)
        if ch:
            cur.append(ch)
            i += 2
            continue
        k = None
        if a in kanarange:
            try:
                k = bytes([130, a]).decode('cp932')
            except:
                k = None
        elif fb and (not LEAD(a)) and (159 <= a <= 241):
            try:
                k = bytes([130, a]).decode('cp932')
            except:
                k = None
        if k:
            cur.append(k)
            i += 1
            continue
        if cur:
            segs.append(''.join(cur))
            cur = []
        i += 1
    if cur:
        segs.append(''.join(cur))
    return [s for s in segs if len(s) >= 2]
for nm, kr, fb in [('none', set(), False), ('A1-DF', set(range(161, 224)), False), ('A0-DF', set(range(160, 224)), False), ('9F-DF', set(range(159, 224)), False), ('A0-DF+fb', set(range(160, 224)), True), ('9F-F1', set(range(159, 242)), False)]:
    segs = build(kr, fb)
    long = [s for s in segs if len(s) >= 10]
    sc = [score(s) for s in long[:5000]]
    print('%-10s segs=%6d  >=10字=%5d  平均LM(长段)=%.3f' % (nm, len(segs), len(long), sum(sc) / max(1, len(sc))))
print()
segs = build(set(range(160, 224)), True)
segs.sort(key=lambda s: -len(s))
print('=== A0-DF+fb 最长 45 段 ===')
for s in segs[:45]:
    print('  ', s)
