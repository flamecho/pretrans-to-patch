raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import importlib.util, os, collections
spec = importlib.util.spec_from_file_location('mx', _ptp_config.value('input_39e1bbf182'))
mx = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mx)
REG = _ptp_config.value('input_4eb16f9ece')
reg = open(REG, 'rb').read()
P = mx.parse_exec(reg[3160:])
msgs, gs = mx.walk_script(P)
print('VM messages:', len(msgs), 'string-table:', len(P['vIdx']))
SKIP_AFTER = {1: 4, 2: 1, 3: 2, 4: 1, 5: 2, 6: 2}

def decode_box(seg):
    """seg = 一个文本框（已按 07/06 切分）的原始串。"""
    o = []
    i = 0
    n = len(seg)
    while i < n:
        c = ord(seg[i])
        if c == 7 and i + 1 < n:
            sub = ord(seg[i + 1])
            i += 2
            if sub == 8:
                j = seg.find('\x00', i)
                i = n if j < 0 else j + 1
            elif sub == 9:
                pass
            elif sub == 12:
                o.append(NAME)
            elif sub == 1:
                j = seg.find('\x00', i)
                j = n if j < 0 else j
                body = seg[i:j].split('\n')[0]
                o.append(body)
                i = j + 1 if j < n else n
            elif sub in (7,):
                j = seg.find('\x00', i)
                i = n if j < 0 else j + 1
            continue
        if c == 0 or c == 10:
            i += 1
            continue
        if 1 <= c <= 6:
            i += 1 + SKIP_AFTER.get(c, 0)
            continue
        o.append(seg[i])
        i += 1
    return ''.join(o).strip()
NAME = 'XXXX'
lines = []
for m in msgs:
    for seg in m.split('\x07\x06'):
        t = decode_box(seg)
        if t:
            lines.append(t)
print('lines:', len(lines))
lens = sorted((len(x) for x in lines))
print('len min/med/max:', lens[0], lens[len(lens) // 2], lens[-1])
print('=== prologue 区 (按新逻辑) ===')
st = next((i for i, x in enumerate(lines) if '月も見えない闇夜' in x))
for i in range(st, st + 14):
    print(f'  [{i}] len={len(lines[i])}  {lines[i][:105]}')
for out in (_ptp_config.value('input_bd3953efdd'), _ptp_config.value('input_08349fcd60')):
    with open(out, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('wrote', out, os.path.getsize(out), 'B')
