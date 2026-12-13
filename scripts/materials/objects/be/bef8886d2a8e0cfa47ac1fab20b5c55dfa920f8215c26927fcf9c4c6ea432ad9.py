from __future__ import annotations
import _ptp_source_config_feb6c5f64b as _ptp_config
import struct
import sys
from pathlib import Path
VENDOR = Path(_ptp_config.value('input_ee35a822d4'))
sys.path.insert(0, str(VENDOR))
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_LR, UC_ARM64_REG_PC, UC_ARM64_REG_SP, UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_W0
WORK = Path(_ptp_config.value('input_27c9c80115'))
BASE = 1048576
TEXT = 1073741824
STACK = 1342177280
RETURN = 1610612736
PROBE = '#W25[]「你们的生命，是从神那里借来的。各位死后，#n将在玛雷尼斯神的引导下，被迎往死者之国萨利兰」#WEnd[]'.encode('utf-8') + b'\x00'

def transform(image: bytes, marker: bool) -> bytes:
    emulator = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    emulator.mem_map(BASE, len(image) + 4095 & ~4095)
    emulator.mem_write(BASE, image)
    emulator.mem_map(TEXT, 65536)
    emulator.mem_write(TEXT, PROBE.ljust(4096, b'\x00'))
    emulator.mem_map(STACK, 131072)
    emulator.mem_map(RETURN, 4096)
    emulator.reg_write(UC_ARM64_REG_SP, STACK + 98304)
    emulator.reg_write(UC_ARM64_REG_X0, TEXT)
    emulator.reg_write(UC_ARM64_REG_X1, 0)
    emulator.reg_write(UC_ARM64_REG_X2, 0)
    emulator.reg_write(UC_ARM64_REG_LR, RETURN)

    def hook(uc, address, _size, _data):
        if address == BASE + 2636704:
            left = uc.reg_read(UC_ARM64_REG_X0)
            right = uc.reg_read(UC_ARM64_REG_X1)
            count = uc.reg_read(UC_ARM64_REG_X2) & 4294967295
            a = bytes(uc.mem_read(left, count))
            b = bytes(uc.mem_read(right, count))
            uc.reg_write(UC_ARM64_REG_W0, 0 if a == b else 1)
            uc.reg_write(UC_ARM64_REG_PC, uc.reg_read(UC_ARM64_REG_LR))
        elif address == BASE + 2636592:
            pointer = uc.reg_read(UC_ARM64_REG_X0)
            length = 0
            while uc.mem_read(pointer + length, 1)[0] != 0:
                length += 1
            uc.reg_write(UC_ARM64_REG_W0, length)
            uc.reg_write(UC_ARM64_REG_PC, uc.reg_read(UC_ARM64_REG_LR))
        elif address == RETURN:
            uc.emu_stop()
    emulator.hook_add(UC_HOOK_CODE, hook)
    try:
        emulator.emu_start(BASE + 2640420, RETURN + 4, count=2000000)
    except Exception as error:
        pc = emulator.reg_read(UC_ARM64_REG_PC)
        regs = {f'x{index}': emulator.reg_read(index + 199) for index in range(13)}
        raise RuntimeError(('native marker probe failed', hex(pc), regs)) from error
    result = bytes(emulator.mem_read(TEXT, len(PROBE)))
    if marker:
        if b'#n' not in result:
            raise AssertionError(('#n was removed by the native message preprocessor', result))
        if result.count(b'#n') != 1:
            raise AssertionError(('soft marker count changed', result.count(b'#n')))
    elif b'#n' in result:
        raise AssertionError('baseline test expected #n to be removed')
    if b'#W25' in result.split(b'\x00', 1)[0] or b'#WEnd' in result.split(b'\x00', 1)[0]:
        raise AssertionError(('wrapper tags leaked', result))
    return result.split(b'\x00', 1)[0]

def main() -> None:
    original = (WORK / 'main_baseline_patched.bin').read_bytes()
    patched = (WORK / 'main_patched_v104.bin').read_bytes()
    before = transform(original, marker=False)
    after = transform(patched, marker=True)
    print('baseline:', before.decode('utf-8'))
    print('fixed:   ', after.decode('utf-8'))
    print('marker byte offset in probe:', after.index(b'#n'))
if __name__ == '__main__':
    main()
