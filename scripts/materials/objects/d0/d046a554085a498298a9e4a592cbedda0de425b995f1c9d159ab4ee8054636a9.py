"""从内存 dump 还原 CODE TYCOON 全文本（正文 + 选项）。

- 正文：_ms_message 调用（栈顶 = 字符串表下标），一条 = 一次点击。
- 选项：pushS + [pushB idx][pushB 1][pushB 16] 模式；图片式无字选项跳过。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, json, re
sys.path.insert(0, _ptp_config.value('input_d49dbe8599'))
from malie_extract import parse_exec, decode_boxes
DUMP = _ptp_config.value('input_5e1901d6b6')
EXEC_OFF = 4926552
NAME = '遠野梓'
P = parse_exec(open(DUMP, 'rb').read()[EXEC_OFF:])
FUNCS, VM_DATA, VM_CODE, vIdx, STRT = (P['FUNCS'], P['VM_DATA'], P['VM_CODE'], P['vIdx'], P['STRT'])
ID = {n: i for n, i, c in FUNCS}
COFF = {n: c for n, i, c in FUNCS}

def gs(i):
    off, ln = vIdx[i]
    return STRT[off:off + ln].decode('utf-16-le', 'replace')

def vs(off):
    e = VM_DATA.find(b'\x00\x00', off)
    if e < 0:
        e = min(len(VM_DATA), off + 4096)
    return VM_DATA[off:e].decode('utf-16-le', 'replace')
POP = (20, 21, 22, 23, 24, 25, 26, 27, 30, 31, 33, 34, 35, 36, 37, 38, 40)
ops = []
pc = COFF['maliescenario']
while pc < len(VM_CODE):
    op = VM_CODE[pc]
    if op == 51:
        break
    i = pc + 1
    arg = None
    sz = 1
    if op <= 2:
        sz = 5
        arg = ('jmp', struct.unpack_from('<I', VM_CODE, i)[0])
    elif op == 3:
        sz = 6
        arg = ('call', struct.unpack_from('<I', VM_CODE, i)[0])
    elif op == 4:
        sz = 3
        arg = ('call', VM_CODE[i])
    elif op in (8, 13):
        sz = 5
        arg = ('I', struct.unpack_from('<I', VM_CODE, i)[0])
    elif op == 9:
        sz = 2
        arg = ('S', vs(VM_CODE[i]))
    elif op == 10:
        sz = 3
        arg = ('S', vs(struct.unpack_from('<H', VM_CODE, i)[0]))
    elif op == 12:
        sz = 5
        arg = ('S', vs(struct.unpack_from('<I', VM_CODE, i)[0]))
    elif op == 17:
        sz = 2
        arg = ('B', VM_CODE[i])
    elif op == 45:
        sz = 5
        arg = ('vcall', struct.unpack_from('<I', VM_CODE, i)[0])
    elif op == 49:
        sz = 5
    elif op == 50:
        sz = 2
    ops.append((pc, op, arg))
    pc += sz
print('ops', len(ops))
cands = []
for j in range(len(ops) - 3):
    a = ops[j][2]
    if not (a and a[0] == 'S') or a[1].startswith('v_'):
        continue
    b1, b2, b3 = (ops[j + 1][2], ops[j + 2][2], ops[j + 3][2])
    if b1 and b2 and b3 and (b1[0] == 'B') and (b2[0] == 'B') and (b3[0] == 'B'):
        if 1 <= b1[1] <= 12 and 1 <= b2[1] <= 12 and (b3[1] == 16):
            cands.append((j, b1[1], a[1]))

def opt_text(s):
    if s.startswith('<'):
        m = re.search("text='([^']*)'", s)
        return m.group(1) if m and m.group(1) else None
    return s
opts = [(j, idx, opt_text(raw)) for j, idx, raw in cands]
opts = [o for o in opts if o[2]]
print('option cands', len(cands), 'text options', len(opts))
msg_events = []
ST = []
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
    elif op in (7, 14) or op in POP:
        if ST:
            ST.pop()
    if push is not None:
        ST.append(push)
    if op in (45, 4, 3) and arg:
        if arg[1] == ID['_ms_message']:
            if ST:
                ST.pop()
            idx = (ST[-1] if ST else 0) & 2147483647
            ST.clear()
            ST.append(0)
            if 0 <= idx < len(vIdx):
                msg_events.append((k, idx))
print('messages', len(msg_events), 'distinct idx', len(set((i for _, i in msg_events))))
ev = [(k, 0, gs(i)) for k, i in msg_events] + [(j, 1, t) for j, idx, t in opts]
ev.sort(key=lambda x: (x[0], x[1]))
lines = []
for k, kind, s in ev:
    if kind == 0:
        lines.extend(decode_boxes(s, NAME))
    else:
        lines.append(s)
print('lines', len(lines))
open('lines.txt', 'w', encoding='utf-8').write('\n'.join(lines))
json.dump({'msgs': len(msg_events), 'opts': len(opts), 'lines': len(lines)}, open('_stats.json', 'w'))
