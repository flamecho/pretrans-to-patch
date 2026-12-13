"""构建富语料 LM: 从 table.enc / TextData / book.dat / termItem / defNpc 等的 SJIS 文本。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections, json, os

def islead(c):
    return 129 <= c <= 159 or 224 <= c <= 252

def istrail(c):
    return 64 <= c <= 126 or 128 <= c <= 252

def sjis_runs(d, minlen=2):
    out = []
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
            if len(t) >= minlen:
                out.append(t)
            i = max(j, i + 1)
        else:
            i += 1
    return out
texts = []
for root in ('out1', 'out2'):
    for dp, dn, fn in os.walk(root):
        for f in fn:
            if not f.lower().endswith(('.enc', '.dat', '.bin', '.txt', '.l')):
                continue
            p = os.path.join(dp, f)
            try:
                d = open(p, 'rb').read()
            except:
                continue
            if len(d) > 40000000:
                continue
            texts += sjis_runs(d)
print('语料串:', len(texts), ' 总字:', sum((len(t) for t in texts)))
uni = collections.Counter()
bi = collections.Counter()
tri = collections.Counter()
for t in texts:
    for i, ch in enumerate(t):
        uni[ch] += 1
        if i >= 1:
            bi[t[i - 1] + ch] += 1
        if i >= 2:
            tri[t[i - 2:i] + ch] += 1
print('uni=%d bi=%d tri=%d' % (len(uni), len(bi), len(tri)))
json.dump({'uni': uni.most_common(8000), 'bi': bi.most_common(300000), 'tri': tri.most_common(400000)}, open('lm3.json', 'w'), ensure_ascii=False)
print('saved lm3.json')
