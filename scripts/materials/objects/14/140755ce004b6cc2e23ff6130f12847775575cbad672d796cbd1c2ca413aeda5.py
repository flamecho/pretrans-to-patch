"""Run the real A32 glyph quad consumer, stubbing only the graphics submissions."""
import _ptp_source_config_e4007157ff as _ptp_config
import struct
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R5, UC_ARM_REG_R8, UC_ARM_REG_R11, UC_ARM_REG_SP, UC_ARM_REG_PC, UC_ARM_REG_LR, UC_ARM_REG_C1_C0_2, UC_ARM_REG_FPEXC, UC_ARM_REG_S0, UC_ARM_REG_S1

class GlyphQuad:

    def __init__(self, native):
        self.machine = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        self.machine.mem_map(0, 1048576)
        self.machine.mem_write(0, native)
        self.arena = 16777216
        self.machine.mem_map(self.arena, 65536)
        self.state = self.arena + 4096
        self.frame = self.arena + 8192
        self.stack = self.arena + 32768
        self.machine.reg_write(UC_ARM_REG_C1_C0_2, 15 << 20)
        self.machine.reg_write(UC_ARM_REG_FPEXC, 1 << 30)
        self.machine.mem_write(self.frame - 32, struct.pack('<I', 30))
        self.machine.mem_write(self.frame + 8, b'\x00' * 12)
        self.quads = []
        self.machine.hook_add(UC_HOOK_CODE, self.submit, begin=361904, end=361904)
        self.machine.hook_add(UC_HOOK_CODE, self.submit, begin=363780, end=363780)

    def submit(self, machine, address, size, unused):
        if address == 361904:
            x, y, width, height = struct.unpack('<4i', machine.mem_read(self.stack, 16))
            f32 = lambda register: struct.unpack('<f', struct.pack('<I', machine.reg_read(register)))[0]
            self.quads.append({'texture_rectangle': [x, y, width, height], 'draw_width': machine.reg_read(UC_ARM_REG_R2), 'draw_height': machine.reg_read(UC_ARM_REG_R3), 'draw_origin': [f32(UC_ARM_REG_S0), f32(UC_ARM_REG_S1)]})
        machine.reg_write(UC_ARM_REG_PC, machine.reg_read(UC_ARM_REG_LR))

    def sample(self, index):
        self.machine.mem_write(self.state, b'\x00' * 128)
        self.machine.mem_write(self.state + 84, struct.pack('<6H', 100, 200, 60, 60, 2, 1000))
        self.quads = []
        for reg, value in ((UC_ARM_REG_R0, index), (UC_ARM_REG_R5, self.state), (UC_ARM_REG_R8, 2), (UC_ARM_REG_R11, self.frame), (UC_ARM_REG_SP, self.stack)):
            self.machine.reg_write(reg, value)
        endpoint = 348452 if index == 0 else 348392
        self.machine.emu_start(347824, endpoint, count=500)
        assert self.machine.reg_read(UC_ARM_REG_PC) == endpoint
        if index == 0:
            assert not self.quads
            return {'glyph_index': 0, 'quads': [], 'native_advance': 0, 'no_visible_glyph': True}
        assert len(self.quads) == 2, (index, self.quads)
        advance = self.machine.reg_read(UC_ARM_REG_R0)
        return {'glyph_index': index, 'quads': list(self.quads), 'native_advance': advance}
if __name__ == '__main__':
    from pathlib import Path
    import json
    work = Path(__file__).resolve().parents[1] / _ptp_config.value('input_ed00b9636c')
    machine = GlyphQuad((work / 'main.flat').read_bytes())
    print(json.dumps([machine.sample(index) for index in (33, 31, 258, 1989, 6509)], indent=2))
