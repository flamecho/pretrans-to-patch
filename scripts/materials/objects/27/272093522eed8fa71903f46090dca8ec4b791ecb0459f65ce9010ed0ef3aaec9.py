from __future__ import annotations
import _ptp_source_config_feb6c5f64b as _ptp_config
import json
import struct
import sys
from pathlib import Path
VENDOR = Path(_ptp_config.value('input_e3b655561d'))
INPUT_LAYOUT = Path(_ptp_config.value('input_d225d3021e'))
LAYOUT = Path(_ptp_config.value('input_f0a62ced48'))
PLAN_PATH = Path(_ptp_config.value('input_d69f8c2404'))
sys.path.insert(0, str(VENDOR))
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_LR, UC_ARM64_REG_PC, UC_ARM64_REG_SP, UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_W0
BASE = 1048576
TEXT = 1073741824
CONTEXT = 1342177280
DESC = 1342185472
DECODER = 1342189568
OBJECT = 1342193664
STACK = 1358954496
RETURN = 1610612736

def c_string(uc, address: int, limit: int=16384) -> bytes:
    result = bytearray()
    for index in range(limit):
        value = uc.mem_read(address + index, 1)[0]
        if value == 0:
            return bytes(result)
        result.append(value)
    raise AssertionError('unterminated probe string')

def install_string_helpers(uc):

    def hook(emu, address, _size, _data):
        if address == BASE + 2636704:
            left = emu.reg_read(UC_ARM64_REG_X0)
            right = emu.reg_read(UC_ARM64_REG_X1)
            count = emu.reg_read(UC_ARM64_REG_X2) & 4294967295
            a = bytes(emu.mem_read(left, count))
            b = bytes(emu.mem_read(right, count))
            emu.reg_write(UC_ARM64_REG_W0, 0 if a == b else 1)
            emu.reg_write(UC_ARM64_REG_PC, emu.reg_read(UC_ARM64_REG_LR))
        elif address == BASE + 2636592:
            pointer = emu.reg_read(UC_ARM64_REG_X0)
            length = 0
            while emu.mem_read(pointer + length, 1)[0] != 0:
                length += 1
            emu.reg_write(UC_ARM64_REG_W0, length)
            emu.reg_write(UC_ARM64_REG_PC, emu.reg_read(UC_ARM64_REG_LR))
    uc.hook_add(UC_HOOK_CODE, hook)

def new_emulator(image: bytes):
    emulator = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    emulator.mem_map(BASE, len(image) + 4095 & ~4095)
    emulator.mem_write(BASE, image)
    emulator.mem_map(TEXT, 65536)
    emulator.mem_map(CONTEXT, 65536)
    emulator.mem_map(STACK, 131072)
    emulator.mem_map(RETURN, 4096)
    emulator.reg_write(UC_ARM64_REG_SP, STACK + 98304)
    emulator.reg_write(UC_ARM64_REG_LR, RETURN)
    return emulator

def run_setter_hook(image: bytes, source: bytes) -> tuple[bytes, bool]:
    emulator = new_emulator(image)
    emulator.mem_write(TEXT, source + b'\x00')
    emulator.mem_write(CONTEXT, struct.pack('<Q', 1))
    emulator.mem_write(CONTEXT + 16, struct.pack('<I', 1))
    emulator.reg_write(UC_ARM64_REG_X0, CONTEXT)
    emulator.reg_write(UC_ARM64_REG_X1, TEXT)
    emulator.reg_write(UC_ARM64_REG_X2, 0)
    captured: list[bytes] = []
    auto_wrap_entered = False

    def hook(emu, address, _size, _data):
        nonlocal auto_wrap_entered
        if address == BASE + 2636704:
            left = emu.reg_read(UC_ARM64_REG_X0)
            right = emu.reg_read(UC_ARM64_REG_X1)
            count = emu.reg_read(UC_ARM64_REG_X2) & 4294967295
            emu.reg_write(UC_ARM64_REG_W0, 0 if bytes(emu.mem_read(left, count)) == bytes(emu.mem_read(right, count)) else 1)
            emu.reg_write(UC_ARM64_REG_PC, emu.reg_read(UC_ARM64_REG_LR))
        elif address == BASE + 2636592:
            pointer = emu.reg_read(UC_ARM64_REG_X0)
            length = 0
            while emu.mem_read(pointer + length, 1)[0] != 0:
                length += 1
            emu.reg_write(UC_ARM64_REG_W0, length)
            emu.reg_write(UC_ARM64_REG_PC, emu.reg_read(UC_ARM64_REG_LR))
        elif address == BASE + 1155920:
            captured.append(c_string(emu, emu.reg_read(UC_ARM64_REG_X1)))
            emu.reg_write(UC_ARM64_REG_W0, 0)
            emu.reg_write(UC_ARM64_REG_PC, emu.reg_read(UC_ARM64_REG_LR))
        elif address == BASE + 2641860:
            auto_wrap_entered = True
            emu.emu_stop()
        elif address == RETURN:
            emu.emu_stop()
    emulator.hook_add(UC_HOOK_CODE, hook)
    try:
        emulator.emu_start(BASE + 2641368, RETURN + 4, count=2000000)
    except Exception as error:
        raise RuntimeError(('native text-setter probe failed', hex(emulator.reg_read(UC_ARM64_REG_PC)))) from error
    if len(captured) != 1:
        raise AssertionError(('native setter call count', len(captured), auto_wrap_entered))
    return (captured[0], auto_wrap_entered)

