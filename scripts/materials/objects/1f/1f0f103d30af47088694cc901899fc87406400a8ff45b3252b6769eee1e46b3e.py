raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
from capstone import *
im = (WORK / 'main.flat').read_bytes()
d = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
d.skipdata = True
for a, b in ((465232, 465280), (465528, 466000), (487168, 487600)):
    for ins in d.disasm(im[a:b], a):
        print(hex(ins.address), ins.mnemonic, ins.op_str)
