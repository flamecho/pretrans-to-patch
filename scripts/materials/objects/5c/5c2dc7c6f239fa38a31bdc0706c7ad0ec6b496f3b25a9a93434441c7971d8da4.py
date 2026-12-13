raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
from capstone import *
im = (WORK / 'main.flat').read_bytes()
d = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
d.skipdata = True
ins = list(d.disasm(im[450304:491008], 450304))
for i, x in enumerate(ins):
    if x.mnemonic == 'str' and x.op_str in ('x0, [x19, #0x18]', 'x0, [x19, #0x60]', 'x0, [x20, #0x18]', 'x0, [x20, #0x60]'):
        print('CREATE', x.op_str)
        for z in ins[max(0, i - 32):i + 3]:
            print(hex(z.address), z.mnemonic, z.op_str)
