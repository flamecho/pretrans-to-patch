"""1) dump TextData.bin / TextDataEx.bin 的实际文本
   2) 用 event.enc 长串(>=10字)建 bigram LM, 给不同白名单配置的输出打分, 选最优
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys, os, collections, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract_v14 as V
import v15

def dump_textdata(base, fn):
    d = open(os.path.join(base, fn), 'rb').read()
    n = struct.unpack('<I', d[:4])[0]
    rec = 16
    data0 = None
    offs = []
    for i in range(n):
        o = 4 + i * rec
        v = struct.unpack('<4I', d[o:o + 16])
        offs.append(v[3])
    data0 = offs[0]
    print('=== %s  count=%d  data0=0x%x ===' % (fn, n, data0))
    txt = d[data0:]
    runs = V.clean_runs(txt, 1) if False else None
    segs = txt.split(b'\x00')
    got = 0
    for s in segs:
        for st, en, t in V.clean_runs(s, 1):
            if len(t) >= 2:
                print('   ', t)
                got += 1
                if got >= 40:
                    return
    print('   (无)')

def build_lm(ents, minlong=10):
    uni = collections.Counter()
    bi = collections.Counter()
    for e in ents:
        for st, en, t in V.clean_runs(e, minlong):
            for i, ch in enumerate(t):
                uni[ch] += 1
                if i >= 1:
                    bi[t[i - 1] + ch] += 1
    return (uni, bi)

def score(lines, bi):
    """平均 bigram 命中率"""
    n = 0
    h = 0
    for t in lines:
        for i in range(1, len(t)):
            n += 1
            if t[i - 1] + t[i] in bi:
                h += 1
    return h / max(1, n)
if __name__ == '__main__':
    base = 'out1'
    dump_textdata(base, 'text/TextData.bin')
    dump_textdata(base, 'text/TextDataEx.bin')
    print()
    ents = V.entries(base)
    uni, bi = build_lm(ents, 10)
    print('LM: uni %d, bi %d' % (len(uni), len(bi)))
    for minlong, minfreq, mg in ((8, 1, 40), (8, 2, 40), (6, 2, 40), (10, 1, 40), (8, 1, 20), (8, 1, 80)):
        L = v15.run(base, mg, minlong, minfreq, True, quiet=True)
        print('  minlong=%d minfreq=%d maxgap=%-3d -> %6d 行 %7d 字  LM=%.4f' % (minlong, minfreq, mg, len(L), sum((len(x) for x in L)), score(L, bi)))
