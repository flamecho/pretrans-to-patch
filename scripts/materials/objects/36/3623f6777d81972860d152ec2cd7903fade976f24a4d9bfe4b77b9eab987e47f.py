raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
from capstone import *
im = (WORK / 'main.flat').read_bytes()
d = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
d.skipdata = True
ins = list(d.disasm(im[450304:491008], 450304))
for i, x in enumerate(ins):
    if x.mnemonic == 'ldr' and x.op_str in ('x0, [x19, #0x18]', 'x0, [x19, #0x60]', 'x0, [x19, #0xc0]'):
        print('TEXT')
        for z in ins[max(0, i - 7):i + 13]:
            print(hex(z.address), z.mnemonic, z.op_str)
