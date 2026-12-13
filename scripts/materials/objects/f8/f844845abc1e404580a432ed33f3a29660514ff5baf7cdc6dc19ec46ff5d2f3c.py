raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
from capstone import *
im = (WORK / 'main.flat').read_bytes()
d = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
d.skipdata = True
ins = list(d.disasm(im[450304:469760], 450304))
for i, x in enumerate(ins):
    if x.mnemonic == 'bl' and x.op_str.startswith('#0xf7'):
        print(hex(x.address), x.op_str, ' '.join((z.mnemonic + ' ' + z.op_str for z in ins[max(0, i - 5):i])))
