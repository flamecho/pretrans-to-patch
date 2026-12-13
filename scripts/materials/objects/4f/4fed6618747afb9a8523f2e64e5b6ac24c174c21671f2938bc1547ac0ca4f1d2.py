"""生成 CODE TYCOON 成品：正文 + 文字选项 + 用語辞典（extra/item.csv 全条目）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, re, os
sys.path.insert(0, _ptp_config.value('input_399befd95b'))
from malie_extract import parse_exec, decode_boxes
from an import ops_list
DUMP = _ptp_config.value('input_441b95bb79')
NAME = 'ＪＪ'
P = parse_exec(open(DUMP, 'rb').read()[4926552:])
FUNCS, VD, VC, vIdx, STRT = (P['FUNCS'], P['VM_DATA'], P['VM_CODE'], P['vIdx'], P['STRT'])
ID = {n: i for n, i, c in FUNCS}
COFF = {n: c for n, i, c in FUNCS}
S = [STRT[o:o + l].decode('utf-16-le', 'replace') for o, l in vIdx]
ops = ops_list(COFF['maliescenario'])
POP = (20, 21, 22, 23, 24, 25, 26, 27, 30, 31, 33, 34, 35, 36, 37, 38, 40)
ST = []
msgs = []
for k, (p, op, arg) in enumerate(ops):
    push = None
    if op in (8, 13, 17):
        push = arg[1] | 2147483648
    elif op == 15:
        push = 2147483648
    elif op in (9, 10, 12):
        push = arg[1]
    elif op == 45:
        push = 2147483648
    elif op == 7 or op == 14 or op in POP:
        if ST:
            ST.pop()
    if push is not None:
        ST.append(push)
    if op == 45 and arg and (arg[1] == ID['_ms_message']):
        if ST:
            ST.pop()
        idx = (ST[-1] if ST else 0) & 2147483647
        ST.clear()
        ST.append(0)
        msgs.append((k, idx))
print('msgs', len(msgs), 'distinct', len(set((i for _, i in msgs))))
opts = []
for j in range(len(ops) - 4):
    a = ops[j][2]
    if not (a and a[0] == 'S'):
        continue
    b1, b2, b3 = (ops[j + 1][2], ops[j + 2][2], ops[j + 3][2])
    if b1 and b2 and b3 and (b1[0] == 'B') and (b2[0] == 'B') and (b3[0] == 'B') and (b3[1] == 16):
        raw = a[1]
        m = re.search("text='([^']*)'", raw)
        t = m.group(1) if m else '' if raw.startswith('<select') else raw
        t = t.strip()
        if t and t != '時間切れ':
            opts.append((j, t))
print('text options', len(opts))
ev = [(k, 0, S[i]) for k, i in msgs] + [(j, 1, t) for j, t in opts]
ev.sort(key=lambda x: (x[0], x[1]))
lines = []
for k, kind, s in ev:
    if kind == 0:
        lines.extend(decode_boxes(s, NAME))
    else:
        lines.append(s)
print('body lines', len(lines))
reg = open(_ptp_config.value('input_628381116d'), 'rb').read()
blk = reg[6768:13072].decode('cp932', 'replace')
blk = blk[blk.find('ＪＪの携帯電話,'):]
recs = re.split('"\\r?\\n', blk)
term = []
for r in recs:
    m = re.match('^([^,]{1,40}),"(.*)$', r, re.S)
    if not m:
        continue
    head = m.group(1).strip()
    body = m.group(2).replace('\n', '').replace('"', '').strip()
    body = re.sub('<[^<>]*>', '', body)
    if head and body:
        term.append('【%s】%s' % (head, body))
print('terms', len(term))
out = lines + term
os.makedirs(_ptp_config.value('input_ab5cd0a69b'), exist_ok=True)
p = _ptp_config.value('input_a36d91b8d8')
with open(p, 'w', encoding='utf-8-sig', newline='\n') as f:
    f.write('\n'.join(out) + '\n')
print('wrote', p, len(out))
