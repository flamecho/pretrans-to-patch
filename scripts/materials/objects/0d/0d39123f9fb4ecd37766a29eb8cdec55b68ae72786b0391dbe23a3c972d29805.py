"""最终提取 v4: beam 搜索填 gap (宽6, 0-3 字), 缓存。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections, json, math, sys

def islead(c):
    return 129 <= c <= 159 or 224 <= c <= 252

def istrail(c):
    return 64 <= c <= 126 or 128 <= c <= 252
L = json.load(open('lm3.json'))
UNI = dict(L['uni'])
BI = dict(L['bi'])
TRI = dict(L['tri'])
CAND = [c for c, _ in sorted(UNI.items(), key=lambda x: -x[1])[:150]]
CAND = [c for c in CAND if 12353 <= ord(c) <= 12439 or c in '、。「」？！ー…をはがにでとしゃゅょっ']
CAND = list(dict.fromkeys(CAND))
NEG = -1e+18

def sc(lb, s, rb):
    txt = lb + s + rb
    base = len(lb)
    v = 0.0
    for i in range(max(1, base - 1), min(len(txt), base + len(s) + 1)):
        v += math.log(BI.get(txt[i - 1] + txt[i], 0) + 1e-09)
        if i >= 2:
            v += math.log(TRI.get(txt[i - 2:i + 1], 0) + 1e-09) * 1.2
    return v / max(1, len(s))

def tokenize(d):
    i = 0
    seq = []
    while i < len(d):
        c = d[i]
        if c == 0:
            seq.append((2, None))
            i += 1
            continue
        if islead(c) and i + 1 < len(d) and istrail(d[i + 1]):
            t = d[i + 1]
            if c == 130 and 64 <= t <= 145:
                try:
                    seq.append((1, bytes([130, t + 96]).decode('cp932')))
                    i += 2
                    continue
                except:
                    pass
            try:
                seq.append((1, d[i:i + 2].decode('cp932')))
                i += 2
                continue
            except:
                pass
        seq.append((0, c))
        i += 1
    return seq

def segments(seq):
    segs = []
    cur = []
    for k, v in seq:
        if k == 2:
            if cur:
                segs.append(cur)
                cur = []
        else:
            cur.append((k, v))
    if cur:
        segs.append(cur)
    return segs

def fill(lb, rb, maxn=3, bw=6):
    lb = lb[-4:]
    rb = rb[:4]
    best = ('', sc(lb, '', rb))
    beam = [('', 0.0)]
    for step in range(maxn):
        nb = []
        for pre, pv in beam:
            for ch in CAND:
                s = pre + ch
                v = sc(lb, s, rb)
                nb.append((s, v))
        nb.sort(key=lambda x: -x[1])
        beam = nb[:bw]
        if beam and beam[0][1] > best[1]:
            best = (beam[0][0], beam[0][1])
    return best[0]

def render(seq):
    out = []
    for seg in segments(seq):
        parts = []
        i = 0
        while i < len(seg):
            k, v = seg[i]
            if k == 1:
                parts.append(v)
                i += 1
                continue
            j = i
            while j < len(seg) and seg[j][0] == 0:
                j += 1
            L_ = []
            p = i - 1
            while p >= 0 and seg[p][0] == 1 and (len(L_) < 6):
                L_.append(seg[p][1])
                p -= 1
            R_ = []
            p = j
            while p < len(seg) and seg[p][0] == 1 and (len(R_) < 6):
                R_.append(seg[p][1])
                p += 1
            parts.append(fill(''.join(reversed(L_)), ''.join(R_)))
            i = j
        t = ''.join(parts).strip()
        if t:
            out.append(t)
    return out

def load(path):
    blob = open(path, 'rb').read()
    n = struct.unpack('<I', blob[:4])[0]
    ents = []
    for k in range(n):
        A, B, C = struct.unpack('<3I', blob[16 + 12 * k:28 + 12 * k])
        sz = A & 2147483647
        if C and 40 <= sz <= len(blob):
            ents.append((k, C, sz))
    return (blob, ents)
if __name__ == '__main__':
    blob, ents = load('out1/event.enc')
    for k, C, sz in ents[:3]:
        for t in render(tokenize(blob[C:C + sz]))[:12]:
            print('  ', t)
        print('---')
