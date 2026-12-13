"""Isolated execution of this build's A32 line reader, with disclosed stubs."""
import _ptp_source_config_572209b4cf as _ptp_config
from collections import Counter
import struct
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_C1_C0_2, UC_ARM_REG_FPEXC
from project import *
OBJ, TEXT, STACK, STOP, GLOBAL = (5242880, 5308416, 6291456, 7340032, 4194304)

def execute(text, width=870, ignore_explicit=False):
    raw = (WORK / 'baseline/main.flat').read_bytes()
    uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    uc.mem_map(0, 8388608)
    uc.mem_write(0, raw)
    uc.reg_write(UC_ARM_REG_C1_C0_2, 15 << 20)
    uc.reg_write(UC_ARM_REG_FPEXC, 1073741824)
    relative = struct.unpack_from('<I', raw, 161696 + 8 + 3816)[0]
    pointer = 161700 + 8 + relative & 4294967295
    uc.mem_write(pointer, struct.pack('<I', GLOBAL))
    obj = bytearray(512)
    struct.pack_into('<H', obj, 216, 1024)
    struct.pack_into('<hhhh', obj, 218, 290, 74, width, 256)
    struct.pack_into('<ff', obj, 360, 1, 1)
    obj[368:372] = bytes((38, 38, 255, 3))
    obj[372:375] = b'\xff' * 3
    obj[383] = 1
    obj[384] = int(ignore_explicit)
    uc.mem_write(OBJ, bytes(obj))
    uc.mem_write(TEXT, text + b'\x00')
    uc.mem_write(STACK, struct.pack('<I', 0))
    for reg, value in ((UC_ARM_REG_R0, OBJ), (UC_ARM_REG_R1, TEXT), (UC_ARM_REG_R2, 0), (UC_ARM_REG_R3, 0), (UC_ARM_REG_SP, STACK), (UC_ARM_REG_LR, STOP)):
        uc.reg_write(reg, value)
    placements = []
    calls = Counter()
    stubs = {159860: 1, 641228: 0, 644376: 0, 682560: 0, 643468: 0, 644288: 0, 171180: 0, 170988: 0, 171280: 0}

    def hook(engine, address, size, user):
        if address == STOP:
            engine.emu_stop()
        elif address == 138296:
            char = bytes(engine.mem_read(engine.reg_read(UC_ARM_REG_R1), 2))
            placements.append({'bytes': char.hex(), 'x': engine.reg_read(UC_ARM_REG_R2), 'y': engine.reg_read(UC_ARM_REG_R3)})
            engine.reg_write(UC_ARM_REG_R0, 38 if char[0] >= 128 else 19)
            engine.reg_write(UC_ARM_REG_PC, engine.reg_read(UC_ARM_REG_LR))
        elif address in stubs:
            calls[hex(address)] += 1
            engine.reg_write(UC_ARM_REG_R0, stubs[address])
            engine.reg_write(UC_ARM_REG_PC, engine.reg_read(UC_ARM_REG_LR))
    uc.hook_add(UC_HOOK_CODE, hook)
    uc.emu_start(161272, STOP, count=2000000)
    assert uc.reg_read(UC_ARM_REG_PC) == STOP, hex(uc.reg_read(UC_ARM_REG_PC))
    return {'input_hex': text.hex(), 'positions': placements, 'stub_calls': dict(calls)}

def main():
    cases = {'continuous': execute('天地世界'.encode('cp932')), 'explicit': execute('天地'.encode('cp932') + b'\\n' + '世界'.encode('cp932')), 'explicit_disabled_negative': execute('天地'.encode('cp932') + b'\\n' + '世界'.encode('cp932'), ignore_explicit=True), 'narrow_frame': execute('天地世界'.encode('cp932'), width=100), 'full_row_boundary': execute('天'.encode('cp932') * 24)}
    points = lambda name: [(p['x'], p['y']) for p in cases[name]['positions']]
    assert points('continuous') == [(290, 74), (327, 74), (364, 74), (401, 74)]
    assert points('explicit') == [(290, 74), (327, 74), (290, 115), (327, 115)]
    assert points('explicit_disabled_negative') == points('continuous')
    assert points('narrow_frame') == [(290, 74), (327, 74), (290, 115), (327, 115)]
    assert points('full_row_boundary')[22:] == [(1104, 74), (290, 115)]
    save(REPORT / '原生软换行CPU验证.json', {'native_sha256': file_sha(WORK / 'baseline/main.flat'), 'function': '0x275f8', 'frame_opcode_handler': '0x128cc', 'frame_setter': '0x12b20 writes object+0xde/+0xe0', 'opcode_table': '0xd5270; 8-byte member-function entries, 0x50=>0x128cc', 'source_normal_frame': [290, 74, 870, 256], 'font_cell_px': 38, 'native_default_tracking': '0x26fd8..0x27008: -floor(width/30), floor(height/10)', 'horizontal_advance': 37, 'halfwidth_advance': 18, 'line_pitch': 41, 'normal_max_rows': 6, 'fullwidth_capacity': 23, 'fit_formulas': ['38+(columns-1)*37 <=870', '38+(rows-1)*41 <=256'], 'explicit_reader': '0x27c50..0x27d94; literal backslash+n, object+0x180 bit0 disables it', 'scope': 'isolated native A32 reader; constructed frame and font state; no game, emulator or GPU launched', 'stubs': {hex(at): value for at, value in stubs_description().items()}, 'global_state': 'one native context pointer bound to isolated zeroed memory; no operating-system calls', 'cases': cases, 'runtime_tested': False})
    progress(_ptp_config.value('text_data_f9f001c9fb'))
    print('native parser positive/negative and row boundary checks passed')

def stubs_description():
    return {159860: 'resource-validity true', 138296: 'capture glyph position; no drawing', 641228: 'quad reset', 644376: 'quad reset', 682560: 'scratch initialization skipped', 643468: 'quad color', 644288: 'quad state', 171180: 'effect state', 170988: 'kinsoku negative', 171280: 'kinsoku negative'}
if __name__ == '__main__':
    main()
