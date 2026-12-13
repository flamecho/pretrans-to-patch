raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, struct, importlib.util, collections
spec = importlib.util.spec_from_file_location('mx', _ptp_config.value('input_46d88e8c5f'))
mx = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mx)
D3 = _ptp_config.value('input_612e9b5dcd')
reg = open(os.path.join(D3, 'region_74e000.bin'), 'rb').read()
P = mx.parse_exec(reg[3160:])
FUNCS, VM_DATA, VM_CODE, vIdx, STRT = (P['FUNCS'], P['VM_DATA'], P['VM_CODE'], P['vIdx'], P['STRT'])
NAME2ID = {n: i for n, i, c in FUNCS}
NAME2OFF = {n: c for n, i, c in FUNCS}
MSG = NAME2ID['_ms_message']

def walk_from(pc0):
    ST = []
    pc = pc0
    out = []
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
        if op in (45, 4, 3) and par == MSG:
            if ST:
                ST.pop()
            idx = (ST[-1] if ST else 0) & 2147483647
            ST.clear()
            ST.append(0)
            out.append(idx)
        pc += sz
    return out
ids = walk_from(NAME2OFF['maliescenario'])
print('messages from maliescenario:', len(ids), 'distinct:', len(set(ids)), 'table:', len(vIdx))
missing = set(range(len(vIdx))) - set(ids)
print('unreferenced string indices:', len(missing), sorted(missing)[:20])
allids = set()
for n, i, c in FUNCS:
    try:
        allids.update(walk_from(c))
    except Exception:
        pass
print('union over ALL funcs:', len(allids), 'missing vs table:', len(set(range(len(vIdx))) - allids))
