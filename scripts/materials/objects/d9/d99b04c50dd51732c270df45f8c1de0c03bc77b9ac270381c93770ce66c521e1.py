raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import capstone, struct, sys
e = open('PSP_GAME/SYSDIR/BOOT.BIN', 'rb').read()
phoff, = struct.unpack_from('<I', e, 28)
n, = struct.unpack_from('<H', e, 44)
segs = []
for i in range(n):
    o = phoff + i * 32
    t, off, va, pa, fs, ms, fl, al = struct.unpack_from('<8I', e, o)
    segs.append((t, off, va, fs))
    if t == 1:
        print('PT_LOAD off %#x va %#x filesz %#x' % (off, va, fs))
md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 + capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = False
target = 1716204
lo, hi = (segs[0][1], segs[0][1] + segs[0][3])

def va2off(v):
    for t, off, va, fs in segs:
        if t == 1 and va <= v < va + fs:
            return off + (v - va)
    return None
hits = []
for i in range(lo, hi, 4):
    w, = struct.unpack_from('<I', e, i)
    op = w >> 26
    if op == 15:
        rt = w >> 16 & 31
        imm = w & 65535
        if imm == 6703:
            for j in range(1, 4):
                w2, = struct.unpack_from('<I', e, i + j * 4)
                if w2 >> 26 == 9 and w2 >> 21 & 31 == rt:
                    im2 = w2 & 65535
                    v = (imm << 16) + ((im2 ^ 32768) - 32768)
                    if v == target:
                        hits.append((i, i + j * 4))
print('hits', [hex(h[0]) for h in hits])
