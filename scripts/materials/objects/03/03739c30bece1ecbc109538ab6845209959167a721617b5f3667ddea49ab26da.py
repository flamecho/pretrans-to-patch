"""打印指定 op 的第一条记录的完整原始 payload（hex + ascii）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probe_stcm_ns2 import walk
if __name__ == '__main__':
    p = sys.argv[1]
    want = int(sys.argv[2], 16)
    lim = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    d = open(p, 'rb').read()
    recs, _, _ = walk(p)
    k = 0
    for o, op, np_, ln, ss in recs:
        if op != want:
            continue
        print('rec @%x np=%d ln=%d strings=%s' % (o, np_, ln, [s[:40] for _, s in ss]))
        body = d[o:o + ln]
        for i in range(0, len(body), 16):
            ch = body[i:i + 16]
            asc = ''.join((chr(b) if 32 <= b < 127 else '.' for b in ch))
            print('  %04x %s %s' % (i, ' '.join(('%02x' % b for b in ch)), asc))
        k += 1
        if k >= lim:
            break
