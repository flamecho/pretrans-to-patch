"""Isolated original CPU lookup, lead-byte and glyph decompressor checks."""
import hashlib
import json
from pathlib import Path
import struct
import sys
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN, UC_HOOK_CODE
from unicorn.mips_const import *
WORK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORK / 'adapters'))
from jewelic_uf import read_font, decode_record

def main():
    raw = (WORK / 'build/members/system/380').read_bytes()
    font = read_font(raw)
    elf = (WORK / 'original/EBOOT.ELF').read_bytes()
    assert hashlib.sha256(elf).hexdigest() == '104ebb406f48fbd63ea59ddcb4fd9b549a6dd3c34fd2d09d0ef6527d81507699'
    machine = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
    machine.mem_map(0, 4194304)
    machine.mem_write(0, elf[192:192 + 3159940])
    address, output, stack, stop, context, string = (50331648, 67108864, 34537472, 15728640, 83886080, 83951616)
    machine.mem_map(address, len(raw) + 4095 & ~4095)
    machine.mem_write(address, raw)
    machine.mem_map(output, 65536)
    machine.mem_map(33554432, 1048576)
    machine.mem_map(stop, 4096)
    machine.mem_map(context, 131072)
    machine.mem_write(context, struct.pack('<I', address))

    def memset(uc, at, size, data):
        dest = uc.reg_read(UC_MIPS_REG_A0)
        value = uc.reg_read(UC_MIPS_REG_A1) & 255
        length = uc.reg_read(UC_MIPS_REG_A2)
        uc.mem_write(dest, bytes([value]) * length)
        uc.reg_write(UC_MIPS_REG_V0, dest)
        uc.reg_write(UC_MIPS_REG_PC, uc.reg_read(UC_MIPS_REG_RA))
    machine.hook_add(UC_HOOK_CODE, memset, begin=1973688, end=1973688)

    def call(pc, registers):
        machine.reg_write(UC_MIPS_REG_SP, stack)
        machine.reg_write(UC_MIPS_REG_RA, stop)
        for register, value in registers:
            machine.reg_write(register, value)
        machine.emu_start(pc, stop, count=200000)
        assert machine.reg_read(UC_MIPS_REG_PC) == stop
        return machine.reg_read(UC_MIPS_REG_V0)
    table, pixels = struct.unpack_from('<2I', raw, 24)
    for code, index in font.mapping.items():
        result = call(853168, [(UC_MIPS_REG_A0, context), (UC_MIPS_REG_A1, code)])
        assert result == address + table + index * 8, (hex(code), index, hex(result))
    codec = json.loads((WORK / 'reports/alias_codec.json').read_text('utf-8'))
    chars = codec['unicode_to_code']
    for character, hexcode in chars.items():
        code = int(hexcode, 16)
        record = font.records[font.mapping[code]]
        width, height = record[:2]
        encoded = code.to_bytes(1 if code < 256 else 2, 'big')
        machine.mem_write(string, encoded + b'\x00\x00')
        assert call(834392, [(UC_MIPS_REG_A0, string)]) == len(encoded)
        index = font.mapping[code]
        offset = struct.unpack_from('<I', raw, table + index * 8 + 4)[0]
        machine.mem_write(output, b'w' * 4096)
        machine.mem_write(stack, struct.pack('<4I', address, address + pixels + offset, 0, 0))
        result = call(856776, [(UC_MIPS_REG_A0, output), (UC_MIPS_REG_A1, 32), (UC_MIPS_REG_A2, 0), (UC_MIPS_REG_A3, 0), (UC_MIPS_REG_T0, 0), (UC_MIPS_REG_T1, width), (UC_MIPS_REG_T2, height), (UC_MIPS_REG_T3, address + table + index * 8)])
        assert result == 0
        packed = bytes(machine.mem_read(output, 16 * height))
        decoded = bytes((packed[y * 16 + x // 2] >> (4 if x % 2 else 0) & 15 for y in range(height) for x in range(width)))
        assert decoded == decode_record(record), character
    report = dict(font_sha256=hashlib.sha256(raw).hexdigest(), native_lookup_count=len(font.mapping), native_lead_byte_count=len(chars), native_decode_count=len(chars), alias_count=len(codec['aliases']), native_functions=['0xd04b0', '0xcbb58', '0xd12c8'], runtime_tested=False)
    (WORK / 'reports/full_native_font_proof.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))
if __name__ == '__main__':
    main()
