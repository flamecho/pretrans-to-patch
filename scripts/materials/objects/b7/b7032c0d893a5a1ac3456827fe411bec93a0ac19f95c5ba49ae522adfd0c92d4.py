raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import capstone, sys
e = open('PSP_GAME/SYSDIR/BOOT.BIN', 'rb').read()
md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 + capstone.CS_MODE_LITTLE_ENDIAN)

def off(v):
    return v + 96
a = int(sys.argv[1], 16)
n = int(sys.argv[2], 16)
code = e[off(a):off(a) + n]
for i in md.disasm(code, a):
    print('%06x  %-24s %s %s' % (i.address, ' '.join(('%02x' % b for b in i.bytes)), i.mnemonic, i.op_str))
