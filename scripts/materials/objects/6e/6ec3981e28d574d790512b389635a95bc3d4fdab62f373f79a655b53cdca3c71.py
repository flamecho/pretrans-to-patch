"""检验全局规则：char(gi) = tbl[gi+80] ?
用 SA 解 map_bestM7 作对照，统计一致率。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, pickle
import numpy as np
W = _ptp_config.value('input_2e2aa3686c')
tbl = []
for lead in range(129, 253):
    for trail in list(range(64, 127)) + list(range(128, 253)):
        try:
            s = bytes([lead, trail]).decode('cp932')
        except Exception:
            continue
        if len(s) == 1:
            tbl.append(s)
print('tbl len', len(tbl))
D = pickle.load(open(W + 'map_bestM7.pkl', 'rb'))
sym2id = D['sym2id']
chars = D['chars']
M = D['M']
cnt = json.load(open(W + 'need_codes.json', encoding='utf-8'))
cats = {}
for r in cnt:
    gi = r['gi']
    if gi is None:
        continue
    sid = sym2id.get(r['code'])
    if sid is None or sid >= len(M):
        continue
    sa = chars[M[sid]] if 0 <= M[sid] < len(chars) else '?'
    if sa == '〓':
        continue
    if 12353 <= ord(sa) <= 12543:
        group = 'kana'
    elif ord(sa) < 12288:
        group = 'ascii/sym'
    else:
        group = 'kanji/other'
    j = gi + 80
    tb = tbl[j] if 0 <= j < len(tbl) else None
    k = sa == tb
    d = cats.setdefault(group, [0, 0, []])
    d[0] += 1
    d[1] += 1 if k else 0
    if not k and len(d[2]) < 12:
        d[2].append((r['code'], r['gi'], sa, tb, r['cnt']))
for g, (tot, ok, ex) in cats.items():
    print('%-12s total=%4d match=%4d  %.1f%%' % (g, tot, ok, 100.0 * ok / max(1, tot)))
    for e in ex:
        print('    code=%s gi=%d SA=%s tbl=%s cnt=%d' % e)
print()
print('--- 若规则成立的例子（前 20 个 kanji）---')
n = 0
for r in cnt:
    gi = r['gi']
    if gi is None:
        continue
    sid = sym2id.get(r['code'])
    if sid is None or sid >= len(M):
        continue
    sa = chars[M[sid]] if 0 <= M[sid] < len(chars) else '?'
    j = gi + 80
    if tbl[j] == sa and ord(sa) >= 19968:
        print('    code=%s gi=%d  SA=tbl=%s cnt=%d' % (r['code'], gi, sa, r['cnt']))
        n += 1
        if n >= 20:
            break
