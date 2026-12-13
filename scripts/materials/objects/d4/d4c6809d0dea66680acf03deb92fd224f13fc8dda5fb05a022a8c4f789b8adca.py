"""Isolated CPU check of the retail engine's two texture-stage dispatches.

Only one function is mapped; texture lookup, validity and GXM calls are mocks.
No game entrypoint, Unity process, graphics device or emulator frontend runs.
"""
import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
import struct
import sys
ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), _ptp_config.value('input_01188f7f8e'), _ptp_config.value('input_bc49385a52')]
from empty_common import save, sha, log
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_CODE
from unicorn.arm_const import *

def run(raw, stage, available, unit):
    start, end = (2169878924, 2169879260)
    texture_get = 2169912384
    valid_get = 2179133484
    vertex, fragment = (2179133804, 2179133292)
    stack, heap, stop = (1342177280, 1610612736, 1879048192)
    fallback = heap + 61440
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
    pages = set()

    def mapping(address, length=4096):
        for at in range(address & ~4095, address + length + 4095 & ~4095, 4096):
            if at not in pages:
                uc.mem_map(at, 4096)
                pages.add(at)
    mapping(start, end - start)
    mapping(stack, 8192)
    mapping(heap, 65536)
    for address in [texture_get, valid_get, vertex, fragment, stop]:
        mapping(address)
    uc.mem_write(start, raw[start - 2164260864 + 224:end - 2164260864 + 224])
    for address in [valid_get, vertex, fragment]:
        uc.mem_write(address, struct.pack('<I', 3778019102))
    for address in [texture_get, stop, fallback]:
        uc.mem_write(address, b'pG')
    this, table, tex_obj, storage = (heap + 256, heap + 16384, heap + 20480, heap + 24576)
    context, default, vtable = (heap + 28672, heap + 32768, heap + 36864)
    write = lambda at, *values: uc.mem_write(at, struct.pack('<' + 'I' * len(values), *values))
    write(this, vtable)
    write(vtable + 836, fallback | 1)
    write(this + 5584, context)
    write(this + 7272, default)
    write(table, unit, 0, 1234)
    write(tex_obj + 8, storage)
    uc.reg_write(UC_ARM_REG_R0, this)
    uc.reg_write(UC_ARM_REG_R1, stage)
    uc.reg_write(UC_ARM_REG_R2, 1)
    uc.reg_write(UC_ARM_REG_R3, table)
    uc.reg_write(UC_ARM_REG_SP, stack + 8176)
    uc.reg_write(UC_ARM_REG_LR, stop | 1)
    events = []

    def hook(machine, address, size, user):
        if address == texture_get:
            assert machine.reg_read(UC_ARM_REG_R0) == 1234
            machine.reg_write(UC_ARM_REG_R0, tex_obj if available else 0)
        elif address == valid_get:
            assert machine.reg_read(UC_ARM_REG_R0) == storage + 12
            machine.reg_write(UC_ARM_REG_R0, 1)
        elif address == fallback:
            assert machine.reg_read(UC_ARM_REG_R0) == this
            assert machine.reg_read(UC_ARM_REG_R1) == unit
        elif address in [vertex, fragment]:
            assert machine.reg_read(UC_ARM_REG_R0) == context
            assert machine.reg_read(UC_ARM_REG_R1) == unit
            assert machine.reg_read(UC_ARM_REG_R2) == (storage + 12 if available else default)
            events.append('vertex' if address == vertex else 'fragment')
            for reg in [UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R12]:
                machine.reg_write(reg, 324478056)
    uc.hook_add(UC_HOOK_CODE, hook)
    uc.emu_start(start | 1, stop, count=10000)
    assert uc.reg_read(UC_ARM_REG_PC) == stop
    assert uc.reg_read(UC_ARM_REG_SP) == stack + 8176
    assert events == (['vertex'] if stage == 1 else ['fragment'])
    return dict(stage=stage, available=available, texture_unit=unit, events=events, stack_preserved=True)

def main():
    path = Path(_ptp_config.value('input_a1f1dc468f'))
    raw = path.read_bytes()
    assert sha(raw) == '0452006bcef11cb1b125795529128291bc7aea002b1a095f695e7909652a1faa'
    tests = [run(raw, stage, available, unit) for stage in [1, 2] for available in [True, False] for unit in [0, 3]]
    save(ROOT / 'isolated-engine-texture.json', dict(status='PASS_RETAIL_ENGINE_TEXTURE_STAGE_CPU_DISPATCH', eboot_sha256=sha(raw), function=[2169878924, 2169879260], cases=tests, engine_file_modified=False, engine_started=False, gpu_tested=False, scope='Retail stage selector and sampler unit dispatch only; dependency calls mocked'))
    log('原版引擎单函数隔离CPU核验通过：stage1/2分别调用顶点/片元纹理绑定，含纹理存在/缺失、单元0/3和破坏临时寄存器检查；未运行引擎或GPU。')
if __name__ == '__main__':
    main()
