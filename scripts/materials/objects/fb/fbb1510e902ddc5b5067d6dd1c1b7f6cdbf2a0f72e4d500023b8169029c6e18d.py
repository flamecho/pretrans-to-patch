raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
from capstone import *
im = (WORK / 'main.flat').read_bytes()
d = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
d.skipdata = True
for a, b in ((450560, 467200), (479232, 489984)):
    ins = list(d.disasm(im[a:b], a))
    for i, x in enumerate(ins):
        if x.mnemonic == 'bl' and x.op_str == '#0x359d0':
            print('CREATE')
            for z in ins[max(0, i - 26):i + 5]:
                print(hex(z.address), z.mnemonic, z.op_str)
