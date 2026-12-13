raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_664a7ecf9a'), 'rb').read()
lit = []
i = 97
end = 11824
while i < end - 8:
    if d[i:i + 4] == b'\x10\x00\x00\x08':
        L = struct.unpack_from('<I', d, i + 4)[0]
        if L > 8000 or i + 8 + L > end:
            break
        lit.append(d[i + 8:i + 8 + L].decode('cp932', errors='replace'))
        i = i + 8 + L
    else:
        break

def S(j):
    return lit[j] if 0 <= j < len(lit) else f'<?{j}>'
START = 11848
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
print('instr count:', len(trace), 'last op:', hex(trace[-1][2]))
out = []
k = 0
while k < len(trace):
    pp, arg1, op, a0, a2, a3 = trace[k]
    if op == 60:
        r3 = r4 = None
        for j in (k - 1, k - 2, k - 3):
            if j < 0:
                break
            pj, g1, o2, b0, b2, b3 = trace[j]
            if o2 == 4:
                r3 = ('s', g1)
                r4 = ('s', b3)
            elif o2 == 1:
                if b0 == 3:
                    r3 = ('s', g1)
                elif b0 == 4:
                    r4 = ('s', g1)
            elif o2 == 2:
                if b0 == 3:
                    r3 = ('i', g1)
                elif b0 == 4:
                    r4 = ('i', g1)
        out.append((pp, r3, r4))
    k += 1
print('total calls:', len(out))

def fmt(v):
    if v is None:
        return '?'
    t, x = v
    if t == 's':
        return S(x)
    return str(x)
for pp, r3, r4 in out:
    if 30720 <= pp <= 34560:
        print(f'{pp:#08x} {fmt(r3)!r:<16} {fmt(r4)!r}')
