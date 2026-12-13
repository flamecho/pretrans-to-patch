"""纯净 gap 收集: 只有 82xx/83xx/81xx/88-9Fxx/E0-FCxx 视为 SJIS 明文, 其余连续字节 = gap."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections, json, sys
blob = open(sys.argv[1], 'rb').read()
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

def islead(c):
    return 129 <= c <= 159 or 224 <= c <= 252 or 136 <= c <= 159

def istrail(c):
    return 64 <= c <= 126 or 128 <= c <= 252
pairs = []
for o, sz in ents:
    d = blob[o:o + sz]
    i = 0
    n = len(d)
    seg_pre = ''
    pregap = None
    while i < n:
        c = d[i]
        if islead(c) and i + 1 < n and istrail(d[i + 1]):
            try:
                ch = d[i:i + 2].decode('cp932')
                seg_pre += ch
                i += 2
                pregap = None
                continue
            except:
                pass
        if pregap is None:
            pregap = [i, i]
        pregap[1] = i + 1
        i += 1
        if i < n and islead(d[i]) and (i + 1 < n) and istrail(d[i + 1]):
            gap = d[pregap[0]:pregap[1]]
            post = ''
            j = i
            k = 0
            while j < n and k < 6:
                if islead(d[j]) and j + 1 < n and istrail(d[j + 1]):
                    try:
                        post += d[j:j + 2].decode('cp932')
                        j += 2
                        k += 1
                        continue
                    except:
                        pass
                break
            if seg_pre and post:
                pairs.append((seg_pre[-6:], gap, post))
            pregap = None
print('pairs', len(pairs))
json.dump([[p, g.hex(), q] for p, g, q in pairs], open('pairs.json', 'w'), ensure_ascii=False)
longs = [(p, g, q) for p, g, q in pairs if len(p) >= 3 and len(q) >= 2]
print('longs', len(longs))
for p, g, q in longs[:40]:
    print('%s [%s] %s' % (p, g.hex(), q))
