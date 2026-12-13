raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections
blob = open('out1/event.enc', 'rb').read()
LEAD = lambda c: 129 <= c <= 159 or 224 <= c <= 252
TRAIL = lambda c: 64 <= c <= 126 or 128 <= c <= 252
KO = {2, 6, 9, 10, 14}

def de(d):
    out = []
    i = 0
    n = len(d)
    while i < n:
        c = d[i]
        if i + 1 < n and LEAD(c):
            t = d[i + 1]
            if TRAIL(t):
                if c == 130 and 64 <= t <= 145:
                    try:
                        out.append((1, bytes([130, t + 96]).decode('cp932'), i, i + 2))
                        i += 2
                        continue
                    except:
                        pass
                try:
                    out.append((1, d[i:i + 2].decode('cp932'), i, i + 2))
                    i += 2
                    continue
                except:
                    pass
        if c in KO and i + 1 < n and (161 <= d[i + 1] <= 223):
            try:
                out.append((1, bytes([130, d[i + 1]]).decode('cp932'), i, i + 2))
                i += 2
                continue
            except:
                pass
        out.append((0, None, i, i + 1))
        i += 1
    return out
cnt = struct.unpack('<I', blob[:4])[0]
ents = []
for k in range(cnt):
    off = 16 + k * 12
    if off + 12 > len(blob):
        break
    sz, s2, o = struct.unpack('<III', blob[off:off + 12])
    sz &= 2147483647
    if sz >= 40:
        ents.append((o, sz))
gaps = []
for o, sz in ents:
    d = blob[o:o + sz]
    toks = de(d)
    i = 0
    while i < len(toks):
        if toks[i][0] == 0:
            j = i
            while j < len(toks) and toks[j][0] == 0:
                j += 1
            if i > 0 and j < len(toks) and (toks[i - 1][0] == 1) and (toks[j][0] == 1):
                gaps.append(d[toks[i][2]:toks[j - 1][3]])
            i = j
        else:
            i += 1
leadpos = [0, 0]
totpos = [0, 0]
for g in gaps:
    for k, b in enumerate(g):
        totpos[k % 2] += 1
        if LEAD(b):
            leadpos[k % 2] += 1
print('LEAD byte rate at even pos: %.3f (%d/%d)' % (leadpos[0] / max(1, totpos[0]), leadpos[0], totpos[0]))
print('LEAD byte rate at odd  pos: %.3f (%d/%d)' % (leadpos[1] / max(1, totpos[1]), leadpos[1], totpos[1]))
odd = sum((1 for g in gaps if len(g) % 2))
print('odd-len gaps %d / %d' % (odd, len(gaps)))
hank = sum((1 for g in gaps for b in g if 161 <= b <= 223))
tot = sum((len(g) for g in gaps))
print('0xA1-0xDF rate %.3f' % (hank / tot))
pair = collections.Counter()
for g in gaps:
    for k in range(len(g) - 1):
        pair[g[k:k + 2].hex()] += 1
print('top pairs:', pair.most_common(20))
