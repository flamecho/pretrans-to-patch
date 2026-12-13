"""Bounded isolated MIPS scalar calls, never booting a PSP game/emulator."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
from functools import lru_cache
import json
import struct
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, _ptp_config.value('input_6111e506a1'))
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN
from unicorn.mips_const import *
from resume_intake import WORK, REPORT

class NativeScalar:

    def __init__(self, elf_path=None):
        self.config = json.loads((REPORT / 'native-config.json').read_text(encoding='utf-8'))
        self.elf = Path(elf_path or WORK / 'original/EBOOT.elf').read_bytes()
        self.uc = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
        self.uc.mem_map(0, 67108864)
        start = self.config['segment0_file_offset']
        self.uc.mem_write(0, self.elf[start:start + self.config['segment0_size']])
        for header in self.config['program_headers'][1:]:
            if header[0] == 1 and header[4]:
                self.uc.mem_write(header[2], self.elf[header[1]:header[1] + header[4]])
        self.mapping = json.loads((REPORT / 'glyph-map.json').read_text(encoding='utf-8'))
        self.args = (UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_A3, UC_MIPS_REG_T0, UC_MIPS_REG_T1, UC_MIPS_REG_T2, UC_MIPS_REG_T3)
        self.stop, self.stack = (67043328, 66977792)
        self.font_object = 50331648
        self.word(810296, self.font_object)
        for off, value in ((5048, 580384), (5052, 130), (5056, 580652), (5064, 580515), (5032, 18), (5068, 632852), (5072, 632704)):
            self.word(self.font_object + off, value)

    def word(self, address, value):
        self.uc.mem_write(address, struct.pack('<I', value))

    def call(self, address, values, limit=500000):
        for reg, value in zip(self.args, values):
            self.uc.reg_write(reg, value & 4294967295)
        self.uc.reg_write(UC_MIPS_REG_SP, self.stack)
        self.uc.reg_write(UC_MIPS_REG_RA, self.stop)
        self.uc.emu_start(address, self.stop, count=limit)
        assert self.uc.reg_read(UC_MIPS_REG_PC) == self.stop, (hex(address), hex(self.uc.reg_read(UC_MIPS_REG_PC)))
        return self.uc.reg_read(UC_MIPS_REG_V0)

    def encode(self, text):
        return b''.join((c.encode('ascii') if c in '\r\n' else bytes.fromhex(self.mapping[c]['bytes']) for c in text))

    def measure_raw(self, raw, columns=255, font_size=14, line_spacing=4):
        assert len(raw) < 8000
        self.uc.mem_write(50397184, raw + b'\x00')
        self.uc.mem_write(50462720, bytes(8))
        self.call(418900, (0, 50397184, line_spacing, columns, font_size, 50462720, 50462722))
        return tuple(struct.unpack('<HH', bytes(self.uc.mem_read(50462720, 4))))

    def measure(self, text, columns=255, font_size=14, line_spacing=4):
        return self.measure_raw(self.encode(text), columns, font_size, line_spacing)

    @lru_cache(maxsize=None)
    def advance(self, char):
        if ord(char) > 127:
            return 14
        if char == '\n':
            return 0
        self.uc.mem_write(50397184, char.encode('ascii') + b'\x00')
        return self.call(258892, (self.font_object, 50397184, 14))
if __name__ == '__main__':
    instance = NativeScalar()
    for text in ('春花月天地心夢愛物語', 'ＢＧＭ', 'ABCxyz0123', '，。…―「」', '『莉莉』', '春' * 28, '春' * 29):
        print(repr(text), instance.measure(text), instance.measure(text, columns=28))
    print('ASCII advances', {c: instance.advance(c) for c in ' ABCxyz0123,.!?'})
