raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, re
sys.path.insert(0, _ptp_config.value('input_ed78aa0dd5'))
from malie_extract import parse_exec
P = parse_exec(open('dump/mem.bin', 'rb').read()[4926552:])
FUNCS, VD, VC = (P['FUNCS'], P['VM_DATA'], P['VM_CODE'])
ID2N = {i: n for n, i, c in FUNCS}
ID = {n: i for n, i, c in FUNCS}

def vs(o):
    """VM_DATA 内 NUL 结尾的 UTF-16 串（按 2 字节步进找 0x0000）。"""
    e = o
    while e + 1 < len(VD) and (VD[e] or VD[e + 1]):
        e += 2
    return VD[o:e].decode('utf-16-le', 'replace')

def dis(pc, n, out):
    for _ in range(n):
        if pc >= len(VC):
            return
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
        elif op in (8, 13):
            out.append('%06x pushI %d' % (pc, struct.unpack_from('<I', VC, i)[0]))
            sz = 5
        elif op == 9:
            out.append('%06x pushS %r' % (pc, vs(VC[i])))
            sz = 2
        elif op == 10:
            out.append('%06x pushS %r' % (pc, vs(struct.unpack_from('<H', VC, i)[0])))
            sz = 3
        elif op == 12:
            out.append('%06x pushS %r' % (pc, vs(struct.unpack_from('<I', VC, i)[0])))
            sz = 5
        elif op == 14:
            out.append('%06x pop2' % pc)
            sz = 1
        elif op == 15:
            out.append('%06x pushNull' % pc)
            sz = 1
        elif op == 17:
            out.append('%06x pushB %d' % (pc, VC[i]))
            sz = 2
        elif op == 45:
            out.append('%06x vcall %s' % (pc, ID2N.get(struct.unpack_from('<I', VC, i)[0], '?')))
            sz = 5
        elif op == 49:
            out.append('%06x init %d' % (pc, struct.unpack_from('<I', VC, i)[0]))
            sz = 5
        elif op == 50:
            out.append('%06x short %x' % (pc, VC[i]))
            sz = 2
        else:
            out.append('%06x op%02x' % (pc, op))
            sz = 1
        pc += sz

def ops_list(coff, limit=None):
    res = []
    pc = coff
    while pc < len(VC):
        op = VC[pc]
        if op == 51:
            break
        i = pc + 1
        arg = None
        sz = 1
        if op <= 2:
            sz = 5
            arg = ('jmp', struct.unpack_from('<I', VC, i)[0])
        elif op == 3:
            sz = 6
            arg = ('call', struct.unpack_from('<I', VC, i)[0])
        elif op == 4:
            sz = 3
            arg = ('call', VC[i])
        elif op in (8, 13):
            sz = 5
            arg = ('I', struct.unpack_from('<I', VC, i)[0])
        elif op == 9:
            sz = 2
            arg = ('S', vs(VC[i]))
        elif op == 10:
            sz = 3
            arg = ('S', vs(struct.unpack_from('<H', VC, i)[0]))
        elif op == 12:
            sz = 5
            arg = ('S', vs(struct.unpack_from('<I', VC, i)[0]))
        elif op == 17:
            sz = 2
            arg = ('B', VC[i])
        elif op == 45:
            sz = 5
            arg = ('vcall', struct.unpack_from('<I', VC, i)[0])
        elif op == 49:
            sz = 5
        elif op == 50:
            sz = 2
        res.append((pc, op, arg))
        pc += sz
        if limit and len(res) >= limit:
            break
    return res
if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'at':
        out = []
        dis(int(sys.argv[2], 16), int(sys.argv[3]), out)
        print('\n'.join(out))
    elif mode == 'opts':
        ops = ops_list(P['FUNCS'][[n for n, i, c in FUNCS].index('maliescenario')][2])
        cands = []
        for j in range(len(ops) - 4):
            a = ops[j][2]
            if not (a and a[0] == 'S'):
                continue
            b1, b2, b3 = (ops[j + 1][2], ops[j + 2][2], ops[j + 3][2])
            if b1 and b2 and b3 and (b1[0] == 'B') and (b2[0] == 'B') and (b3[0] == 'B') and (b3[1] == 16):
                cands.append((ops[j][0], a[1], b1[1], b2[1], ops[j + 4][2]))
        for c in cands:
            print('%06x B=%d %d next=%s %r' % (c[0], c[2], c[3], c[4], c[1][:40]))
        print('total', len(cands))
