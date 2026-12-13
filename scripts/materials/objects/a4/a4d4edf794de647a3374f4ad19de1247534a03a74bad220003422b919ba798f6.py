raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import sys
import struct
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK / 'pydeps'))
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
flat = (WORK / 'main.flat').read_bytes()
decoder = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
need = set((int(s, 16) for s in sys.argv[1:]))
for p in range(0, 3224432, 4):
    word = struct.unpack_from('<I', flat, p)[0]
    if word & 2139095040 == 1384120320 and word >> 5 & 65535 in need:
        print('MATCH', hex(p))
        for ins in decoder.disasm(flat[max(0, p - 12):p + 44], max(0, p - 12)):
            print(hex(ins.address), ins.mnemonic, ins.op_str)
