raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_7c0b25e077'), 'rb').read()
lit = []
i = 97
end = 11824
while i < end - 8:
    if d[i] == 16 and d[i + 1] == 0 and (d[i + 2] == 0) and (d[i + 3] == 8):
        L = struct.unpack_from('<I', d, i + 4)[0]
        if L > 8000 or i + 8 + L > end:
            break
        lit.append(d[i + 8:i + 8 + L].decode('cp932', errors='replace'))
        i = i + 8 + L
    else:
        break

def S(j):
    return lit[j] if 0 <= j < len(lit) else f'<?{j}>'
START = 11856
trace = []
p = START
while p + 8 <= len(d):
    arg1 = struct.unpack_from('<I', d, p)[0]
    op = d[p + 4]
    a0 = d[p + 5]
    a2 = d[p + 6]
    a3 = d[p + 7]
    trace.append((p, arg1, op, a0, a2, a3))
    p += 8
for pp, arg1, op, a0, a2, a3 in trace:
    if 29056 <= pp <= 30720:
        if op == 4:
            desc = f'CALL2 {S(arg1)!r:<12} ({S(a3)!r})'
        elif op == 1:
            desc = f'CALL2 {S(arg1)!r:<12} ({S(a3)!r}) [LOAD a0={a0}]'
        elif op == 2:
            desc = f'CALL2 ?          ({arg1}) [INT a0={a0}]'
        else:
            desc = f'op{op:#04x} arg1={arg1} a0={a0} a2={a2} a3={a3}'
        print(f'{pp:#08x} {desc}')
