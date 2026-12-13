raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import sys
import struct
import re
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK.parent / 'tools')]
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from a64_refs import refs
flat = (WORK / 'main.flat').read_bytes()
decoder = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
size = struct.unpack_from('<I', (WORK / 'main').read_bytes(), 24)[0]
needles = [3350364, 3348842]
for needle in needles:
    addresses = [m.start() for m in re.finditer(re.escape(struct.pack('<Q', needle)), flat)]
    for address in addresses:
        print('RTTI', hex(needle), hex(address), [hex(x) for x in struct.unpack_from('<5Q', flat, address - 8)])
        for m in re.finditer(re.escape(struct.pack('<Q', address - 8)), flat):
            print('VTABLE', hex(m.start()), [hex(x) for x in struct.unpack_from('<15Q', flat, m.start() - 8)])
lookups = refs(flat, size)
for position, target in lookups.items():
    if target != 554274128:
        continue
    if not (1482752 <= position <= 1638400 or position >= 3080192):
        continue
    print('DEFINE CONSUMER', hex(position))
    for ins in decoder.disasm(flat[position:position + 112], position):
        print(f'{ins.address:08x} {ins.mnemonic:9s} {ins.op_str}')
