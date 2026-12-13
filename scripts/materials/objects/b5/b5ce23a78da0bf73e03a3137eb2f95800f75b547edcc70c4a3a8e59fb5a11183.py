raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
from a64_refs import refs
from capstone import *
import struct
im = (WORK / 'main.flat').read_bytes()
sz = struct.unpack_from('<I', (WORK / 'main').read_bytes(), 24)[0]
xr = refs(im, sz)
d = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
for at, val in xr.items():
    if not 3027200 <= val < 3027632:
        continue
    print('BASE', hex(at), hex(val))
    for ins in d.disasm(im[at - 16:at + 164], at - 16):
        print(hex(ins.address), ins.mnemonic, ins.op_str)
