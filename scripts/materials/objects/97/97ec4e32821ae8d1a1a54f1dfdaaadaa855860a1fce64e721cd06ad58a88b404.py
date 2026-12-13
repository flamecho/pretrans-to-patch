"""从游戏自身的明文 SJIS 文本构建日语 bigram/unigram 频率表"""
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
    return 129 <= c <= 159 or 224 <= c <= 252

def istrail(c):
    return 64 <= c <= 126 or 128 <= c <= 252
uni = collections.Counter()
bi = collections.Counter()
for o, sz in ents:
    d = blob[o:o + sz]
    i = 0
    n = len(d)
    run = []
    while i < n:
        c = d[i]
        if islead(c) and i + 1 < n and istrail(d[i + 1]):
            try:
                ch = d[i:i + 2].decode('cp932')
                if ch and ord(ch[0]) < 65536:
                    run.append(ch)
                    i += 2
                    continue
            except:
                pass
        if len(run) >= 2:
            for k in range(len(run) - 1):
                bi[run[k] + run[k + 1]] += 1
            for ch in run:
                uni[ch] += 1
        run = []
        i += 1
    if len(run) >= 2:
        for k in range(len(run) - 1):
            bi[run[k] + run[k + 1]] += 1
        for ch in run:
            uni[ch] += 1
print('uni', len(uni), 'bi', len(bi))
json.dump({'uni': uni.most_common(3000), 'bi': bi.most_common(60000)}, open('lm.json', 'w'), ensure_ascii=False)
print('top uni:', uni.most_common(30))
print('top bi:', bi.most_common(20))
