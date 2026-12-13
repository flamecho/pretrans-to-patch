"""v17 = v15 + LM 行级过滤; 最终调优
LM 由 event.enc 长串(>=10字, 高置信) + 独立干净文件 构建
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os, collections, io
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract_v14 as V
import v15

def build_lm(base, ents):
    uni = collections.Counter()
    bi = collections.Counter()
    for e in ents:
        for st, en, t in V.clean_runs(e, 10):
            for i, ch in enumerate(t):
                uni[ch] += 1
                if i >= 1:
                    bi[t[i - 1] + ch] += 1
    for fn in V.CLEAN_FILES:
        p = os.path.join(base, fn)
        if not os.path.exists(p):
            continue
        for st, en, t in V.clean_runs(open(p, 'rb').read(), 4):
            for i, ch in enumerate(t):
                uni[ch] += 1
                if i >= 1:
                    bi[t[i - 1] + ch] += 1
    return (uni, bi)

def hitrate(t, bi):
    n = 0
    h = 0
    for i in range(1, len(t)):
        n += 1
        if t[i - 1] + t[i] in bi:
            h += 1
    return 1.0 if n == 0 else h / n

def extract(base, maxgap=6, minlong=8, minfreq=1, lth=0.34, verbose=True):
    ents = V.entries(base)
    wl = v15.build_wl(base, ents, minlong)
    uni, bi = build_lm(base, ents)
    lines = []
    dropped = 0
    for e in ents:
        for t in v15.split_lines(e, v15.runs_of(e, wl, minfreq), maxgap, True):
            t = t.strip()
            if len(t) < 2:
                continue
            if not any((12352 <= ord(c) <= 12543 or 19968 <= ord(c) <= 40959 for c in t)):
                continue
            if len(t) <= 8 and hitrate(t, bi) < lth:
                dropped += 1
                continue
            lines.append(t)
    if verbose:
        print('  白名单 %d 字 / LM bi=%d | maxgap=%d minfreq=%d lth=%.2f -> %d 行 %d 字 (丢弃 %d)' % (len(wl), len(bi), maxgap, minfreq, lth, len(lines), sum((len(x) for x in lines)), dropped))
    return lines

def main(base, outpath, maxgap=6, minlong=8, minfreq=1, lth=0.34):
    L = extract(base, maxgap, minlong, minfreq, lth)
    with io.open(outpath, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(L) + '\n')
    return L
if __name__ == '__main__':
    base = sys.argv[1]
    outp = sys.argv[2]
    mg = int(sys.argv[3]) if len(sys.argv) > 3 else 6
    mf = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    lth = float(sys.argv[5]) if len(sys.argv) > 5 else 0.34
    L = main(base, outp, mg, 8, mf, lth)
    print('--- 抽样 ---')
    import random
    random.seed(5)
    for i in random.sample(range(len(L)), 30):
        print('   |', L[i])
