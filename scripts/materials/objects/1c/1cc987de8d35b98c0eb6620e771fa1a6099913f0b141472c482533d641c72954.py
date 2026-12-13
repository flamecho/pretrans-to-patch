"""Report the codes that still render as 〓 (from the current v5/v6 pipeline)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import io, sys, pickle
sys.path.insert(0, _ptp_config.value('input_017a88b8a2'))
import emit_v5 as E
from collections import Counter, defaultdict
msgs = pickle.load(open(E.SRC, 'rb'))
cnt = Counter()
ex = defaultdict(list)
for mid, b in msgs:
    if mid in E.NONDIALOG:
        continue
    m = 0
    hi = 0
    while m < len(b):
        x = b[m]
        if E.is_lead(x):
            m += 2
            continue
        if x >= 160:
            hi += 1
        m += 1
    if hi >= 3:
        continue
    s = E.decode(b)[0].strip()
    if not s:
        continue
    mm = 0
    n = len(b)
    seen = set()
    while mm < n:
        x = b[mm]
        if x == 122:
            mm += 2 if mm + 1 < n else 1
            continue
        if x == 116:
            mm += 2 if mm + 1 < n else 1
            continue
        if x in E.LOOK_NEXT:
            mm += 1
            continue
        if x in E.MACRO:
            mm += 1
            continue
        if x == 126:
            if mm + 1 >= n:
                seen.add('7E-END')
            mm += 2 if mm + 1 < n else 1
            continue
        if x == 103:
            mm += 2 if mm + 1 < n else 1
            continue
        if E.is_lead(x):
            if mm + 1 < n:
                try:
                    b[mm:mm + 2].decode('cp932')
                    mm += 2
                    continue
                except Exception:
                    pass
            mm += 1
            continue
        if x in E.VAR1:
            seen.add(x)
        mm += 1
    for c in seen:
        cnt[c] += 1
        if len(ex[c]) < 3 and s not in ex[c]:
            ex[c].append(s[:95])
out = ['=== 遥か Ultimate：仍未解析的码位（渲染为 〓） ===', '']
out.append('共 %d 处。' % sum(cnt.values()))
out.append('')
for c, k in sorted(cnt.items(), key=lambda t: -t[1]):
    lab = '0x%02X' % c if isinstance(c, int) else c
    out.append('%s  x%d' % (lab, k))
    for s in ex[c]:
        out.append('      %s' % s)
    out.append('')
p = _ptp_config.value('input_737be210f9')
io.open(p, 'w', encoding='utf-8-sig', newline='\n').write('\n'.join(out) + '\n')
print('\n'.join(out))
