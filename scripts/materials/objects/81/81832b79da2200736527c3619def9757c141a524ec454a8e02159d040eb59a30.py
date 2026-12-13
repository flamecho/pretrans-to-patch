"""Read-only MIPS registration and bounded consumer evidence."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import json
import struct
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
WORK = Path(__file__).resolve().parent
DATA = (WORK / 'EBOOT.analysis.elf').read_bytes()
CS = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)

def wide(address):
    at = address + 192
    end = at
    while end + 1 < len(DATA) and DATA[end:end + 2] != b'\x00\x00' and (end - at < 200):
        end += 2
    return DATA[at:end].decode('utf-16le', 'replace')

def step(word, registers):
    op, rs, rt, imm = (word >> 26, word >> 21 & 31, word >> 16 & 31, word & 65535)
    if op == 15:
        registers[rt] = imm << 16
    elif op == 9:
        registers[rt] = registers.get(rs, 0) + (imm - 65536 if imm >= 32768 else imm) & 4294967295
    elif op == 13:
        registers[rt] = registers.get(rs, 0) | imm
    elif op == 0 and word & 63 in (33, 37) and (rs == 0 or rt == 0):
        registers[word >> 11 & 31] = registers.get(rs or rt, 0)
    registers[0] = 0

def main():
    regs, bindings, construct = ({}, [], None)
    pc = 774944
    while pc < 777568:
        word = struct.unpack_from('<I', DATA, pc + 192)[0]
        if word >> 26 == 3:
            target = (word & 67108863) << 2
            step(struct.unpack_from('<I', DATA, pc + 192 + 4)[0], regs)
            if target == 384112:
                construct = [regs.get(4)]
            elif target == 384300:
                construct = [regs.get(4), regs.get(5)]
            elif target == 384404:
                addr = regs.get(5, 0)
                if 2719744 < addr < 2723840:
                    bindings.append({'name': wide(addr), 'name_address': hex(addr), 'registration_pc': hex(pc), 'callbacks': [hex(x) for x in construct or []]})
            pc += 8
        else:
            step(word, regs)
            pc += 4
    (WORK / 'text_audit/native_message_bindings.json').write_text(json.dumps(bindings, ensure_ascii=False, indent=2), encoding='utf-8')
    lines = []
    for binding in bindings:
        print(binding)
        if binding['name'] in ('fontScaleOn', 'fontScaleOff', 'reline', 'setFont', 'initLineLayer', 'clearLineLayerText', 'putString', 'putCh', 'lineTop'):
            for value in binding['callbacks']:
                at = int(value, 16)
                lines.append(f"\n{binding['name']} @ {value}")
                for ins in CS.disasm(DATA[at + 192:at + 192 + 560], at):
                    lines.append(f'{ins.address:08x} {ins.mnemonic:10} {ins.op_str}')
    (WORK / 'text_audit/native_message_callbacks.txt').write_text('\n'.join(lines), encoding='utf-8')
if __name__ == '__main__':
    main()
