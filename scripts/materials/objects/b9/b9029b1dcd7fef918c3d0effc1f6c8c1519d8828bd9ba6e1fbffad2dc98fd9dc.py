raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import struct
import json
import sys
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_a351424df0'))
data = (WORK / 'original/EBOOT.elf').read_bytes()[192:]

def refs(start, end):
    found = []
    hi = {}
    for pc in range(0, 576512, 4):
        w = struct.unpack_from('<I', data, pc)[0]
        op, rs, rt, imm = (w >> 26, w >> 21 & 31, w >> 16 & 31, w & 65535)
        simm = imm if imm < 32768 else imm - 65536
        if op == 15:
            hi[rt] = (imm << 16, pc)
        elif rs in hi and op in (9, 13, 32, 33, 35, 36, 37, 40, 41, 43, 49, 57):
            val = hi[rs][0] + (imm if op == 13 else simm) & 4294967295
            if start <= val < end:
                found.append({'pc': hex(pc), 'hi_pc': hex(hi[rs][1]), 'address': hex(val), 'opcode': op})
            if op in (9, 13):
                hi[rt] = (val, pc)
    return found

def dump(start, size):
    lines = (REPORT / 'native-disassembly.txt').read_text(encoding='utf-8').splitlines()
    return '\n'.join((x for x in lines if start <= int(x[:8], 16) < start + size))
if __name__ == '__main__':
    mode = sys.argv[1]
    start = int(sys.argv[2], 0)
    end = int(sys.argv[3], 0)
    if mode == 'refs':
        print(json.dumps(refs(start, end), indent=2))
    else:
        print(dump(start, end))
