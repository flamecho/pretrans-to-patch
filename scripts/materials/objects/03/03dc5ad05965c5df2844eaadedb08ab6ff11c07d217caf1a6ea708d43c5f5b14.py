"""STCM2L 探查：按 func id 统计带日文的串"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, glob, struct, collections, re
sys.path.insert(0, 'tools')
from sympathy_extract import readrec
JP = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff]')
d = open(sys.argv[1], 'rb').read()
assert d[:6] == b'STCM2L'
cnt = collections.Counter()
samples = collections.defaultdict(list)
p = d.find(b'CODE_START_') + 16
n = len(d)
while p + 12 <= n:
    func, argc, ln = struct.unpack_from('<3I', d, p)
    if ln < 12 or ln % 4 or p + ln > n:
        break
    for k in range(argc):
        off = struct.unpack_from('<I', d, p + 12 + k * 12 + 8)[0]
        s = readrec(d, off)
        if s and JP.search(s):
            cnt[func] += 1
            if len(samples[func]) < 2:
                samples[func].append(s[:40])
    p += ln
print('funcs', len(cnt))
for f, c in cnt.most_common(12):
    print('%08x %5d %s' % (f, c, samples[f]))
