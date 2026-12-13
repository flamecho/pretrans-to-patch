raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, re
sys.path.insert(0, _ptp_config.value('input_b4c9b84972'))
from malie_extract import parse_exec
P = parse_exec(open('dump/mem.bin', 'rb').read()[4926552:])
VC, VD = (P['VM_CODE'], P['VM_DATA'])
ID2N = {i: n for n, i, c in P['FUNCS']}

def vs(o):
    e = VD.find(b'\x00\x00', o)
    e = len(VD) if e < 0 else e
    return VD[o:e].decode('utf-16-le', 'replace')
POP = (20, 21, 22, 23, 24, 25, 26, 27, 30, 31, 33, 34, 35, 36, 37, 38, 40)

def dis(pc, n, out):
    for _ in range(n):
        op = VC[pc]
        i = pc + 1
        if op <= 2:
            out.append('%06x jmp %x' % (pc, struct.unpack_from('<I', VC, i)[0]))
            sz = 5
        elif op == 3:
            out.append('%06x call %s argc=%d' % (pc, ID2N.get(struct.unpack_from('<I', VC, i)[0], '?'), VC[i + 4]))
            sz = 6
        elif op == 4:
            out.append('%06x call1 %s argc=%d' % (pc, ID2N.get(VC[i], '?'), VC[i + 1]))
            sz = 3
        elif op == 7:
            out.append('%06x pop' % pc)
            sz = 1
