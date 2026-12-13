"""统计各 op 携带的日文串数量与样本（多文件汇总）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os, glob, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probe_stcm_ns2 import walk
KANA = '\u3040-ヿ'
KANJI = '一-鿿'

def has_jp(s):
    for ch in s:
        if '\u3040' <= ch <= 'ヿ' or '一' <= ch <= '鿿':
            return True
    return False
if __name__ == '__main__':
    pat = sys.argv[1]
    lim = int(sys.argv[2]) if len(sys.argv) > 2 else 12
    cnt = collections.Counter()
    samp = collections.defaultdict(list)
    for p in sorted(glob.glob(pat))[:lim]:
        recs, _, _ = walk(p)
        for o, op, np_, ln, ss in recs:
            for _, s in ss:
                if has_jp(s):
                    cnt[op] += 1
                    if len(samp[op]) < 2:
                        samp[op].append(s[:50])
    for op, k in cnt.most_common(15):
        print('0x%-7x n=%6d %s' % (op, k, samp[op]))
