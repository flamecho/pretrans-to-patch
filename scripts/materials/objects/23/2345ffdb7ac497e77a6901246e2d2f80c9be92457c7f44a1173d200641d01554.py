"""找重复出现的长文本串, 比对它们前后的字节 —— 若指令结构固定, 就能直接读出文法"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract_v14 as V
base = 'out1'
ents = V.entries(base)
occ = collections.defaultdict(list)
for ei, e in enumerate(ents):
    for st, en, t in V.clean_runs(e, 8):
        occ[t].append((ei, st, en))
rep = [(t, v) for t, v in occ.items() if len(v) >= 2]
rep.sort(key=lambda x: -len(x[1]))
print('出现>=2次的长串: %d 个' % len(rep))

def hexs(b):
    return ' '.join(('%02x' % x for x in b))
for t, v in rep[:6]:
    print('\n' + '=' * 70)
    print('文本(%d字): %s   出现 %d 次' % (len(t), t, len(v)))
    for ei, st, en in v[:5]:
        e = ents[ei]
        pre = e[max(0, st - 24):st]
        post = e[en:en + 24]
        print('  e%-4d @%-7d PRE : %s' % (ei, st, hexs(pre)))
        print('  %-13s POST: %s' % ('', hexs(post)))
