raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
d = open('PSP_GAME/SYSDIR/BOOT.BIN', 'rb').read()
seg_off, seg_va, seg_sz = (96, 0, 1731312)
md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
lo = int(sys.argv[1], 16)
hi = int(sys.argv[2], 16)
ins = list(md.disasm(d[seg_off:seg_off + seg_sz], seg_va))
up = {}
for a in ins:
    ops = a.op_str.replace(' ', '').split(',')
    if a.mnemonic == 'lui' and len(ops) == 2:
        try:
            up[ops[0]] = int(ops[1], 16) << 16
        except Exception:
            up.pop(ops[0], None)
        continue
    if a.mnemonic in ('addiu', 'ori', 'addi') and len(ops) == 3 and (ops[1] in up):
        try:
            imm = int(ops[2], 16) if not ops[2].startswith('-') else -int(ops[2][1:], 16)
        except Exception:
            continue
        val = up[ops[1]] + imm
        if lo <= val < hi:
            print('xref %#x -> %#x  %s %s' % (a.address, val, a.mnemonic, a.op_str))
    if a.mnemonic not in ('nop', 'move') and a.mnemonic in ('jal', 'j', 'jr', 'lw', 'sw', 'lb', 'lbu', 'lh', 'lhu', 'sb', 'sh', 'beq', 'bne', 'beqz', 'bnez'):
        for r in list(up):
            if r in a.op_str:
                up.pop(r, None)
