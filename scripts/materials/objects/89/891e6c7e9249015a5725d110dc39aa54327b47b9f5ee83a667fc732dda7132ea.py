raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys, os
EXEC = _ptp_config.value('input_8947cab989')
d = open(EXEC, 'rb').read()
N = len(d)

class R:

    def __init__(s, b, o=0):
        s.b = b
        s.o = o

    def u32(s):
        v = struct.unpack_from('<I', s.b, s.o)[0]
        s.o += 4
        return v

    def u16(s):
        v = struct.unpack_from('<H', s.b, s.o)[0]
        s.o += 2
        return v

    def raw(s, n):
        v = s.b[s.o:s.o + n]
        s.o += n
        return v

    def wstr(s, n):
        return s.raw(n).decode('utf-16-le', 'replace')
r = R(d)
varCount = r.u32()
print('varCount', varCount)

def getnext(r):
    flag = r.u32()
    if flag:
        r.o += 4
        getnext(r)
for _ in range(varCount):
    sz = r.u32()
    name = r.wstr(sz & 2147483647)
    getnext(r)
    r.o += 16
print('after vars, offset', hex(r.o))
skip1 = r.u32()
print('skip1', hex(skip1))
funcCount = r.u32()
print('funcCount', funcCount)
funcs = []
for _ in range(funcCount):
    sz = r.u32()
    name = r.wstr(sz & 2147483647)
    fid = r.u32()
    res0 = r.u32()
    coff = r.u32()
    funcs.append((fid, name, coff, res0))
print('after funcs', hex(r.o))
labelCount = r.u32()
print('labelCount', labelCount)
labels = []
for _ in range(labelCount):
    sz = r.u32()
    name = r.wstr(sz & 2147483647)
    coff = r.u32()
    labels.append((name, coff))
print('after labels', hex(r.o))
dataSize = r.u32()
print('VM_DATA size', dataSize, hex(dataSize))
data_off = r.o
r.o += dataSize
codeSize = r.u32()
print('VM_CODE size', codeSize, hex(codeSize))
code_off = r.o
r.o += codeSize
print('strsection offset', hex(r.o))
unkSize = r.u32()
print('unkSize', unkSize, hex(unkSize))
remaining = N - r.o
print('remaining', remaining)
if unkSize * 8 > remaining:
    print('>>> compressed/crypted strtable variant')
    r.o += unkSize
    cntStrIndex = r.u32()
    print('cntStrIndex', cntStrIndex)
else:
    print('>>> normal strtable')
    cntStrIndex = unkSize
    strInfo_off = r.o
    r.o += cntStrIndex * 8
    szStrTable = r.u32()
    pStr_off = r.o
    print('cntStrIndex', cntStrIndex, 'szStrTable', szStrTable, hex(szStrTable), 'expected end', hex(r.o + szStrTable), 'file', hex(N))
S = {n: c for i, n, c, rs in funcs}
for k in ['maliescenario', '_ms_message', 'MALIE_NAME', 'MALIE_LABLE', 'tag', 'FrameLayer_SendMessage', 'System_GetResult', 'MALIE_END']:
    print('func', k, '->', S.get(k))
import re
print('total funcs', len(funcs))
for i, (fid, name, coff, res0) in enumerate(funcs[:50]):
    print(f'  {fid:4d} {coff:08x} {name}')
