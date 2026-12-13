"""
v18 —— 白名单只从"独立干净文件"取, 杜绝 event.enc 自身噪声回流
  干净文件 = tutorial.dat / TextData / table.enc / book.dat / defNpc.dat ...
  这些文件是同一引擎、同一编码, 且不含 event.enc 那种密集指令, 是可信语料。
  另加: event.enc 长串(>=10)中**出现>=3次**的字 (低频=可疑, 剔除)
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os, collections, io, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract_v14 as V
LEAD = V.LEAD

def dec2(d, i):
    return V.dec2(d, i)

def clean_file_texts(base, minlen=2):
    out = []
    for fn in V.CLEAN_FILES:
        p = os.path.join(base, fn)
        if not os.path.exists(p):
            continue
        d = open(p, 'rb').read()
        for st, en, t in V.clean_runs(d, minlen):
            out.append(t)
    return out

def build_wl(base, ents, longmin=10, longfreq=3):
    wl = collections.Counter()
    for t in clean_file_texts(base, 2):
        wl.update(t)
    c = collections.Counter()
    for e in ents:
        for st, en, t in V.clean_runs(e, longmin):
            c.update(t)
    for ch, n in c.items():
        if n >= longfreq:
            wl[ch] += n
    return (wl, c)

def build_lm(base, ents, longmin=12):
    bi = collections.Counter()
    uni = collections.Counter()

    def add(t):
        for i, ch in enumerate(t):
            uni[ch] += 1
            if i >= 1:
                bi[t[i - 1] + ch] += 1
    for t in clean_file_texts(base, 2):
        add(t)
    for e in ents:
        for st, en, t in V.clean_runs(e, longmin):
            add(t)
    return (uni, bi)

def runs_of(d, wl):
    out = []
    n = len(d)
    i = 0
    while i < n - 1:
        c = dec2(d, i)
        if c and c in wl:
            j = i
            s = []
            while j < n - 1:
                c2 = dec2(d, j)
                if not c2 or c2 not in wl:
                    break
                s.append(c2)
                j += 2
            if s:
                out.append((i, j, ''.join(s)))
            i = j if j > i else i + 1
        else:
            i += 1
    return out

def split_lines(d, runs, maxgap):
    lines = []
    cur = ''
    prev = None
    for st, en, t in runs:
        brk = False
        if prev is not None:
            if b'\x00\x00' in d[prev:st]:
                brk = True
            if st - prev >= maxgap:
                brk = True
        if brk and cur:
            lines.append(cur)
            cur = ''
        cur += t
        prev = en
    if cur:
        lines.append(cur)
    return lines

def hitrate(t, bi):
    n = 0
    h = 0
    for i in range(1, len(t)):
        n += 1
        if t[i - 1] + t[i] in bi:
            h += 1
    return 1.0 if n == 0 else h / n

def extract(base, maxgap=6, longmin=10, longfreq=3, lth=0.0, lmax=8, verbose=True):
    ents = V.entries(base)
    wl, c = build_wl(base, ents, longmin, longfreq)
    uni, bi = build_lm(base, ents)
    lines = []
    dropped = 0
    for e in ents:
        for t in split_lines(e, runs_of(e, wl), maxgap):
            t = t.strip()
            if len(t) < 2:
                continue
            if not any((12352 <= ord(x) <= 12543 or 19968 <= ord(x) <= 40959 for x in t)):
                continue
            if lth > 0 and len(t) <= lmax and (hitrate(t, bi) < lth):
                dropped += 1
                continue
            lines.append(t)
    if verbose:
        print('  wl=%d LMbi=%d | maxgap=%d longmin=%d longfreq=%d lth=%.2f -> %d 行 %d 字 (丢%d)' % (len(wl), len(bi), maxgap, longmin, longfreq, lth, len(lines), sum((len(x) for x in lines)), dropped))
    return lines

def main(base, outpath, maxgap=6, longmin=10, longfreq=3, lth=0.0):
    L = extract(base, maxgap, longmin, longfreq, lth)
    with io.open(outpath, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(L) + '\n')
    return L
if __name__ == '__main__':
    X = extract('out1', 6, 10, 3, 0.0)
    import random
    random.seed(5)
    for i in random.sample(range(len(X)), 35):
        print('   |', X[i])
