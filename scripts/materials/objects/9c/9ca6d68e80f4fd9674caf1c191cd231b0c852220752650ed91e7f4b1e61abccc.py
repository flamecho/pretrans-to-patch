"""Read-only native diagnostics with correct PT_LOAD file/VA mapping."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import struct
import sys
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK / 'pydeps'))
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
DATA = (WORK / 'source/EBOOT.ELF').read_bytes()
PHOFF = struct.unpack_from('<I', DATA, 28)[0]
ENT, COUNT = struct.unpack_from('<HH', DATA, 42)
SEGMENTS = [struct.unpack_from('<8I', DATA, PHOFF + i * ENT) for i in range(COUNT)]
MD = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
MD.skipdata = True

def offset(va):
    for kind, off, addr, _, size, _, _, _ in SEGMENTS:
        if kind == 1 and addr <= va < addr + size:
            return off + va - addr
    raise ValueError(hex(va))

def dump(start, end):
    return '\n'.join((f'{i.address:08x}: {i.mnemonic:10s} {i.op_str}' for i in MD.disasm(DATA[offset(start):offset(end - 1) + 1], start)))

def main():
    if len(sys.argv) > 1:
        for pair in sys.argv[1:]:
            a, b = (int(x, 16) for x in pair.split(':'))
            print(dump(a, b))
    else:
        identity = struct.pack('<128H', *range(128))
        print('Identity table file offsets', [hex(i) for i in range(len(DATA)) if DATA.startswith(identity, i)])
        print('Expected table head', DATA[1419556:1419620].hex(' '))
        print(dump(188752, 188960))
        print(dump(821384, 821824))
        print(dump(822640, 822944))
if __name__ == '__main__':
    main()
