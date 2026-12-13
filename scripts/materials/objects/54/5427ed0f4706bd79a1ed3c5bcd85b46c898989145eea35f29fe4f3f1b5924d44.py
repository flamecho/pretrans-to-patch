raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
OPLEN = {}
for o in (1, 4, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 20, 23, 24, 25, 26, 28, 29, 30, 32, 33, 34, 39, 40, 41, 42, 43, 44, 45, 47, 18, 55, 56, 57, 59, 60, 61, 62, 64, 68, 71, 77, 78, 79):
    OPLEN[o] = 0
for o in (2, 3, 50, 52):
    OPLEN[o] = 1
for o in (38, 49, 51, 76):
    OPLEN[o] = 2
for o in (48, 54, 63):
    OPLEN[o] = 4
OPLEN[6] = 8

def blocks(b):
    p = 16
    out = {}
    while p + 8 <= len(b):
        t = b[p:p + 4]
        sz = struct.unpack_from('<I', b, p + 4)[0]
        if sz <= 0:
            break
        out[t] = (p, sz)
        p += sz
    return out

def code_of(b, bl, skip=20):
    p, sz = bl[b'CODE']
    return b[p + skip:p + sz]

def dis(code, start=0):
    ins = []
    i = start
    while i < len(code):
        if code[i] != 195:
            ins.append((i, None, bytes([code[i]])))
            i += 1
            continue
        op = code[i + 1]
        L = OPLEN.get(op)
        if L is None:
            ins.append((i, None, code[i:i + 2]))
            i += 2
            continue
        ins.append((i, op, code[i + 2:i + 2 + L]))
        i += 2 + L
    return ins

def txt(ins, i):
    off, op, opv = ins[i]
    if op is None:
        return '%06x: ?? %s' % (off, opv.hex())
    s = '%06x: %02x' % (off, op)
    if opv:
        v = int.from_bytes(opv, 'little')
        s += ' %s  [%d]' % (opv.hex(), v)
    return s
