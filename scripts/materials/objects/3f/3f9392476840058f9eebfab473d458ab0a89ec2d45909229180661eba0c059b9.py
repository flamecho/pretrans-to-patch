"""Bounded scalar MIPS harness; applies real PSP A0 relocation semantics."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import json
import struct
import sys
WORK = Path(__file__).resolve().parents[1]
REPORT = Path(_ptp_config.value('input_6abc94eeee'))
sys.path.insert(0, _ptp_config.value('input_2ba9f2c4fc'))
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN
from unicorn.mips_const import *

class FireCPU:

    def __init__(self, base=1048576, wrong_map_reloc=False, bad_manager=False):
        self.elf = (WORK / 'build/native/EBOOT.readback.elf').read_bytes()
        self.base = base
        off = struct.unpack_from('<I', self.elf, 28)[0]
        size, count = struct.unpack_from('<HH', self.elf, 42)
        self.ph = [struct.unpack_from('<8I', self.elf, off + i * size) for i in range(count)]
        self.bases = [base + h[2] if h[0] == 1 else None for h in self.ph]
        self.u = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
        self.u.mem_map(0, 67108864)
        for h, addr in zip(self.ph, self.bases):
            if h[0] == 1 and h[4]:
                self.u.mem_write(addr, self.elf[h[1]:h[1] + h[4]])
        h = next((p for p in self.ph if p[0] == 1879048352))
        records = [struct.unpack_from('<II', self.elf, h[1] + i) for i in range(0, h[4], 8)]
        if wrong_map_reloc:
            records = [(a, 5 if a == 828 and info == 65542 else info) for a, info in records]
        ops = [self.read(self.bases[info >> 8 & 255] + a) for a, info in records]
        for i, ((offset, info), op) in enumerate(zip(records, ops)):
            kind, write_seg, target_seg = (info & 15, info >> 8 & 255, info >> 16 & 255)
            at = self.bases[write_seg] + offset
            target = self.bases[target_seg]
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
        self.build = json.loads((REPORT / 'resource-build.json').read_text(encoding='utf-8'))
        self.obj, self.manager, self.heap = (50331648, 50364416, 16777216)
        self.word(self.global_address(739972), self.obj)
        self.word(self.global_address(739924), self.manager)
        self.word(self.manager, 0 if bad_manager else self.heap)
        self.u.mem_write(self.heap + 11051008, (WORK / 'build/native/common.raw.bin').read_bytes())
        self.stop, self.stack = (67043328, 66977792)
        self.argregs = (UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_A3, UC_MIPS_REG_T0, UC_MIPS_REG_T1, UC_MIPS_REG_T2, UC_MIPS_REG_T3)

    def global_address(self, relative):
        return self.bases[1] + relative

    def read(self, at):
        return struct.unpack('<I', bytes(self.u.mem_read(at, 4)))[0]

    def word(self, at, value):
        self.u.mem_write(at, struct.pack('<I', value & 4294967295))

    def call(self, pc, args, limit=500000):
        for r, v in zip(self.argregs, args):
            self.u.reg_write(r, v & 4294967295)
        self.u.reg_write(UC_MIPS_REG_SP, self.stack)
        self.u.reg_write(UC_MIPS_REG_RA, self.stop)
        self.u.emu_start(self.base + pc, self.stop, count=limit)
        assert self.u.reg_read(UC_MIPS_REG_PC) == self.stop, (hex(pc), hex(self.u.reg_read(UC_MIPS_REG_PC)))
        return self.u.reg_read(UC_MIPS_REG_V0)

    def initialize_font(self):
        self.u.reg_write(UC_MIPS_REG_S2, (self.read(self.base + 32) & 65535) << 16)
        self.u.reg_write(UC_MIPS_REG_SP, self.stack)
        self.u.emu_start(self.base + 768, self.base + 868, count=10000)
        assert self.u.reg_read(UC_MIPS_REG_PC) == self.base + 868
        fields = {hex(off): self.read(self.obj + off) for off in range(5024, 5076, 4)}
        expect = {5024: self.heap + self.build['index_buffer']['pool_relative_offset'], 5028: 2427, 5032: 18, 5036: 784, 5040: 4, 5048: self.base + 513476, 5052: 130, 5056: self.base + 513744, 5060: self.base + 513874, 5064: self.base + 513607, 5068: self.base + 795588, 5072: self.base + 795440}
        assert all((fields[hex(k)] == v for k, v in expect.items())), (hex(self.base), fields, expect)
        listing = (WORK / 'build/font/glyph-list.bin').read_bytes()
        assert bytes(self.u.mem_read(expect[5024], len(listing))) == listing
        self.u.emu_start(self.base + 868, self.base + 988, count=10000)
        bindings = {str(i): self.read(self.obj + 5000 + i * 8) for i in range(3)}
        relocation = self.build['raw1_relocated_parts']
        assert bindings == {'0': self.heap + 11182080, '1': self.heap + 11051008 + relocation[0]['new_offset'], '2': self.heap + 11051008 + relocation[1]['new_offset']}, bindings
        return {'base': self.base, 'loaded_segment_bases': self.bases[:2], 'fields': fields, 'texture_bindings': bindings, 'relocations_applied': self.relocations}

    def encode(self, text):
        return b''.join((c.encode('ascii') if c in '\n\r\t' else bytes.fromhex(self.mapping[c]['bytes']) for c in text))

    def cstring(self, addr, limit=4096):
        return bytes(self.u.mem_read(addr, limit)).split(b'\x00', 1)[0]

    def measure(self, text, columns=255):
        self.u.mem_write(50397184, self.encode(text) + b'\x00')
        self.u.mem_write(50462720, bytes(8))
        self.call(363324, (0, 50397184, 4, columns, 14, 50462720, 50462722))
        return struct.unpack('<HH', bytes(self.u.mem_read(50462720, 4)))
