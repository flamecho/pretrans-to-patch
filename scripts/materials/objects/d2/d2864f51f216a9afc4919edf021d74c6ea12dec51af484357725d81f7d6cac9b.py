raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
from capstone import *
from a64_refs import signed
import struct
im = (WORK / 'main.flat').read_bytes()
sz = struct.unpack_from('<I', (WORK / 'main').read_bytes(), 24)[0]
d = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
for a, b in ((422384, 422512), (422992, 423152), (424864, 425024)):
    for ins in d.disasm(im[a:b], a):
        print(hex(ins.address), ins.mnemonic, ins.op_str)
for at in range(0, sz, 4):
    w = struct.unpack_from('<I', im, at)[0]
    if w & 4227858432 == 2483027968 and at + (signed(w & 67108863, 26) << 2) in (422448, 422464, 423056, 423072, 424864):
        print('DISPLAY', hex(at))
        for ins in d.disasm(im[at - 48:at + 120], at - 48):
            print(hex(ins.address), ins.mnemonic, ins.op_str)
