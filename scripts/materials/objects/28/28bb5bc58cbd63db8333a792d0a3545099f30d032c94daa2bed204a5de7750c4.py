raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct
sys.path.insert(0, _ptp_config.value('input_a1f6bc0083'))
from malie_extract import parse_exec
P = parse_exec(open(_ptp_config.value('input_659c9438bf'), 'rb').read()[4926552:])
VM = P['VM_CODE']
VD = P['VM_DATA']
ID2N = {i: n for n, i, c in P['FUNCS']}

def vs(o):
    e = VD.find(b'\x00\x00', o)
    e = len(VD) if e < 0 else e
    return VD[o:e].decode('utf-16-le', 'replace')
POP = (20, 21, 22, 23, 24, 25, 26, 27, 30, 31, 33, 34, 35, 36, 37, 38, 40)

def dis(pc, n):
    for _ in range(n):
        if pc >= len(VM):
            break
        op = VM[pc]
        i = pc + 1
        if op <= 2:
            print('%06x jmp %x' % (pc, struct.unpack_from('<I', VM, i)[0]))
            sz = 5
        elif op == 3:
            print('%06x call %s argc=%d' % (pc, ID2N.get(struct.unpack_from('<I', VM, i)[0], '?'), VM[i + 4]))
            sz = 6
        elif op == 4:
            print('%06x call1 %s argc=%d' % (pc, ID2N.get(VM[i], '?'), VM[i + 1]))
            sz = 3
        elif op == 7:
            print('%06x pop' % pc)
            sz = 1
        elif op in (8, 13):
            print('%06x pushI %d' % (pc, struct.unpack_from('<I', VM, i)[0]))
            sz = 5
        elif op == 9:
            print('%06x pushS %r' % (pc, vs(VM[i])))
            sz = 2
        elif op == 10:
            print('%06x pushS %r' % (pc, vs(struct.unpack_from('<H', VM, i)[0])))
            sz = 3
        elif op == 12:
            print('%06x pushS %r' % (pc, vs(struct.unpack_from('<I', VM, i)[0])))
            sz = 5
        elif op == 14:
            print('%06x pop2' % pc)
            sz = 1
        elif op == 15:
            print('%06x pushNull' % pc)
            sz = 1
        elif op == 17:
            print('%06x pushB %d' % (pc, VM[i]))
            sz = 2
        elif op in POP:
            print('%06x op%02x' % (pc, op))
            sz = 1
        elif op == 45:
            print('%06x vcall %s' % (pc, ID2N.get(struct.unpack_from('<I', VM, i)[0], '?')))
            sz = 5
        elif op == 49:
            print('%06x init %d' % (pc, struct.unpack_from('<I', VM, i)[0]))
            sz = 5
        elif op == 50:
            print('%06x short %x' % (pc, VM[i]))
            sz = 2
        else:
            print('%06x op%02x' % (pc, op))
            sz = 1
        pc += sz
dis(int(sys.argv[1], 16), int(sys.argv[2]))
