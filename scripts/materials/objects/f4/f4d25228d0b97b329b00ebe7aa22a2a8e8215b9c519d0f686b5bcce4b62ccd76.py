"""終遠のヴィルシュ STCM2L 探针 2：按 op 抽样「槽→串」，判定哪些 op 是正文/名札/选项。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct, collections, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sympathy_extract import readrec

def walk(d):
    cs = d.find(b'CODE_START_')
    o, n = (cs + 16, len(d))
    while o + 12 <= n:
        op, argc, ln = struct.unpack_from('<3I', d, o)
        if ln < 12 or ln % 4 or o + ln > n or (argc > 400) or (12 + argc * 12 > ln):
            break
        slots = [struct.unpack_from('<3I', d, o + 12 + i * 12) for i in range(argc)]
        yield (o, op, argc, ln, slots)
        o += ln
samples = collections.defaultdict(list)
cnt = collections.Counter()
for f in sys.argv[1:]:
    d = open(f, 'rb').read()
    for o, op, argc, ln, slots in walk(d):
        cnt[op] += 1
        if len(samples[op]) >= 3:
            continue
        for s in slots:
            t = readrec(d, s[0])
            if t and t.strip():
                samples[op].append((argc, s[1] == 1073741824, t[:50]))
                break
for op, c in cnt.most_common(30):
    print('%7d  op=%#x  argc/样本: %s' % (c, op, samples[op][:2]))
