raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
from capstone import *
from a64_refs import signed
import struct
im = (WORK / 'main.flat').read_bytes()
sz = struct.unpack_from('<I', (WORK / 'main').read_bytes(), 24)[0]
d = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
d.skipdata = True
for fn in (421520, 421776, 421792):
    print('FUNCTION', hex(fn))
    for z in d.disasm(im[fn:fn + 140], fn):
        print(hex(z.address), z.mnemonic, z.op_str)
from collections import Counter
allrows = load(WORK / 'surface_discovery/gbnl_values.json')
for k in ('dbLibMusic_01', 'dbDictionary_01'):
    v = [r for r in allrows if k in r['file']]
    print(k, len(v), v[:6])
