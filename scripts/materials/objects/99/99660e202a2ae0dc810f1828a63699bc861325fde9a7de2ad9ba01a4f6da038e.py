"""打印指定文件某区间的指令序列（op/np/len/串），用于人工判型。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probe_stcm_ns2 import walk
if __name__ == '__main__':
    p = sys.argv[1]
    lo = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0
    hi = int(sys.argv[3], 16) if len(sys.argv) > 3 else 1 << 40
    recs, end, size = walk(p)
    for o, op, np_, ln, ss in recs:
        if lo <= o <= hi:
            print('%06x op=0x%-7x np=%d ln=%4d %s' % (o, op, np_, ln, [s[:44] for _, s in ss]))
