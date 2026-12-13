"""Project-local, read-only reference and A64 range explorer."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import sys
import struct
import re
import json
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK.parent / 'tools')]
from a64_refs import refs
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
flat = (WORK / 'main.flat').read_bytes()
text_size = struct.unpack_from('<I', (WORK / 'main').read_bytes(), 24)[0]
decoder = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
if __name__ == '__main__':
    lookups = refs(flat, text_size)
    for query in sys.argv[1:]:
        if ':' in query and re.fullmatch('[0-9a-f]+:[0-9a-f]+', query):
            left, right = (int(s, 16) for s in query.split(':'))
            for ins in decoder.disasm(flat[left:right], left):
                print(f'{ins.address:08x}  {ins.mnemonic:9s} {ins.op_str}')
        elif query.startswith('bl='):
            target = int(query[3:], 16)
            result = []
            for pos in range(0, text_size, 4):
                word = struct.unpack_from('<I', flat, pos)[0]
                if word >> 26 == 37:
                    offset = word & 67108863
                    if offset & 33554432:
                        offset -= 67108864
                    if pos + offset * 4 == target:
                        result.append(hex(pos))
            print(query, result)
        else:
            for match in list(re.finditer(re.escape(query.encode('utf-8')), flat))[:50]:
                start = flat.rfind(b'\x00', 0, match.start()) + 1
                end = flat.find(b'\x00', match.start())
                uses = [(hex(p), hex(t)) for p, t in lookups.items() if start <= t <= end]
                print(query, hex(start), repr(flat[start:end].decode('utf-8', errors='replace')), uses)
