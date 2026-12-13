"""在原始字节里搜一个"应当存在的短语", dump 它的完整上下文, 逐字节核对缺失的假名"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract_v14 as V
from hdf import dump
base = 'out1'
ents = V.entries(base)

def find(pat, ctx=64, limit=3):
    raw = pat.encode('cp932')
    got = 0
    for ei, e in enumerate(ents):
        p = 0
        while True:
            p = e.find(raw, p)
            if p < 0:
                break
            print('=== entry %d @ %d  「%s」 ===' % (ei, p, pat))
            lo = max(0, p - ctx)
            hi = min(len(e), p + len(raw) + ctx)
            dump(e, lo - lo % 16, hi)
            print()
            got += 1
            p += 1
            if got >= limit:
                return
    if got == 0:
        print('not found:', pat)
for pat in sys.argv[2:]:
    find(pat)
