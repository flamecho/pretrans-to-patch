"""Bounded CPU-only native glyph placement; no game startup or graphics calls."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json
from pathlib import Path
import struct
import native_context as native
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_SP, UC_ARM64_REG_LR, UC_ARM64_REG_PC, UC_ARM64_REG_S0, UC_ARM64_REG_S1
HERE = Path(__file__).resolve().parent

def f32(uc, at, value):
    uc.mem_write(at, struct.pack('<f', value))

def placement(width, height, scale, gap=0):
    uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    uc.mem_map(0, 17825792)
    uc.mem_write(0, native.RAW)
    uc.mem_map(33554432, 1048576)
    obj, context, output, font = (33554688, 33558528, 33562624, 33566720)
    uc.mem_write(context + 40, struct.pack('<Q', output))
    uc.mem_write(context + 144, struct.pack('<Q', font))
    uc.mem_write(font + 16, struct.pack('<Q', font + 256))
    uc.mem_write(context + 96, struct.pack('<I', 2))
    uc.mem_write(context + 100, struct.pack('<I', gap))
    for at, value in ((108, 1), (112, 1), (128, 1), (152, scale)):
        f32(uc, context + at, value)
    uc.reg_write(UC_ARM64_REG_X0, obj)
    uc.reg_write(UC_ARM64_REG_X1, context)
    uc.reg_write(UC_ARM64_REG_S0, struct.unpack('<I', struct.pack('<f', width))[0])
    uc.reg_write(UC_ARM64_REG_S1, struct.unpack('<I', struct.pack('<f', height))[0])
    uc.reg_write(UC_ARM64_REG_SP, 34598912)
    uc.reg_write(UC_ARM64_REG_LR, 16777216)
    calls = []

    def hook(machine, address, size, user):
        if address == 1038376:
            calls.append('font baseline getter stub = 0 (translation invariant for advance)')
            machine.reg_write(UC_ARM64_REG_X0, 0)
            machine.reg_write(UC_ARM64_REG_PC, machine.reg_read(UC_ARM64_REG_LR))
        elif address == 16777216:
            machine.emu_stop()
    uc.hook_add(UC_HOOK_CODE, hook)
    uc.emu_start(812224, 16777220, count=2000)
    assert len(calls) == 1
    return {'advance': struct.unpack('<f', uc.mem_read(context + 16, 4))[0], 'glyph_center_x': struct.unpack('<f', uc.mem_read(output + 40, 4))[0], 'glyph_scale': struct.unpack('<f', uc.mem_read(output + 32, 4))[0]}

def main():
    positive = placement(64, 76, 38 / 76)
    wider = placement(69, 76, 38 / 76)
    half_size = placement(64, 76, 19 / 76)
    zero = placement(64, 76, 0)
    assert positive['advance'] == 32 and wider['advance'] == 34.5
    assert half_size['advance'] == 16 and zero['advance'] == 0
    functions = (243888, 116448, 118208, 552656, 658896, 814464, 812224, 810912, 629680)
    evidence = '\n\n'.join((f'FUNCTION {a:#x}-{b:#x}\n{native.disassemble(a, b)}' for a, b in (native.function(p) for p in functions)))
    (HERE / 'reports/native_layout_evidence.txt').write_text(evidence, 'utf-8')
    report = {'runtime_tested': False, 'isolated_cpu_only': True, 'ordinary_window': {'key': 'main_win', 'initializer': '0x3b8b0', 'packed_geometry': '0x00e803c001ac01e0', 'center_x': 480, 'center_y': 428, 'width_ui': 960, 'height_ui': 232, 'setup': '0x1c6e0 -> 0x863d0', 'body_setter': '0x1cdc0 -> 0x86960 -> 0x86ed0', 'renderer': '0x86ed0 -> 0xa0dd0 -> 0xc6d80 -> 0xc67d0 -> 0xc64c0', 'font_id': 1, 'font_resource': 'window/font/msgfont.ffu', 'resource_height': 76, 'runtime_font_height': 38, 'scale': 0.5, 'letter_gap': 0, 'line_pitch_ui': 38, 'row_budget': 3, 'row_budget_evidence': 'BODY 0x99bb0 checks count <3; #n appended per native BODY row', 'advance_formula': '(native_glyph_width + letter_gap) * runtime_font_height / native_font_height * #Scale', 'width_source': 'Native window geometry; not source sentence length or original script line count'}, 'cpu_placement': {'full64': positive, 'full69': wider, 'half_size_negative_control': half_size, 'zero_scale_negative_control': zero}, 'cpu_limitations': ['Only the glyph-placement function was executed; font baseline getter stubbed at zero.', 'No game, emulator, GPU or hardware launched. Frame rendering is not runtime tested.', 'Full-screen novel, shop, flowchart and system widgets require their own geometry.']}
    (HERE / 'reports/native_layout_proof.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print(json.dumps(report['cpu_placement']))
if __name__ == '__main__':
    main()