def utf8_length(first: int) -> int:
    if first < 128:
        return 1
    if 194 <= first <= 223:
        return 2
    if 224 <= first <= 239:
        return 3
    if 240 <= first <= 244:
        return 4
    raise AssertionError(('invalid UTF-8 lead byte in renderer test', first))

def run_native_renderer(image: bytes, text: bytes) -> dict:
    emulator = new_emulator(image)
    emulator.mem_write(TEXT, text + b'\x00')
    emulator.mem_write(CONTEXT + 8, struct.pack('<Q', TEXT))
    emulator.mem_write(CONTEXT + 80, b'\x00')
    emulator.mem_write(CONTEXT + 84, b'\x00')
    emulator.mem_write(CONTEXT + 152, struct.pack('<Q', DESC))
    emulator.mem_write(DESC, struct.pack('<I', 1))
    emulator.mem_write(DESC + 16, struct.pack('<Q', DECODER))
    emulator.reg_write(UC_ARM64_REG_X0, 1)
    emulator.reg_write(UC_ARM64_REG_X1, OBJECT)
    emulator.reg_write(UC_ARM64_REG_X2, CONTEXT)
    line_breaks = 0
    glyph_events: list[bytes] = []

    def hook(emu, address, _size, _data):
        nonlocal line_breaks
        if address == BASE + 1465248:
            pointer = emu.reg_read(UC_ARM64_REG_X1)
            output = emu.reg_read(UC_ARM64_REG_X2)
            first = emu.mem_read(pointer, 1)[0]
            if first == 0:
                emu.mem_write(output, bytes(8))
                emu.reg_write(UC_ARM64_REG_W0, 1)
            else:
                length = utf8_length(first)
                token = bytes(emu.mem_read(pointer, length))
                emu.mem_write(output, struct.pack('<II', 1, length))
                if token not in (b'\n', b'\r'):
                    glyph_events.append(token)
                emu.reg_write(UC_ARM64_REG_W0, 0)
            emu.reg_write(UC_ARM64_REG_PC, emu.reg_read(UC_ARM64_REG_LR))
        elif address == BASE + 1152528:
            line_breaks += 1
        elif address == BASE + 1153568:
            emu.reg_write(UC_ARM64_REG_W0, 0)
            emu.reg_write(UC_ARM64_REG_PC, emu.reg_read(UC_ARM64_REG_LR))
        elif address == BASE + 1152256:
            emu.reg_write(UC_ARM64_REG_W0, 0)
            emu.reg_write(UC_ARM64_REG_PC, emu.reg_read(UC_ARM64_REG_LR))
        elif address == RETURN:
            emu.emu_stop()
    emulator.hook_add(UC_HOOK_CODE, hook)
    try:
        emulator.emu_start(BASE + 1154544, RETURN + 4, count=2000000)
    except Exception as error:
        raise RuntimeError(('native renderer probe failed', hex(emulator.reg_read(UC_ARM64_REG_PC)))) from error
    return {'native_lf_events': line_breaks, 'glyph_events': glyph_events}

