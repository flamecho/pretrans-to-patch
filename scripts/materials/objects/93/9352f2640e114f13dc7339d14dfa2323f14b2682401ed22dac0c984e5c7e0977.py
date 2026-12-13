"""反汇编 maliescenario 片段，列出调用序列与字符串参数。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct
sys.path.insert(0, _ptp_config.value('input_98cd17cd0b'))
from malie_extract import parse_exec
P = parse_exec(open(_ptp_config.value('input_c48933847c'), 'rb').read()[4926552:])
FUNCS, VM_DATA, VM_CODE, vIdx, STRT = (P['FUNCS'], P['VM_DATA'], P['VM_CODE'], P['vIdx'], P['STRT'])
ID2N = {i: n for n, i, c in FUNCS}
NAME2ID = {n: i for n, i, c in FUNCS}

def gs(i):
    off, ln = vIdx[i]
    return STRT[off:off + ln].decode('utf-16-le', 'replace')

def vs(off):
    e = VM_DATA.find(b'\x00\x00', off)
    if e < 0:
        e = min(len(VM_DATA), off + 4096)
    return VM_DATA[off:e].decode('utf-16-le', 'replace')
SKIP_AFTER = {1: 4, 2: 1, 3: 2, 4: 1, 5: 2, 6: 2}
POP = (20, 21, 22, 23, 24, 25, 26, 27, 30, 31, 33, 34, 35, 36, 37, 38, 40)

def run(coff, limit, start_msg=0):
    pc = coff
    ST = []
    nmsg = 0
    log = []
    while pc < len(VM_CODE):
        op = VM_CODE[pc]
        if op == 51:
            break
        i = pc + 1
        sz = 1
        par = None
        push = None
        desc = ''
        if op <= 2:
            par = struct.unpack_from('<I', VM_CODE, i)[0]
            sz = 5
            desc = 'jmp/jcc %x' % par
        elif op == 3:
            par = struct.unpack_from('<I', VM_CODE, i)[0]
            sz = 6
            desc = 'call4 %s argc=%d' % (ID2N.get(par, hex(par)), VM_CODE[i + 4])
        elif op == 4:
            par = VM_CODE[i]
            sz = 3
            desc = 'call1 %s argc=%d' % (ID2N.get(par, hex(par)), VM_CODE[i + 1])
        elif op == 7:
            if ST:
                ST.pop()
            desc = 'pop'
        elif op in (8, 13):
            par = struct.unpack_from('<I', VM_CODE, i)[0]
            sz = 5
            push = par | 2147483648
            desc = 'pushI %d' % par
        elif op == 9:
            par = VM_CODE[i]
            sz = 2
            push = par
            desc = 'pushS1 %d %r' % (par, vs(par)[:40] if par < len(VM_DATA) else '')
        elif op == 10:
            par = struct.unpack_from('<H', VM_CODE, i)[0]
            sz = 3
            push = par
            desc = 'pushS2 %d %r' % (par, vs(par)[:40])
        elif op == 12:
            par = struct.unpack_from('<I', VM_CODE, i)[0]
            sz = 5
            push = par
            desc = 'pushS4 %d %r' % (par, vs(par)[:40])
        elif op == 14:
            if ST:
                ST.pop()
            desc = 'pop2'
        elif op == 15:
            push = 2147483648
            desc = 'pushNull'
        elif op == 17:
            par = VM_CODE[i]
            sz = 2
            push = par | 2147483648
            desc = 'pushB %d' % par
        elif op in POP:
            if ST:
                ST.pop()
            desc = 'op%02x' % op
        elif op == 45:
            par = struct.unpack_from('<I', VM_CODE, i)[0]
            sz = 5
            push = 2147483648
        elif op == 49:
            par = struct.unpack_from('<I', VM_CODE, i)[0]
            sz = 5
            desc = 'initStack %d' % par
        elif op == 50:
            par = VM_CODE[i]
            sz = 2
            desc = 'short %x' % par
        if op in (45, 4, 3) and par is not None:
            nm = ID2N.get(par, hex(par))
            args = ST[-1:] if ST else []
            desc = 'vcall %s' % nm if op == 45 else desc
            if nm not in ('tag',):
                log.append('%08x %-28s stack=%s' % (pc, desc, [hex(x) for x in ST[-3:]]))
        if push is not None:
            ST.append(push)
        if op in (45, 4, 3):
            if par == NAME2ID['_ms_message']:
                if ST:
                    ST.pop()
                idx = (ST[-1] if ST else 0) & 2147483647
                ST.clear()
                ST.append(0)
                nmsg += 1
                if nmsg >= start_msg and nmsg < start_msg + limit:
                    log.append('  >>> MSG#%d %r' % (nmsg, gs(idx)[:60]))
                if nmsg >= start_msg + limit:
                    break
            elif par in (NAME2ID['MALIE_NAME'], NAME2ID['tag'], NAME2ID['MALIE_LABLE']):
                pass
        pc += sz
    return log
if __name__ == '__main__':
    coff = {n: c for n, i, c in FUNCS}['maliescenario']
    st = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    print('\n'.join(run(coff, n, st)))
