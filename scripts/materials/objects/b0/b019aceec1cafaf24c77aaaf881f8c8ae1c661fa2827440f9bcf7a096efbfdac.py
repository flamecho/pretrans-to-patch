raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
from capstone import *
d = open('iso/SYSDIR/BOOT.BIN', 'rb').read()
BASE_OFF = 84
md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 + CS_MODE_LITTLE_ENDIAN)
start = int(sys.argv[1], 0)
length = int(sys.argv[2], 0) if len(sys.argv) > 2 else 512
start -= start % 4
code = d[start:start + length]
for ins in md.disasm(code, start - BASE_OFF):
    print('%08x  %-8s %s' % (ins.address, ins.mnemonic, ins.op_str))
