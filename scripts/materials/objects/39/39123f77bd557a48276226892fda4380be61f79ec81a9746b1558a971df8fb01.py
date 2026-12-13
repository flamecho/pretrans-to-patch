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
samples = []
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
                pre = ''.join((t[1] for t in toks[max(0, i - 3):i] if t[0] == 1))
                post = ''.join((t[1] for t in toks[j:j + 3] if t[0] == 1))
                samples.append((pre, d[toks[i][2]:toks[j - 1][3]], post))
            i = j
        else:
            i += 1
SEED = {197: 'ま', 15: 'せ', 65: 'ん', 148: '、', 16: 'あ', 6: 'り', 170: 'が'}
for byte, ch in SEED.items():
    print('=== byte %02x -> %s ===' % (byte, ch))
    shown = 0
    for pre, g, post in samples:
        if len(g) == 1 and g[0] == byte:
            print('   ...%s [%s] %s...' % (pre, ch, post))
            shown += 1
            if shown >= 6:
                break
