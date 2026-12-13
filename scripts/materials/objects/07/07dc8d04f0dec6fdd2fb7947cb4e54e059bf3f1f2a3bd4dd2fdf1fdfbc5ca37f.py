"""列出单文件里所有携带日文串的 op 及其样本（用于人工判型）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probe_stcm_ns2 import walk

def has_jp(s):
    for ch in s:
        if '\u3040' <= ch <= 'ヿ' or '一' <= ch <= '鿿':
            return True
    return False
if __name__ == '__main__':
    p = sys.argv[1]
    recs, end, size = walk(p)
    agg = collections.defaultdict(lambda: [0, set(), []])
    for o, op, np_, ln, ss in recs:
        js = [s for _, s in ss if has_jp(s)]
        if not js:
            continue
        a = agg[op]
        a[0] += len(js)
        a[1].add((np_, ln))
        if len(a[2]) < 3:
            a[2].append(js[:2])
    for op, (k, shapes, smp) in sorted(agg.items(), key=lambda x: -x[1][0])[:14]:
        print('0x%-7x n=%5d shapes=%s' % (op, k, sorted(shapes)[:3]))
        for s in smp:
            print('        ', [x[:46] for x in s])
