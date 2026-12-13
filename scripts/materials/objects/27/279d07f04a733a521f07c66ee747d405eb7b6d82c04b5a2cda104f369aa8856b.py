"""Real PSP A0 relocation, followed only by isolated scalar MIPS calls."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import json
import struct
import sys
WORK = Path(__file__).resolve().parents[1]
REPORT = Path(_ptp_config.value('input_4ba69093f9'))
sys.path.insert(0, str(WORK / 'agent_native/tool_inputs/pydeps'))
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN
from unicorn.mips_const import *

class WaterCPU:

    def __init__(self, base=1048576, wrong_index_reloc=False):
        self.elf = (WORK / 'build/native/EBOOT.readback.elf').read_bytes()
        self.base = base
        self.config = json.loads((REPORT / 'agent_native/native-config.json').read_text(encoding='utf-8'))
        self.build = json.loads((REPORT / 'resource-build.json').read_text(encoding='utf-8'))
        off = struct.unpack_from('<I', self.elf, 28)[0]
        size, count = struct.unpack_from('<HH', self.elf, 42)
        self.ph = [struct.unpack_from('<8I', self.elf, off + i * size) for i in range(count)]
        self.bases = [base + h[2] if h[0] == 1 else None for h in self.ph]
        self.u = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
        self.u.mem_map(0, 67108864)
        for h, address in zip(self.ph, self.bases):
            if h[0] == 1 and h[4]:
                self.u.mem_write(address, self.elf[h[1]:h[1] + h[4]])
        h = next((p for p in self.ph if p[0] == 1879048352))
        records = [struct.unpack_from('<II', self.elf, h[1] + i) for i in range(0, h[4], 8)]
        if wrong_index_reloc:
            sites = {pc for pair in self.config['index_pairs'] for pc in pair}
            records = [(at, info & 65535 if at in sites else info) for at, info in records]
        ops = [self.read(self.bases[info >> 8 & 255] + at) for at, info in records]
        for i, ((offset, info), op) in enumerate(zip(records, ops)):
            kind, write_segment, target_segment = (info & 15, info >> 8 & 255, info >> 16 & 255)
            at = self.bases[write_segment] + offset
            target = self.bases[target_segment]
            if kind == 2:
                after = op + target & 4294967295
            elif kind == 4:
                after = op & 4227858432 | (op & 67108863) + (target >> 2) & 67108863
            elif kind == 5:
                j = next((j for j in range(i + 1, len(records)) if records[j][1] & 15 in (1, 6)))
                low = ops[j] & 65535
                if low >= 32768:
                    low -= 65536
                value = ((op & 65535) << 16) + low + target
                after = op & 4294901760 | value + 32768 >> 16 & 65535
            elif kind in (1, 6):
                after = op & 4294901760 | op + target & 65535
            elif kind in (0, 7):
                continue
            else:
                raise AssertionError((kind, hex(at)))
            self.word(at, after)
        self.relocations = len(records)
        self.mapping = json.loads((REPORT / 'glyph-map.json').read_text(encoding='utf-8'))
        self.obj, self.manager, self.heap = (50331648, 50364416, 16777216)
        self.word(self.global_address(self.config['font_object_global']), self.obj)
        self.word(self.global_address(self.config['font_manager_global']), self.manager)
        self.word(self.manager, self.heap)
        self.u.mem_write(self.heap + 12978176, (WORK / 'build/native/cmn.pak').read_bytes())
        self.stop, self.stack = (67043328, 66977792)
        self.argregs = (UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_A3, UC_MIPS_REG_T0, UC_MIPS_REG_T1, UC_MIPS_REG_T2, UC_MIPS_REG_T3)
        for off, value in self.config['half_fields']:
            if off not in (5052, 5032):
                value += self.base
            self.word(self.obj + off, value)

    def global_address(self, relative):
        return self.bases[1] + relative

    def read(self, at):
        return struct.unpack('<I', bytes(self.u.mem_read(at, 4)))[0]

    def word(self, at, value):
        self.u.mem_write(at, struct.pack('<I', value & 4294967295))

    def call(self, pc, args, limit=500000):
        for reg, value in zip(self.argregs, args):
            self.u.reg_write(reg, value & 4294967295)
        self.u.reg_write(UC_MIPS_REG_SP, self.stack)
        self.u.reg_write(UC_MIPS_REG_RA, self.stop)
        self.u.emu_start(self.base + pc, self.stop, count=limit)
        assert self.u.reg_read(UC_MIPS_REG_PC) == self.stop, (hex(pc), hex(self.u.reg_read(UC_MIPS_REG_PC)))
        return self.u.reg_read(UC_MIPS_REG_V0)

    def initialize_font(self):
        assert self.call(self.config['font_init'], ()) == 1
        count = self.read(self.global_address(self.config['glyph_count_global']))
        expected = b''.join((bytes.fromhex(row['bytes']) for char, row in sorted(self.mapping.items(), key=lambda x: x[1].get('slot', -1)) if 'slot' in row))
        buffer = self.bases[1] + self.build['index_buffer']['offset_in_segment1']
        actual = bytes(self.u.mem_read(buffer, count * 2))
        assert count * 2 == len(expected) and actual == expected, (count, len(expected), actual[:16].hex(), expected[:16].hex())
        low = self.read(self.base + 133632) & 65535
        if low >= 32768:
            low -= 65536
        self.u.reg_write(UC_MIPS_REG_S1, self.global_address(self.config['font_object_global']) - low)
        self.u.reg_write(UC_MIPS_REG_SP, self.stack)
        self.u.emu_start(self.base + 133632, self.base + 133728, count=50000)
        assert self.u.reg_read(UC_MIPS_REG_PC) == self.base + 133728
        assert self.read(self.obj + 5024) == buffer and self.read(self.obj + 5028) == count
        for off, value in self.config['half_fields']:
            if off not in (5052, 5032):
                value += self.base
            assert self.read(self.obj + off) == value, (hex(off), hex(self.read(self.obj + off)), hex(value))
        assert self.read(self.obj + 5036) == 784 and self.read(self.obj + 5040) == 4
        return (count, buffer, actual)

    def encode(self, text):
        return b''.join((c.encode('ascii') if c in '\r\n\t' else bytes.fromhex(self.mapping[c]['bytes']) for c in text))

    def cstring(self, address, limit=4096):
        return bytes(self.u.mem_read(address, limit)).split(b'\x00', 1)[0]

    def measure(self, text, columns=255):
        self.u.mem_write(50397184, self.encode(text) + b'\x00')
        self.u.mem_write(50462720, bytes(8))
        self.call(self.config['native_metrics'], (0, 50397184, 4, columns, 14, 50462720, 50462722))
        return struct.unpack('<HH', bytes(self.u.mem_read(50462720, 4)))
if __name__ == '__main__':
    cpu = WaterCPU()
    count, buffer, actual = cpu.initialize_font()
    print(count, hex(buffer), actual[:16].hex(), cpu.measure('春' * 28), cpu.measure('春' * 29, columns=28))
