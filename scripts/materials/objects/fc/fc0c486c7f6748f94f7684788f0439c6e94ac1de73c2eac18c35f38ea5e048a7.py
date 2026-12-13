"""終遠のヴィルシュ 探针 3：找选项 op（槽内含 sureN 跳转标签）与其余含日文的 op。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct, collections, os, re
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
byop = collections.defaultdict(list)
cnt = collections.Counter()
for f in sys.argv[1:]:
    d = open(f, 'rb').read()
    for o, op, argc, ln, slots in walk(d):
        cnt[op] += 1
        txt = [readrec(d, s[0]) for s in slots]
        txt = [s for s in txt if s]
        if any((re.match('^sure\\d+$', s) for s in txt)):
            if len(byop[op]) < 3:
                byop[op].append(('SURE', argc, txt))
        elif any((re.search('[\\u3040-\\u30ff]', s) for s in txt)):
            if len(byop[op]) < 3:
                byop[op].append(('JP', argc, txt))
for op, c in cnt.most_common():
    if byop.get(op):
        print('%7d op=%#x  %s' % (c, op, byop[op][:2]))
