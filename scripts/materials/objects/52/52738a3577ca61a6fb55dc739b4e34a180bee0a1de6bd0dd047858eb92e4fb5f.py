"""用 7 个确认种子码解码全文, 看可读性"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, json
SEED = {197: 'ま', 15: 'せ', 65: 'ん', 148: '、', 16: 'あ', 6: 'り', 170: 'が'}
code = {int(k): v for k, v in json.load(open('code3.json')).items()}
blob = open('out1/event.enc', 'rb').read()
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
    return 129 <= c <= 159 or 224 <= c <= 252

def istrail(c):
    return 64 <= c <= 126 or 128 <= c <= 252
lines = []
for ei, (o, sz) in enumerate(ents[:3]):
    d = blob[o:o + sz]
    i = 0
    n = len(d)
    cur = ''
    while i < n:
        c = d[i]
        if islead(c) and i + 1 < n and istrail(d[i + 1]):
            try:
                cur += d[i:i + 2].decode('cp932')
                i += 2
                continue
            except:
                pass
        if 0 in (c,) or (i + 1 < n and c == 0 and (d[i + 1] == 0)):
            if cur.strip():
                lines.append(cur)
            cur = ''
            i += 1
            continue
        if c in SEED:
            cur += SEED[c]
            i += 1
            continue
        v = code.get(c)
        if v and v not in 'ぢゑぷぺ':
            cur += '·'
            i += 1
            continue
        i += 1
    for L in lines[:60]:
        if len(L) > 3:
            print(L)
    lines = []
    break
