"""多假设并测:
   1) 覆盖率统计: entry 里"干净 cp932 串"占多少字节
   2) stride 扫描: 若字节流被交织, e[p::s] 的可读率应显著升高
   3) XOR 扫描: 单字节 XOR key
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os, collections, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract_final2 as E
LEAD = E.LEAD

def ok2(a, b):
    if not LEAD(a):
        return False
    if not (64 <= b <= 252 and b != 127):
        return False
    try:
        c = bytes([a, b]).decode('cp932')
        return bool(c)
    except Exception:
        return False

def coverage(e, sup):
    """贪心: 连续可解码为字库内字符的最大串长度之和"""
    n = len(e)
    i = 0
    txt = 0
    cur = 0
    maxrun = 0
    while i < n - 1:
        a, b = (e[i], e[i + 1])
        good = False
        if ok2(a, b):
            try:
                c = bytes([a, b]).decode('cp932')
            except Exception:
                c = None
            if c and c in sup:
                good = True
        if good:
            cur += 2
            txt += 2
            i += 2
            if cur > maxrun:
                maxrun = cur
        else:
            cur = 0
            i += 1
    return (txt, maxrun)

def stride_scan(e, sup, smax=64):
    best = []
    for s in range(1, smax + 1):
        for p in range(s):
            sub = e[p::s]
            t, mr = coverage(sub, sup)
            best.append((t / max(1, len(sub)), t, s, p, mr, len(sub)))
    best.sort(reverse=True)
    return best[:15]

def xor_scan(e, sup, sample=400000):
    d = e[:sample]
    res = []
    for k in range(256):
        t = 0
        i = 0
        n = len(d)
        while i < n - 1:
            a, b = (d[i] ^ k, d[i + 1] ^ k)
            if ok2(a, b):
                try:
                    c = bytes([a, b]).decode('cp932')
                except Exception:
                    c = None
                if c and c in sup:
                    t += 2
                    i += 2
                    continue
            i += 1
        res.append((t, k))
    res.sort(reverse=True)
    return res[:10]
if __name__ == '__main__':
    base = sys.argv[1]
    sup = E.support_set(base)
    ents = E.entries(base)
    print('entries', len(ents), 'total bytes', sum((len(x) for x in ents)))
    tot = 0
    txt = 0
    per = []
    for ei, e in enumerate(ents):
        t, mr = coverage(e, sup)
        tot += len(e)
        txt += t
        per.append((t / max(1, len(e)), len(e), ei, mr))
    print('clean-SJIS 覆盖: %d / %d = %.1f%%' % (txt, tot, 100.0 * txt / tot))
    per.sort(reverse=True)
    print('--- 覆盖率最高 entry ---')
    for r, n, ei, mr in per[:8]:
        print('   e%-4d %6.1f%%  %8d B  maxrun %d' % (ei, 100 * r, n, mr))
    print('--- 覆盖率最低 entry ---')
    for r, n, ei, mr in per[-8:]:
        print('   e%-4d %6.1f%%  %8d B  maxrun %d' % (ei, 100 * r, n, mr))
    big = max(range(len(ents)), key=lambda i: len(ents[i]))
    print('\n=== stride 扫描 (entry %d, %d B) ===' % (big, len(ents[big])))
    for r, t, s, p, mr, n in stride_scan(ents[big], sup):
        print('   s=%-3d p=%-3d  cov=%.2f%%  bytes=%-7d maxrun=%d' % (s, p, 100 * r, t, mr))
    print('\n=== XOR 扫描 (前 400KB) ===')
    for t, k in xor_scan(ents[big], sup):
        print('   key=%02x  bytes=%d' % (k, t))
