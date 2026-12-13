"""校验：全部函数里 _ms_message 引用的字符串下标集合 vs 字符串表条目。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct
sys.path.insert(0, _ptp_config.value('input_127f76b4ed'))
from malie_extract import parse_exec
d = open(_ptp_config.value('input_fc658e1009'), 'rb').read()
P = parse_exec(d[4926552:])
FUNCS, VM_DATA, VM_CODE, vIdx, STRT = (P['FUNCS'], P['VM_DATA'], P['VM_CODE'], P['vIdx'], P['STRT'])
NAME2ID = {n: i for n, i, c in FUNCS}

def walk(coff, seen, used):
    ST = []
    pc = coff
    while pc < len(VM_CODE):
        op = VM_CODE[pc]
        if op == 51:
            break
        i = pc + 1
        sz = 1
        par = None
        push = None
        if op <= 2:
            par = struct.unpack_from('<I', VM_CODE, i)[0]
            sz = 5
        elif op == 3:
            par = struct.unpack_from('<I', VM_CODE, i)[0]
            sz = 6
        elif op == 4:
            par = VM_CODE[i]
            sz = 3
        elif op == 7:
            if ST:
                ST.pop()
        elif op in (8, 13):
            par = struct.unpack_from('<I', VM_CODE, i)[0]
            sz = 5
            push = par | 2147483648
        elif op == 9:
            par = VM_CODE[i]
            sz = 2
            push = par
        elif op == 10:
            par = struct.unpack_from('<H', VM_CODE, i)[0]
            sz = 3
            push = par
        elif op == 12:
            par = struct.unpack_from('<I', VM_CODE, i)[0]
            sz = 5
            push = par
        elif op == 14:
            if ST:
                ST.pop()
        elif op == 15:
            push = 2147483648
        elif op == 17:
            par = VM_CODE[i]
            sz = 2
            push = par | 2147483648
        elif op in (20, 21, 22, 23, 24, 25, 26, 27, 30, 31, 33, 34, 35, 36, 37, 38, 40):
            if ST:
                ST.pop()
        elif op == 45:
            par = struct.unpack_from('<I', VM_CODE, i)[0]
            sz = 5
            push = 2147483648
        elif op == 49:
            par = struct.unpack_from('<I', VM_CODE, i)[0]
            sz = 5
        elif op == 50:
            par = VM_CODE[i]
            sz = 2
        if push is not None:
            ST.append(push)
        if op in (45, 4, 3):
            if par == NAME2ID['_ms_message']:
                if ST:
                    ST.pop()
                idx = (ST[-1] if ST else 0) & 2147483647
                ST.clear()
                ST.append(0)
                used.append(idx)
            elif par in (NAME2ID['MALIE_NAME'], NAME2ID['tag']):
                pass
        pc += sz
used = []
for n, i, c in FUNCS:
    if c:
        walk(c, None, used)
print('total _ms_message calls (all funcs):', len(used))
print('distinct:', len(set(used)), 'vIdx entries:', len(vIdx))
unref = set(range(len(vIdx))) - set(used)
extra = set(used) - set(range(len(vIdx)))
print('unreferenced vIdx:', len(unref), list(unref)[:10])
print('out-of-range refs:', len(extra), list(extra)[:10])
print('dup refs:', len(used) - len(set(used)))
main = []
walk({n: c for n, i, c in FUNCS}['maliescenario'], None, main)
print('maliescenario calls:', len(main))
