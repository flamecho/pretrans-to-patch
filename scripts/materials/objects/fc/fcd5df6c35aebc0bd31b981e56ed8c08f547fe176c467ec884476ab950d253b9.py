"""求解 gap 1 字节码表: 收集 [SJIS前缀]+[gap]+[SJIS后缀] 样本,
用「同字节同字」+ 日语词频做约束求解.
初始种子: c5=ま 0f=せ 41=ん 94=、 10=あ 06=り aa=が"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys, collections, json
LEAD = lambda c: 129 <= c <= 159 or 224 <= c <= 252
TRAIL = lambda c: 64 <= c <= 126 or 128 <= c <= 252
KANA_OPS = {2, 6, 9, 10, 14}

def decode_events(data):
    out = []
    i = 0
    n = len(data)
    while i < n:
        c = data[i]
        if i + 1 < n and LEAD(c):
            t = data[i + 1]
            if TRAIL(t):
                if c == 130 and 64 <= t <= 145:
                    try:
                        out.append((1, bytes([130, t + 96]).decode('cp932'), i, i + 2))
                        i += 2
                        continue
                    except Exception:
                        pass
                try:
                    out.append((1, data[i:i + 2].decode('cp932'), i, i + 2))
                    i += 2
                    continue
                except Exception:
                    pass
        if c in KANA_OPS and i + 1 < n and (161 <= data[i + 1] <= 223):
            try:
                out.append((1, bytes([130, data[i + 1]]).decode('cp932'), i, i + 2))
                i += 2
                continue
            except Exception:
                pass
        out.append((0, None, i, i + 1))
        i += 1
    return out

def load_entries(blob):
    cnt = struct.unpack('<I', blob[0:4])[0]
    ents = []
    for k in range(cnt):
        off = 16 + k * 12
        if off + 12 > len(blob):
            break
        sz, sz2, o = struct.unpack('<III', blob[off:off + 12])
        sz &= 2147483647
        if sz < 40:
            continue
        ents.append((o, sz, sz2))
    return ents
blob = open(sys.argv[1], 'rb').read()
ents = load_entries(blob)
SEED = {197: 'ま', 15: 'せ', 65: 'ん', 148: '、', 16: 'あ', 6: 'り', 170: 'が'}
pairs = collections.Counter()
gapchar_votes = collections.defaultdict(collections.Counter)
samples = []
for o, sz, sz2 in ents:
    data = blob[o:o + sz]
    toks = decode_events(data)
    i = 0
    while i < len(toks):
        if toks[i][0] == 0:
            j = i
            while j < len(toks) and toks[j][0] == 0:
                j += 1
            if i > 0 and j < len(toks) and (toks[i - 1][0] == 1) and (toks[j][0] == 1):
                blk = data[toks[i][2]:toks[j - 1][3]]
                pre = toks[i - 1][1]
                post = toks[j][1]
                samples.append((pre, blk, post))
            i = j
        else:
            i += 1
print('samples', len(samples))
ctx = collections.Counter()
for pre, blk, post in samples:
    if 197 in blk:
        k = blk.index(197)
        ctx[pre + '[' + blk.hex() + '] ' + post] += 1
for s, c in ctx.most_common(25):
    print(c, s)
