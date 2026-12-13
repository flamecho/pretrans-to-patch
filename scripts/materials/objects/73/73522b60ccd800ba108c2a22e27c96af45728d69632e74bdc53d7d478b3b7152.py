"""诊断: event.enc 里 clean run 的字符分布 —— 长串(高置信真文本) vs 短串"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract_final2 as E
LEAD = E.LEAD

def scan(d):
    """返回 [(start,end,text)] 贪心 greed 扫描的 clean run"""
    n = len(d)
    i = 0
    out = []
    while i < n - 1:
        a, b = (d[i], d[i + 1])
        ok = False
        if LEAD(a) and 64 <= b <= 252 and (b != 127):
            try:
                c = bytes([a, b]).decode('cp932')
                ok = bool(c)
            except Exception:
                ok = False
        if ok:
            j = i
            s = []
            while j < n - 1:
                a, b = (d[j], d[j + 1])
                bad = True
                if LEAD(a) and 64 <= b <= 252 and (b != 127):
                    try:
                        c = bytes([a, b]).decode('cp932')
                        bad = not c
                    except Exception:
                        bad = True
                if bad:
                    break
                s.append(c)
                j += 2
            out.append((i, j, ''.join(s)))
            i = j if j > i else i + 1
        else:
            i += 1
    return out
if __name__ == '__main__':
    for base in ('out1',):
        ents = E.entries(base)
        longc = collections.Counter()
        shortc = collections.Counter()
        for d in ents:
            for st, en, t in scan(d):
                if len(t) >= 8:
                    longc.update(t)
                elif len(t) == 2:
                    shortc.update(t)
        tot_l = sum(longc.values())
        tot_s = sum(shortc.values())
        print('长串(=8字) 字符数 %d, 不同字 %d' % (tot_l, len(longc)))
        print('短串(=2字) 字符数 %d, 不同字 %d' % (tot_s, len(shortc)))
        print()
        print('--- 长串高频 40 ---')
        print(''.join((c for c, _ in longc.most_common(40))))
        print('--- 短串高频 40 ---')
        print(''.join((c for c, _ in shortc.most_common(40))))
        print()
        onlyshort = [c for c in shortc if c not in longc]
        print('短串独有字 %d 个 (占短串字符 %.1f%%)' % (len(onlyshort), 100.0 * sum((shortc[c] for c in onlyshort)) / tot_s))
        print('样例:', ''.join(onlyshort[:60]))
        print()
        for N in (500, 1000, 1500, 2000, 2500, 3000, 3500, 4000):
            top = set((c for c, _ in longc.most_common(N)))
            cov = sum((longc[c] for c in top))
            print('  长串 top%-5d 覆盖 %.2f%%' % (N, 100.0 * cov / tot_l))
