"""定位一个已知的完整文本串, 打印其前后各 N 字节的 hex, 用于推断记录结构"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract_final2 as E

def find(base, pat, pre=48, post=48, limit=6):
    ents = E.entries(base)
    got = 0
    for ei, e in enumerate(ents):
        raw = pat.encode('cp932')
        p = 0
        while True:
            p = e.find(raw, p)
            if p < 0:
                break
            lo = max(0, p - pre)
            hi = min(len(e), p + len(raw) + post)
            print('--- entry %d @ %d ---' % (ei, p))
            print('  PRE :', ' '.join(('%02x' % b for b in e[lo:p])))
            print('  TEXT:', ' '.join(('%02x' % b for b in e[p:p + len(raw)])), ' = ', pat)
            print('  POST:', ' '.join(('%02x' % b for b in e[p + len(raw):hi])))
            got += 1
            p += 1
            if got >= limit:
                return
    if got == 0:
        print('not found')
if __name__ == '__main__':
    find(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 48, int(sys.argv[4]) if len(sys.argv) > 4 else 48, int(sys.argv[5]) if len(sys.argv) > 5 else 6)
