raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from make_font_preview import WORK, REPORT
import sys
sys.path.insert(0, str(WORK / 'dependencies'))
import _lib
_lib.__path__.append(_ptp_config.value('input_b1b58c0c63'))
from inventory_text import layout, u
from page_inventory import scalar
from verify_mouju_prompt_center import PromptCPU, f32
from unicorn.arm64_const import UC_ARM64_REG_S0
from build_fonts import progress
import struct, json
image = (WORK / 'final/main.patched.flat').read_bytes()
cpu = PromptCPU(image)
gfx = 1174405120
cpu.machine.mem_map(gfx, 1048576)
ptr = struct.unpack_from('<Q', image, 3188280)[0]
cpu.machine.mem_map(ptr & ~4095, 4096)
cpu.write(ptr, '<Q', gfx)
cpu.write(gfx + 442764, '<ff', 960.0, 544.0)
checks = []
for func, axis, values, factor in ((855584, 'x', (0, 140, 350, 580, 640), 1.5), (855648, 'y', (0, 34, 280, 448), 544 / 448)):
    for value in values:
        cpu.machine.reg_write(UC_ARM64_REG_S0, f32(value))
        cpu.call(func)
        actual = struct.unpack('<f', struct.pack('<I', cpu.machine.reg_read(UC_ARM64_REG_S0)))[0]
        assert abs(actual - value * factor) < 0.001
        checks.append({'native_function': hex(func), 'axis': axis, 'input_UI_units': value, 'output_font_space': actual, 'factor': factor})
for a in (117048, 635992):
    assert image[a:a + 16] == image[117048:117064]
assert struct.unpack_from('<Q', image, 3188424)[0] == 14937104
setter_counts = {}
full_modes = {}
for arc in ('GAME_01.cpk', 'GAME_02.cpk'):
    count = 0
    fm = []
    for path in (WORK / 'baseline/members' / arc).rglob('*'):
        if not path.is_file():
            continue
        b = path.read_bytes()
        if not b.startswith(b'STCM2L'):
            continue
        for owner, (op, n, size) in layout(b, u(b, 40))[0].items():
            if op == 1243:
                count += 1
            if op == 1434:
                fm.append([scalar(b, owner, i) for i in range(n)])
    assert count == 0 and all((v == [1, 0] for v in fm))
    setter_counts[arc] = count
    full_modes[arc] = len(fm)
proof = {'conversion_cpu': checks, 'normal_main_box_UI': [320, 368, 640, 184], 'same_box_initializers': ['0x1c938', '0x9b458'], 'script_size_setter_4db_occurrences': setter_counts, 'horizontal_fullscreen_59a_1_0_occurrences': full_modes, 'budgets_font_space': {'normal_both_titles': 790.8, 'fullscreen': 870, 'diary': 525, 'invite_native_available': 580, 'invite_release_conservative': 525}, 'rows': {'normal': 3, 'horizontal_novel_render_guard': 12, 'vertical_BODY_dispatch_guard': 17, 'novel_policy': 'preserve existing BODY count and blank rows to retain automatic page timing'}, 'runtime_tested': False}
(REPORT / '窗口坐标与排字坐标_原生核验.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2), 'utf-8')
progress(_ptp_config.value('text_data_57c387138e'))
