"""Read-only MIPS analysis output scoped to native font consumers."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import struct
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent / 'pydeps'))
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
WORK = Path(__file__).resolve().parent
DATA = (WORK / 'source/EBOOT.ELF').read_bytes()
MD = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
FILE_BASE = 160

def disasm(start, end):
    return '\n'.join((f'{x.address:08x}: {x.mnemonic:9s} {x.op_str}' for x in MD.disasm(DATA[start + FILE_BASE:end + FILE_BASE], start)))

def main():
    out = []
    for text in (b'LibForPSP/source/Graphic/Font.cpp', b'pack/font.bin', b'small.hfd', b'middle.hfd', b'LibForPSP/source/Lzss.cpp'):
        address = DATA.index(text) - FILE_BASE
        low = address & 65535
        hits = []
        for offset in range(FILE_BASE, 917504, 4):
            word = struct.unpack_from('<I', DATA, offset)[0]
            if word & 65535 == low and word >> 26 in (9, 13, 35):
                hits.append(offset - FILE_BASE)
        out.append(f'\nSTRING {text!r} VA={address:x}, xrefs={hits}\n')
        for hit in hits:
            out.append(disasm(max(hit - 96, 0), hit + 128))
    target = WORK / 'font_code_xrefs.txt'
    target.write_text('\n'.join(out), encoding='utf-8')
    print('\n'.join(out))
if __name__ == '__main__':
    main()