def main() -> None:
    source_image = (INPUT_LAYOUT / 'main_original.bin').read_bytes()
    baseline_image = (INPUT_LAYOUT / 'main_baseline_patched.bin').read_bytes()
    fixed_image = (LAYOUT / 'main_patched_v105.bin').read_bytes()
    plan = json.loads(PLAN_PATH.read_text(encoding='utf-8'))
    selected_rows = [next((row for row in plan['plans'] if row['file'] == '050.DAT' and row['offset'] == offset)) for offset in (1032784, 1033076, 1033380)]
    results = []
    for row in selected_rows:
        wrapped = row['wrapped'].encode('utf-8')
        submitted, auto_wrap_entered = run_setter_hook(fixed_image, wrapped)
        expected = row['wrapped'].replace('#W25[]', '').replace('#WEnd[]', '').replace('#n', '\n').encode('utf-8')
        if submitted != expected:
            raise AssertionError(('native setter text differs from planned manual breaks', row['offset'], submitted, expected))
        if auto_wrap_entered:
            raise AssertionError(('IPS automatic wrapping path still ran', hex(row['offset'])))
        rendered = run_native_renderer(fixed_image, submitted)
        expected_breaks = row['wrapped'].count('#n')
        if rendered['native_lf_events'] != expected_breaks:
            raise AssertionError(('native renderer LF count mismatch', row['offset'], rendered, expected_breaks))
        expected_glyphs = list(row['original'].replace('#W25[]', '').replace('#WEnd[]', '').replace('#n', ''))
        actual_glyphs = b''.join(rendered['glyph_events']).decode('utf-8')
        if actual_glyphs != ''.join(expected_glyphs):
            raise AssertionError(('renderer changed visible text', row['offset'], actual_glyphs))
        results.append({'script_offset': hex(row['offset']), 'planned_breaks': expected_breaks, 'submitted_lf_count': submitted.count(b'\n'), 'renderer_lf_events': rendered['native_lf_events'], 'automatic_wrap_entered': auto_wrap_entered, 'flattened_text_unchanged': actual_glyphs == ''.join(expected_glyphs)})
    baseline_source = selected_rows[0]['wrapped'].encode('utf-8')
    baseline_emulator = new_emulator(baseline_image)
    baseline_emulator.mem_write(TEXT, baseline_source + b'\x00')
    baseline_emulator.mem_write(CONTEXT, struct.pack('<Q', 1))
    baseline_emulator.mem_write(CONTEXT + 16, struct.pack('<I', 1))
    baseline_emulator.reg_write(UC_ARM64_REG_X0, CONTEXT)
    baseline_emulator.reg_write(UC_ARM64_REG_X1, TEXT)
    baseline_emulator.reg_write(UC_ARM64_REG_X2, 0)
    baseline_calls = {'setter': 0, 'autowrap': 0}

    def baseline_hook(emu, address, _size, _data):
        if address == BASE + 2636704:
            left = emu.reg_read(UC_ARM64_REG_X0)
            right = emu.reg_read(UC_ARM64_REG_X1)
            count = emu.reg_read(UC_ARM64_REG_X2) & 4294967295
            emu.reg_write(UC_ARM64_REG_W0, 0 if bytes(emu.mem_read(left, count)) == bytes(emu.mem_read(right, count)) else 1)
            emu.reg_write(UC_ARM64_REG_PC, emu.reg_read(UC_ARM64_REG_LR))
        elif address == BASE + 2636592:
            pointer = emu.reg_read(UC_ARM64_REG_X0)
            length = 0
            while emu.mem_read(pointer + length, 1)[0] != 0:
                length += 1
            emu.reg_write(UC_ARM64_REG_W0, length)
            emu.reg_write(UC_ARM64_REG_PC, emu.reg_read(UC_ARM64_REG_LR))
        elif address == BASE + 1155920:
            baseline_calls['setter'] += 1
            emu.reg_write(UC_ARM64_REG_W0, 0)
            emu.reg_write(UC_ARM64_REG_PC, emu.reg_read(UC_ARM64_REG_LR))
        elif address == BASE + 2641860:
            baseline_calls['autowrap'] += 1
            emu.emu_stop()
    baseline_emulator.hook_add(UC_HOOK_CODE, baseline_hook)
    baseline_emulator.emu_start(BASE + 2641368, RETURN + 4, count=2000000)
    if baseline_calls != {'setter': 1, 'autowrap': 1}:
        raise AssertionError(('baseline auto-wrap reference path changed', baseline_calls))
    print(json.dumps({'baseline_auto_wrap_entered': True, 'fixed_auto_wrap_entered': False, 'native_renderer_consumes_lf': True, 'samples': results, 'runtime_tested': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
