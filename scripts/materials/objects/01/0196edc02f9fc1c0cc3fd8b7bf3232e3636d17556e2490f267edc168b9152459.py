"""Reconstruct defined relocations and unwind-based function extents for analysis."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from bisect import bisect_right
from collections import Counter
import json
from pathlib import Path
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
HERE = Path(__file__).resolve().parent
RAW = (HERE / 'main.flat').read_bytes()
VIEW = bytearray(RAW)
MOD = struct.unpack_from('<I', RAW, 4)[0]
assert RAW[MOD:MOD + 4] == b'MOD0'
DYNAMIC = MOD + struct.unpack_from('<i', RAW, MOD + 4)[0]
TAGS = {}
for at in range(DYNAMIC, len(RAW) - 15, 16):
    key, value = struct.unpack_from('<QQ', RAW, at)
    if key == 0:
        break
    TAGS[key] = value
RELOCATIONS = []
for start, size in ((TAGS.get(7, 0), TAGS.get(8, 0)), (TAGS.get(23, 0), TAGS.get(2, 0))):
    for at in range(start, start + size, 24):
        offset, info, addend = struct.unpack_from('<QQq', RAW, at)
        kind = info & 4294967295
        symbol = info >> 32
        value = None
        if kind == 1027:
            value = addend
        elif kind in (257, 1025, 1026) and symbol:
            symbol_at = TAGS[6] + symbol * TAGS.get(11, 24)
            name, flags, other, section, address, extent = struct.unpack_from('<IBBHQQ', RAW, symbol_at)
            if section:
                value = address + addend
        if value is not None:
            assert 0 <= offset <= len(VIEW) - 8 and value >= 0
            struct.pack_into('<Q', VIEW, offset, value)
        RELOCATIONS.append({'field': offset, 'kind': kind, 'symbol': symbol, 'resolved': value})
UNWIND = MOD + struct.unpack_from('<i', RAW, MOD + 16)[0]
assert RAW[UNWIND:UNWIND + 4] == b'\x01\x1b\x03;'
NFUNCTIONS, = struct.unpack_from('<I', RAW, UNWIND + 8)
STARTS = [UNWIND + struct.unpack_from('<i', RAW, UNWIND + 12 + i * 8)[0] for i in range(NFUNCTIONS)]
assert STARTS == sorted(set(STARTS))
MD = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def function(pc):
    i = bisect_right(STARTS, pc) - 1
    return (STARTS[i], STARTS[i + 1] if i + 1 < len(STARTS) else 2052976)

def disassemble(start, end):
    return '\n'.join((f'{i.address:08x} {i.mnemonic:8} {i.op_str}' for i in MD.disasm(RAW[start:end], start)))

def got_refs(target):
    result = []
    for pc in range(0, 2052976, 4):
        word, = struct.unpack_from('<I', RAW, pc)
        if word & 2667577344 != 2415919104:
            continue
        imm = word >> 29 & 3 | (word >> 5 & 524287) << 2
        if imm & 1 << 20:
            imm -= 1 << 21
        page = (pc & ~4095) + imm * 4096
        register = word & 31
        for at in range(pc + 4, min(pc + 24, 2052976), 4):
            load, = struct.unpack_from('<I', RAW, at)
            if load & 4290772992 == 4181721088 and load >> 5 & 31 == register:
                address = page + (load >> 10 & 4095) * 8
                if address == target:
                    result.append({'pc': pc, 'load': at, 'function': function(pc)})
    return result
if __name__ == '__main__':
    refs = got_refs(4389416)
    functions = sorted({tuple(row['function']) for row in refs})
    report = []
    for start, end in functions:
        report.append(f'FUNCTION {start:#x}-{end:#x}\n' + disassemble(start, end))
    (HERE / 'reports/native_message_state_consumers.txt').write_text('\n\n'.join(report), encoding='utf-8')
    summary = {'defined_relocations_applied_to_analysis_view_only': sum((r['resolved'] is not None for r in RELOCATIONS)), 'relocation_kinds': dict(Counter((r['kind'] for r in RELOCATIONS))), 'unwind_functions': NFUNCTIONS, 'message_state_got': '0x42fa28', 'message_state_address': hex(struct.unpack_from('<Q', VIEW, 4389416)[0]), 'message_state_reference_functions': [[hex(a), hex(b), b - a] for a, b in functions]}
    (HERE / 'reports/native_context_summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary, indent=2))
