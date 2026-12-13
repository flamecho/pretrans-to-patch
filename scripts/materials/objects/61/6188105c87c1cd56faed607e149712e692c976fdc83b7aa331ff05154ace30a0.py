"""在 BOOT.BIN 里定位「按位取 flag」的解压循环（andi 1 + srl 1 + 分支）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
d = open('PSP_GAME/SYSDIR/BOOT.BIN', 'rb').read()
phoff = struct.unpack_from('<I', d, 28)[0]
phnum = struct.unpack_from('<H', d, 44)[0]
segs = []
for i in range(phnum):
    o = phoff + i * 32
    p_type, p_off, p_vaddr, p_paddr, p_filesz, p_memsz = struct.unpack_from('<IIIIII', d, o)
    if p_type == 1:
        segs.append((p_vaddr, p_off, p_filesz))
print('segments:', [(hex(a), hex(b), hex(c)) for a, b, c in segs])

def v2o(v):
    for va, off, sz in segs:
        if va <= v < va + sz:
            return off + (v - va)
    return None
md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
md.detail = True
hits = []
for va, off, sz in segs:
    code = d[off:off + sz]
    insns = list(md.disasm(code, va))
    for i in range(len(insns) - 4):
        a = insns[i]
        if a.mnemonic != 'andi':
            continue
        ops = a.op_str.replace(' ', '').split(',')
        if len(ops) != 3 or ops[2] != '1':
            continue
        b, c = (insns[i + 1], insns[i + 2])
        if b.mnemonic in ('srl', 'sra') and b.op_str.replace(' ', '').endswith(',1'):
            for j in range(i + 1, min(i + 8, len(insns))):
                if insns[j].mnemonic in ('beqz', 'bnez', 'bltz', 'bgez', 'beq', 'bne'):
                    hits.append((a.address, insns[j].address))
                    break
print('candidates:', len(hits))
for h in hits[:20]:
    print('  flag-scan @', hex(h[0]), 'branch', hex(h[1]))
