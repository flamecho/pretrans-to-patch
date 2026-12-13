raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_3dd92c3707'), 'rb').read()
lit = []
i = 100
end = 11824
while i < end - 5:
    if d[i] == 8:
        L = struct.unpack_from('<I', d, i + 1)[0]
        if 0 < L <= 8000 and i + 5 + L <= end:
            lit.append(d[i + 5:i + 5 + L].decode('cp932', errors='replace'))
            i += 5 + L
            continue
    i += 1

def S(j):
    return lit[j] if 0 <= j < len(lit) else f'<?{j}>'
START = 11860
n = len(d)
ops = {}
trace = []
p = START
while p + 8 <= n:
    arg1 = struct.unpack_from('<I', d, p)[0]
    op = d[p + 4]
    a0 = d[p + 5]
    a2 = d[p + 6]
    a3 = d[p + 7]
    ops[op] = ops.get(op, 0) + 1
    trace.append((p, arg1, op, a0, a2, a3))
    p += 8
print('instructions:', len(trace))
print('opcode histogram:', {hex(k): v for k, v in sorted(ops.items())})
for pp, arg1, op, a0, a2, a3 in trace:
    if 28992 <= pp <= 29952:
        desc = ''
        if op == 4:
            desc = f'DLOAD r{a0}=lit[{arg1}]={S(arg1)!r} ; r{a2}=lit[{a3}]={S(a3)!r}'
        elif op == 1:
            desc = f'LOAD r{a0}=lit[{arg1}]={S(arg1)!r}'
        elif op == 2:
            desc = f'LOADINT r{a0}={arg1}'
        else:
            desc = f'op{op:#04x} arg1={arg1} a0={a0} a2={a2} a3={a3}'
        print(f'{pp:#08x} {desc}')
