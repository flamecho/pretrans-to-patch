raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
from capstone import *
from collections import Counter
im = (WORK / 'main.flat').read_bytes()
d = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
d.skipdata = True
ins = list(d.disasm(im[450304:469760], 450304))
print(Counter((x.op_str for x in ins if x.mnemonic == 'bl')).most_common(55))
