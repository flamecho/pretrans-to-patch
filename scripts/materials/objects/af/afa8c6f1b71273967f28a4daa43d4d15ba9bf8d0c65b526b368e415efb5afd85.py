"""Read-only bounded native listings and direct-call/string leads."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import struct
import sys
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
WORK = Path(__file__).resolve().parent.parent
ELF = (WORK / 'original/EBOOT.ELF').read_bytes()
CODE = ELF[192:192 + 3159940]
MD = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
MD.skipdata = True

def listing(start, end):
    return '\n'.join((f'{i.address:08x} {i.mnemonic} {i.op_str}' for i in MD.disasm(CODE[start:end], start)))

def calls(target):
    pattern = struct.pack('<I', 201326592 | target // 4)
    return [i for i in range(0, len(CODE) - 3, 4) if CODE[i:i + 4] == pattern]
if __name__ == '__main__':
    if sys.argv[1] == 'range':
        print(listing(int(sys.argv[2], 16), int(sys.argv[3], 16)))
    elif sys.argv[1] == 'calls':
        for target in sys.argv[2:]:
            points = calls(int(target, 16))
            print(target, ':', ' '.join((f'{i:x}' for i in points)))
    elif sys.argv[1] == 'strings':
        for word in sys.argv[2:]:
            data = word.encode('cp932')
            start = CODE.find(data)
            while start >= 0:
                hi = start + 32768 >> 16 & 65535
                lo = start & 65535
                print(word, hex(start))
                for at in range(0, 1961984, 4):
                    ins = struct.unpack_from('<I', CODE, at)[0]
                    if ins >> 26 == 15 and ins & 65535 == hi:
                        reg = ins >> 16 & 31
                        for next_at in range(at + 4, min(at + 24, len(CODE)), 4):
                            other = struct.unpack_from('<I', CODE, next_at)[0]
                            if other >> 26 == 9 and other & 65535 == lo and (other >> 21 & 31 == reg):
                                print(listing(max(0, at - 12), next_at + 20))
                start = CODE.find(data, start + 1)
