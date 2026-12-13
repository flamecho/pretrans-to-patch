"""Native window presets, original advance formula and command budget proof."""
import hashlib
import json
from pathlib import Path
import struct
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN, UC_HOOK_CODE
from unicorn.mips_const import *
WORK = Path(__file__).resolve().parent.parent

def main():
    elf = (WORK / 'original/EBOOT.ELF').read_bytes()
    machine = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
    machine.mem_map(0, 33554432)
    machine.mem_write(0, elf[192:192 + 3159940])
    machine.mem_map(50331648, 1048576)
    stack, stop, string, result = (33488896, 33550336, 50331648, 50397184)

    def cstring(at):
        return bytes(machine.mem_read(at, 2048)).split(b'\x00', 1)[0]

    def libc(uc, at, size, data):
        a0, a1, a2, a3 = [uc.reg_read(r) for r in [UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_A3]]
        if at == 1973688:
            uc.mem_write(a0, bytes([a1 & 255]) * a2)
        elif at == 1974096:
            uc.mem_write(a0, cstring(a1) + b'\x00')
        elif at == 1974164:
            a0 = len(cstring(a0))
        elif at == 1964168:
            assert cstring(a1) == b'%c%c', cstring(a1)
            uc.mem_write(a0, bytes([a2 & 255, a3 & 255, 0]))
        else:
            raise AssertionError(hex(at))
        uc.reg_write(UC_MIPS_REG_V0, a0)
        uc.reg_write(UC_MIPS_REG_PC, uc.reg_read(UC_MIPS_REG_RA))
    for at in [1973688, 1974096, 1974164, 1964168]:
        machine.hook_add(UC_HOOK_CODE, libc, begin=at, end=at)

    def call(pc, registers):
        machine.reg_write(UC_MIPS_REG_SP, stack)
        machine.reg_write(UC_MIPS_REG_RA, stop)
        for reg, val in registers:
            machine.reg_write(reg, val)
        machine.emu_start(pc, stop, count=1000000)
        assert machine.reg_read(UC_MIPS_REG_PC) == stop, hex(machine.reg_read(UC_MIPS_REG_PC))
    call(881024, [])
    styles = []
    for index in [0, 1, 2, 3, 7]:
        raw = bytes(machine.mem_read(19798696 + index * 132, 132))
        x, y = struct.unpack_from('<II', raw)
        styles.append(dict(index=index, horizontal_border=x, vertical_border=y, definition_sha256=hashlib.sha256(raw).hexdigest()))
        assert x == 8 and y == 25, (index, x, y)
    measures = []
    for n in [1, 15, 23, 24]:
        raw = '天'.encode('cp932') * n
        machine.mem_write(string, raw + b'\x00')
        call(638092, [(UC_MIPS_REG_A0, 0), (UC_MIPS_REG_A1, string), (UC_MIPS_REG_A2, result), (UC_MIPS_REG_A3, result + 2), (UC_MIPS_REG_T0, 24), (UC_MIPS_REG_T1, 4), (UC_MIPS_REG_F12, 1065353216)])
        width, height = struct.unpack('<hh', bytes(machine.mem_read(result, 4)))
        assert width == 24 + 18 * n, (n, width, height)
        measures.append(dict(characters=n, native_measured_width=width, advance=18))
    proof = dict(window_styles=styles, frame_width=480, body_left_inset=8 + 24, symmetric_usable_width=480 - 2 * (8 + 24), fullwidth_advance=18, single_byte_advance=9, scale=1.0, extra_character_spacing=0, native_body_byte_limit_exclusive=48, maximum_fullwidth_body_characters=23, wrap_width=414, formula='min(480 - 2*(8+24), floor(47/2)*18) = 414', native_measurements=measures, default_name_fullwidth_budget_per_part=5, frame_and_border_functions=['0x869f4', '0x5c54c', '0xd7180'], margin_functions=['0x5c210', '0x5cc04', '0xaa9ac', '0xad0a4', '0xcade0'], metric_functions=['0x9bc8c', '0xd4958', '0xd55bc'], row_guard='0x1430f8', runtime_tested=False)
    (WORK / 'reports/native_layout_proof.json').write_text(json.dumps(proof, indent=2), encoding='utf-8')
    print(json.dumps(proof, indent=2))
if __name__ == '__main__':
    main()
