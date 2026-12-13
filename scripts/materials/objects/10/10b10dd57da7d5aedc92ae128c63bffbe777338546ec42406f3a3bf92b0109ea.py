raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
from capstone import *
im = (WORK / 'main.flat').read_bytes()
d = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
for a, b in ((467328, 468208), (490112, 490720), (669108, 669456)):
    for ins in d.disasm(im[a:b], a):
        print(hex(ins.address), ins.mnemonic, ins.op_str)
