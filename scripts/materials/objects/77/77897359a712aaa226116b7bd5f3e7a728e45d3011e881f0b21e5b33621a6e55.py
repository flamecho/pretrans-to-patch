"""Check a ten-glyph sample through this build's isolated original MIPS decoder."""
import hashlib
import json
from pathlib import Path
import struct
import sys
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN, UC_HOOK_CODE
from unicorn.mips_const import UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_A3, UC_MIPS_REG_T0, UC_MIPS_REG_T1, UC_MIPS_REG_T2, UC_MIPS_REG_T3, UC_MIPS_REG_SP, UC_MIPS_REG_RA, UC_MIPS_REG_PC, UC_MIPS_REG_V0
WORK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORK / 'adapters'))
from jewelic_uf import read_font, decode_record
SAMPLE = '天地日月山川花草春秋'
ELF_SHA256 = '104ebb406f48fbd63ea59ddcb4fd9b549a6dd3c34fd2d09d0ef6527d81507699'

def audit(path):
    raw = path.read_bytes()
    font = read_font(raw)
    elf = (WORK / 'original/EBOOT.ELF').read_bytes()
    assert hashlib.sha256(elf).hexdigest() == ELF_SHA256
    machine = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
    machine.mem_map(0, 4194304)
    machine.mem_write(0, elf[192:192 + 3159940])
    font_address, output, stack, stop = (50331648, 67108864, 34537472, 15728640)
    machine.mem_map(font_address, len(raw) + 4095 & ~4095)
    machine.mem_write(font_address, raw)
    machine.mem_map(output, 65536)
    machine.mem_map(33554432, 1048576)
    machine.mem_map(stop, 4096)

    def memset(uc, address, size, user):
        target = uc.reg_read(UC_MIPS_REG_A0)
        value = uc.reg_read(UC_MIPS_REG_A1) & 255
        length = uc.reg_read(UC_MIPS_REG_A2)
        uc.mem_write(target, bytes([value]) * length)
        uc.reg_write(UC_MIPS_REG_V0, target)
        uc.reg_write(UC_MIPS_REG_PC, uc.reg_read(UC_MIPS_REG_RA))
    machine.hook_add(UC_HOOK_CODE, memset, begin=1973688, end=1973688)
    table, pixels = struct.unpack_from('<2I', raw, 24)
    for character in SAMPLE:
        code = int.from_bytes(character.encode('cp932'), 'big')
        index = font.mapping[code]
        record = font.records[index]
        width, height = record[:2]
        offset = struct.unpack_from('<I', raw, table + index * 8 + 4)[0]
        machine.mem_write(output, b'w' * 4096)
        registers = ((UC_MIPS_REG_A0, output), (UC_MIPS_REG_A1, 32), (UC_MIPS_REG_A2, 0), (UC_MIPS_REG_A3, 0), (UC_MIPS_REG_T0, 0), (UC_MIPS_REG_T1, width), (UC_MIPS_REG_T2, height), (UC_MIPS_REG_T3, font_address + table + index * 8), (UC_MIPS_REG_SP, stack), (UC_MIPS_REG_RA, stop))
        for register, value in registers:
            machine.reg_write(register, value)
        machine.mem_write(stack, struct.pack('<4I', font_address, font_address + pixels + offset, 0, 0))
        machine.emu_start(856776, stop, count=200000)
        assert machine.reg_read(UC_MIPS_REG_PC) == stop
        assert machine.reg_read(UC_MIPS_REG_V0) == 0
        packed = bytes(machine.mem_read(output, 16 * height))
        decoded = bytes((packed[y * 16 + x // 2] >> (4 if x % 2 else 0) & 15 for y in range(height) for x in range(width)))
        assert decoded == decode_record(record), character
    return {'sample_path': str(path), 'sample_sha256': hashlib.sha256(raw).hexdigest(), 'native_decoded_matches_independent_decoder': len(SAMPLE), 'native_function': '0xd12c8', 'elf_sha256': ELF_SHA256, 'stubbed_function': '0x1e1db8 memset only', 'runtime_tested': False}
if __name__ == '__main__':
    print(json.dumps(audit(Path(sys.argv[1])), ensure_ascii=False, indent=2))
