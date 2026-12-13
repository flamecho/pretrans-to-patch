raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, re
sys.path.insert(0, _ptp_config.value('input_4ee05b7ab9'))
import an
from an import ops_list, P
FUNCS = P['FUNCS']
coff = {n: c for n, i, c in FUNCS}['maliescenario']
ops = ops_list(coff)
cands = []
for j in range(len(ops) - 4):
    a = ops[j][2]
    if not (a and a[0] == 'S'):
        continue
    b1, b2, b3 = (ops[j + 1][2], ops[j + 2][2], ops[j + 3][2])
    if b1 and b2 and b3 and (b1[0] == 'B') and (b2[0] == 'B') and (b3[0] == 'B') and (b3[1] == 16):
        cands.append(j)
groups = []
cur = [cands[0]]
for j in cands[1:]:
    if j - cur[-1] <= 4:
        cur.append(j)
    else:
        groups.append(cur)
        cur = [j]
groups.append(cur)
print('groups', len(groups))
from collections import Counter
cnt = Counter()
for g in groups:
    cnt[len(g)] += 1
print('sizes', cnt)
for g in groups:
    txt = []
    for j in g:
        raw = ops[j][2][1]
        m = re.search("text='([^']*)'", raw)
        t = m.group(1) if m else raw
        txt.append(t if t else '<img>')
    print(len(g), ' | '.join(txt))
