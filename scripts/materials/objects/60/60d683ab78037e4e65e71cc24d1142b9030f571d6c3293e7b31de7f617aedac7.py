"""逐文件列出携带日文串最多的 op（看 opcode 是否逐文件平移）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os, glob, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probe_stcm_ns2 import walk

def has_jp(s):
    for ch in s:
        if '\u3040' <= ch <= 'ヿ' or '一' <= ch <= '鿿':
            return True
    return False
if __name__ == '__main__':
    pat = sys.argv[1]
    lim = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    for p in sorted(glob.glob(pat))[:lim]:
        recs, end, size = walk(p)
        cnt = collections.Counter()
        for o, op, np_, ln, ss in recs:
            k = sum((1 for _, s in ss if has_jp(s)))
            if k:
                cnt[op] += k
        print(os.path.basename(p), 'recs=%d' % len(recs), 'tile=%s' % ('ok' if abs(end - (size - 488)) < 1024 else '%x/%x' % (end, size)))
        print('   ', ' '.join(('0x%x:%d' % (k, v) for k, v in cnt.most_common(6))))
