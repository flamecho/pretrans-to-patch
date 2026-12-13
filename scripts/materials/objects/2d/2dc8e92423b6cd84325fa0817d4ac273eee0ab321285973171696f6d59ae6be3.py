raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
from capstone import *
from a64_refs import signed
import struct
im = (WORK / 'main.flat').read_bytes()
sz = struct.unpack_from('<I', (WORK / 'main').read_bytes(), 24)[0]
d = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
for at in range(0, sz, 4):
    w = struct.unpack_from('<I', im, at)[0]
    if w & 4227858432 == 2483027968 and at + (signed(w & 67108863, 26) << 2) == 418608:
        ins = list(d.disasm(im[max(0, at - 28):at + 48], max(0, at - 28)))
        print('CALL', hex(at), ' '.join((f'{i.address:x}:{i.mnemonic} {i.op_str}' for i in ins)))
