"""用所有明文文件 (book.dat/termItem.dat/npc_album.dat/TextData.bin/event.enc明文) 构建 LM"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections, json, glob, os

def sjis_runs(d, minrun=2):
    """抽取所有连续合法 SJIS 文本 run"""
    i = 0
    n = len(d)
    run = []

    def islead(c):
        return 129 <= c <= 159 or 224 <= c <= 252

    def istrail(c):
        return 64 <= c <= 126 or 128 <= c <= 252
    out = []
    while i < n:
        c = d[i]
        if islead(c) and i + 1 < n and istrail(d[i + 1]):
            try:
                ch = d[i:i + 2].decode('cp932')
                run.append(ch)
                i += 2
                continue
            except:
                pass
        if c in (10, 13, 0):
            if len(run) >= minrun:
                out.append(''.join(run))
            run = []
            i += 1
            continue
        if len(run) >= minrun:
            out.append(''.join(run))
        run = []
        i += 1
    if len(run) >= minrun:
        out.append(''.join(run))
    return out
files = ['out1/book.dat', 'out1/termItem.dat', 'out1/npc_album.dat', 'out1/text/TextData.bin', 'out1/text/TextDataEx.bin', 'out1/event.enc', 'out2/event.enc', 'out1/table.enc', 'out1/effect.enc']
uni = collections.Counter()
bi = collections.Counter()
tri = collections.Counter()
allruns = []
for f in files:
    if not os.path.exists(f):
        continue
    d = open(f, 'rb').read()
    runs = sjis_runs(d)
    allruns += runs
    for r in runs:
        for ch in r:
            if ch not in '\x00':
                uni[ch] += 1
        for k in range(len(r) - 1):
            bi[r[k:k + 2]] += 1
        for k in range(len(r) - 2):
            tri[r[k:k + 3]] += 1
print('runs', len(allruns), 'uni', len(uni), 'bi', len(bi), 'tri', len(tri))
json.dump({'uni': uni.most_common(6000), 'bi': bi.most_common(300000), 'tri': tri.most_common(200000)}, open('lm2.json', 'w'), ensure_ascii=False)
print('top uni:', uni.most_common(20))
print('total chars', sum(uni.values()))
