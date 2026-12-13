"""在 BOOT.BIN 中找 lui/addiu 组成的目标地址（字符串 xref）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
d = open('PSP_GAME/SYSDIR/BOOT.BIN', 'rb').read()
seg_off, seg_va, seg_sz = (96, 0, 1731312)
md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
lo = int(sys.argv[1], 16) if len(sys.argv) > 1 else 1716224
hi = int(sys.argv[2], 16) if len(sys.argv) > 2 else 1716480
code = d[seg_off:seg_off + seg_sz]
ins = list(md.disasm(code, seg_va))
lui = {}
for i, a in enumerate(ins):
    if a.mnemonic == 'lui':
        try:
            rt, imm = a.op_str.replace(' ', '').split(',')
            lui[rt] = (int(imm, 16) << 16, a.address)
        except Exception:
            pass
    elif a.mnemonic in ('addiu', 'ori') and len(lui) and (a.address - 4 * 8 < max((v[1] for v in lui.values()))):
        ops = a.op_str.replace(' ', '').split(',')
        if len(ops) != 3:
            continue
        rd, rs, imm = ops
        if rs in lui and imm.lstrip('-').isdigit() is False:
            base = lui[rs][0]
            try:
                val = base + int(imm, 16)
            except Exception:
                continue
            if lo <= val < hi:
                print('xref %#x -> %#x  (%s %s)' % (a.address, val, a.mnemonic, a.op_str))
