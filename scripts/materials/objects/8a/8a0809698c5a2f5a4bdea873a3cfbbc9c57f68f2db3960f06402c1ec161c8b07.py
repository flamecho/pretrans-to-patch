raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys, pickle
EXEC = _ptp_config.value('input_bd31f6ade3')
d = open(EXEC, 'rb').read()
N = len(d)

def u32_at(o):
    return struct.unpack_from('<I', d, o)[0]
o = 0
varCount = u32_at(o)
o += 4

def skip_getnext(o):
    f = u32_at(o)
    o += 4
    while f:
        o += 4
        f = u32_at(o)
        o += 4
    return o
for _ in range(varCount):
    sz = u32_at(o)
    o += 4 + (sz & 2147483647)
    o = skip_getnext(o)
    o += 16
o += 4
funcCount = u32_at(o)
o += 4
FUNCS = []
for _ in range(funcCount):
    sz = u32_at(o)
    o += 4
    nm = d[o:o + (sz & 2147483647)].decode('utf-16-le', 'replace').rstrip('\x00')
    o += sz & 2147483647
    fid = u32_at(o)
    res = u32_at(o + 4)
    coff = u32_at(o + 8)
    o += 12
    FUNCS.append((nm, fid, coff))
labelCount = u32_at(o)
o += 4
for _ in range(labelCount):
    sz = u32_at(o)
    o += 4 + (sz & 2147483647) + 4
dataSize = u32_at(o)
o += 4
VM_DATA = d[o:o + dataSize]
o += dataSize
codeSize = u32_at(o)
o += 4
VM_CODE = d[o:o + codeSize]
o += codeSize
unkSize = u32_at(o)
o += 4
assert unkSize * 8 <= N - o, 'unexpected compressed strtable'
cntStrIndex = unkSize
vStrIndex = [struct.unpack_from('<II', d, o + i * 8) for i in range(cntStrIndex)]
o += cntStrIndex * 8
szStrTable = u32_at(o)
o += 4
pStrTable = d[o:o + szStrTable]
print('funcs=%d labels=%d VM_DATA=%d VM_CODE=%d strs=%d strtab=%d' % (len(FUNCS), labelCount, dataSize, codeSize, cntStrIndex, szStrTable))
NAME2ID = {n: i for n, i, c in FUNCS}
NAME2OFF = {n: c for n, i, c in FUNCS}

def get_string(i):
    off, ln = vStrIndex[i]
    return pStrTable[off:off + ln].decode('utf-16-le', 'replace')

def vm_str(off):
    e = VM_DATA.find(b'\x00\x00', off)
    if e < 0:
        e = min(len(VM_DATA), off + 4096)
    return VM_DATA[off:e].decode('utf-16-le', 'replace')
MSG_ID = NAME2ID['_ms_message']
NAME_ID = NAME2ID['MALIE_NAME']
TAG_ID = NAME2ID['tag']
LABLE_ID = NAME2ID['MALIE_LABLE']
FLSM_ID = NAME2ID['FrameLayer_SendMessage']
RES_ID = NAME2ID['System_GetResult']
STACK = []
pc = NAME2OFF['maliescenario']
last_off = None
messages = []
n_instr = 0
while pc < len(VM_CODE):
    op = VM_CODE[pc]
    if op == 51:
        break
    i = pc + 1
    sz = 1
    par = None
    pushval = None
    if op <= 2:
        par = struct.unpack_from('<I', VM_CODE, i)[0]
        sz = 5
    elif op == 3:
        par = struct.unpack_from('<I', VM_CODE, i)[0]
        sz = 6
    elif op == 4:
        par = VM_CODE[i]
        sz = 3
    elif op == 5:
        pass
    elif op == 6:
        pass
    elif op == 7:
        if STACK:
            STACK.pop()
    elif op == 8 or op == 13:
        par = struct.unpack_from('<I', VM_CODE, i)[0]
        sz = 5
        pushval = par | 2147483648
    elif op == 9:
        par = VM_CODE[i]
        sz = 2
        last_off = par
        pushval = par + 268435456
    elif op == 10:
        par = struct.unpack_from('<H', VM_CODE, i)[0]
        sz = 3
        last_off = par
        pushval = par + 268435456
    elif op == 12:
        par = struct.unpack_from('<I', VM_CODE, i)[0]
        sz = 5
        last_off = par
        pushval = par + 268435456
    elif op == 11 or op == 16:
        pass
    elif op == 14:
        if STACK:
            STACK.pop()
    elif op == 15:
        pushval = 2147483648
    elif op == 17:
        par = VM_CODE[i]
        sz = 2
        pushval = par | 2147483648
    elif op == 18:
        pass
    elif op == 19:
        pass
    elif op in (20, 21, 22, 23, 24, 25, 26, 27, 30, 31, 33, 34, 35, 36, 37, 38, 40):
        if STACK:
            STACK.pop()
    elif op in (28, 29, 32, 39, 41, 42, 43, 44, 46, 47, 48):
        pass
    elif op == 45:
        par = struct.unpack_from('<I', VM_CODE, i)[0]
        sz = 5
        pushval = 2147483648
    elif op == 49:
        par = struct.unpack_from('<I', VM_CODE, i)[0]
        sz = 5
    elif op == 50:
        par = VM_CODE[i]
        sz = 2
    else:
        pass
    if pushval is not None:
        STACK.append(pushval)
    if op in (45, 4, 3):
        if par == MSG_ID:
            if STACK:
                STACK.pop()
            idx = (STACK[-1] if STACK else 0) & 2147483647
            STACK.clear()
            STACK.append(0)
            messages.append(('msg', idx, None))
        elif par == NAME_ID:
            messages.append(('name', None, vm_str(last_off) if last_off is not None else ''))
        elif par == TAG_ID:
            messages.append(('tag', None, vm_str(last_off) if last_off is not None else ''))
        elif par == LABLE_ID:
            pass
        elif par == FLSM_ID:
            if len(STACK) > 4:
                for _ in range(4):
                    STACK.pop()
    pc += sz
    n_instr += 1
print('instructions:', n_instr, 'pc end', hex(pc))
msgs = [m for m in messages if m[0] == 'msg']
print('messages:', len(msgs), 'events:', len(messages))
oob = [m for m in msgs if not 0 <= m[1] < cntStrIndex]
print('oob idx:', len(oob))
lens = [len(get_string(m[1])) for m in msgs]
print('total msg chars:', sum(lens), 'empty:', sum((1 for l in lens if l == 0)))
cn = ''
for i, m in enumerate(messages):
    if m[0] == 'name':
        cn = m[2]
    elif m[0] == 'msg':
        messages[i] = ('msg', m[1], cn)
pickle.dump(messages, open('messages.pkl', 'wb'))
pickle.dump({'cntStrIndex': cntStrIndex, 'vStrIndex': vStrIndex, 'pStrTable': pStrTable, 'VM_DATA': VM_DATA, 'VM_CODE': VM_CODE}, open('parsed.pkl', 'wb'))
for i, m in enumerate(messages[:70]):
    if m[0] == 'msg':
        print(f'[{i}] MSG idx={m[1]} name={m[2]!r} :: {get_string(m[1])[:110]!r}')
    elif m[0] == 'tag':
        print(f'[{i}] tag {m[2][:80]!r}')
    else:
        print(f'[{i}] name {m[2]!r}')
