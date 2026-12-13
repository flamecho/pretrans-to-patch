"""Bounded isolated original MIPS initializers; never boots a game."""
import json
import struct
from native_font_check import *

def main():
    uc = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
    uc.ctl_set_cpu_model(UC_CPU_MIPS32_24KF)
    uc.mem_map(142606336, 25165824)
    uc.mem_write(142622720, (W / 'EBOOT.elf').read_bytes()[84:2325604])
    services = []

    def hook(u, address, size, unused):
        if address == 142952640:
            p = u.reg_read(UC_MIPS_REG_A0)
            name = bytes(u.mem_read(p, 32)).split(b'\x00')[0]
            assert name in (b'main_win', b'name_win'), name
            u.reg_write(UC_MIPS_REG_V0, 0 if name == b'main_win' else 1)
        elif address in (143120072, 142691480, 143160004, 143160836):
            services.append(hex(address))
            u.reg_write(UC_MIPS_REG_V0, 0)
        else:
            return
        u.reg_write(UC_MIPS_REG_PC, u.reg_read(UC_MIPS_REG_RA))
    uc.hook_add(UC_HOOK_CODE, hook)

    def call(address, a0=0):
        uc.reg_write(UC_MIPS_REG_SP, 167739392)
        uc.reg_write(UC_MIPS_REG_RA, RET)
        uc.reg_write(UC_MIPS_REG_A0, a0)
        uc.emu_start(address, RET, count=50000)
        assert uc.reg_read(UC_MIPS_REG_PC) == RET
    uc.mem_write(162586660, struct.pack('<I', 164560896))
    call(143117944)
    frame = struct.unpack('<4h', uc.mem_read(162585968, 8))
    assert frame == (240, 216, 480, 120)
    modes = {}
    for mode in (0, 1, 2, 3, 11):
        call(142878004, mode)
        base = 164286240
        offsets = struct.unpack('<2h', uc.mem_read(base + 824, 4))
        modes[str(mode)] = dict(native_text_offset_xy=list(offsets))
    assert modes['0']['native_text_offset_xy'] == [40, -4]
    report = dict(frame_center_xy=list(frame[:2]), frame_size=list(frame[2:]), frame_bounds_from_native_center=[0, 156, 480, 276], named_text_styles=modes, ordinary_text_origin_x=40, ordinary_screen_space_after_origin=440, font_scale=1, fullwidth_native_advance=16, separate_D2_visual_byte_guard_exclusive=53, maximum_two_byte_glyphs_per_D2=26, chosen_body_advance_budget=416, budget_formula='min(440 screen space minus <=4 glyph overhang, 26*16 native instruction cap)', width_not_inferred_from_longest_source=True, ordinary_rows=3, memo_mode_rows=9, explicit_line_advance=26, native_functions=[hex(a) for a in (143117944, 142878004, 142954140)], services_stubbed=sorted(set(services)), service_stubs_do_not_compute_geometry=True, runtime_tested=False)
    (W / 'build/native_window_evidence.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
