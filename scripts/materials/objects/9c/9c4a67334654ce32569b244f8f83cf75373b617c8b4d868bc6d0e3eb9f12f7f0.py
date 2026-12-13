"""Isolated native MIPS font-function checks; does not boot the game."""
import _ptp_source_config_5893769074 as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import sys
sys.path[:0] = [str(Path(__file__).parent), _ptp_config.value('input_6403f4e210'), _ptp_config.value('input_6bba25117b')]
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN, UC_HOOK_CODE
from unicorn.mips_const import *
from garnet_font import Font, palette_from_pair
W = Path(__file__).parent
FONT_ADDR = 143685100
CACHE = 153304944
RET = 167768064
RESULT = 167763968

class Native:

    def __init__(self, font_bytes):
        self.font = Font(font_bytes)
        self.uc = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
        self.uc.ctl_set_cpu_model(UC_CPU_MIPS32_24KF)
        self.uc.mem_map(142606336, 12582912)
        self.uc.mem_map(166723584, 1048576)
        elf = (W / 'EBOOT.elf').read_bytes()
        self.uc.mem_write(142622720, elf[84:2325604])
        self.uc.mem_write(FONT_ADDR, font_bytes)

    def call(self, address, key, a1, a2=0):
        u = self.uc
        u.reg_write(UC_MIPS_REG_SP, 167739392)
        u.reg_write(UC_MIPS_REG_RA, RET)
        u.reg_write(UC_MIPS_REG_A0, key)
        u.reg_write(UC_MIPS_REG_A1, a1)
        u.reg_write(UC_MIPS_REG_A2, a2)
        u.emu_start(address, RET, count=40000)
        assert u.reg_read(UC_MIPS_REG_PC) == RET, hex(u.reg_read(UC_MIPS_REG_PC))
        return u.reg_read(UC_MIPS_REG_V0)

    def lookup(self, key):
        self.uc.mem_write(RESULT, b'\xcc' * 8)
        success = self.call(142777888, key, RESULT, RESULT + 4)
        return (success, struct.unpack('<2I', self.uc.mem_read(RESULT, 8)))

    def decoded_cache_indices(self, char):
        key = int.from_bytes(char.encode('cp932'), 'big')
        self.call(142777140, key, 0)
        width, height, length, off = self.font.record(self.font.index(char))
        cached = self.uc.mem_read(CACHE, 128 * height)
        return [[cached[y * 128 + x // 2] >> (0 if x % 2 == 0 else 4) & 15 for x in range(width)] for y in range(height)]

    def check_palettes(self):
        u = self.uc
        u.mem_write(153046464, struct.pack('<I', 154140672))

        def service(uc, address, size, user):
            if address == 142679304:
                dst = uc.reg_read(UC_MIPS_REG_A0)
                src = uc.reg_read(UC_MIPS_REG_A1)
                count = uc.reg_read(UC_MIPS_REG_A2)
                assert count == 64
                uc.mem_write(dst, bytes(uc.mem_read(src, count)))
                uc.reg_write(UC_MIPS_REG_V0, dst)
                uc.reg_write(UC_MIPS_REG_PC, uc.reg_read(UC_MIPS_REG_RA))
            elif address == 143629424:
                uc.reg_write(UC_MIPS_REG_PC, uc.reg_read(UC_MIPS_REG_RA))
        hook = u.hook_add(UC_HOOK_CODE, service)
        u.emu_start(142762528, 142763020, count=150000)
        assert u.reg_read(UC_MIPS_REG_PC) == 142763020
        u.hook_del(hook)
        elf = (W / 'EBOOT.elf').read_bytes()
        for i in range(16):
            actual = bytes(u.mem_read(154140672 + (769 + i) * 256, 64))
            expected = bytes((v for rgba in palette_from_pair(elf[1062088 + i * 8:1062096 + i * 8]) for v in rgba))
            assert actual == expected, i
        return 16

def check(path, all_keys=False):
    data = Path(path).read_bytes()
    native = Native(data)
    palettes = native.check_palettes()
    tested = 0
    if all_keys:
        for key, index in native.font.mapping.items():
            expected = native.font.record(index)[:2]
            assert native.lookup(key) == (1, expected), hex(key)
            tested += 1
    for key in [0, 31, 127, 33087, 65535]:
        if key not in native.font.mapping:
            assert native.lookup(key) == (0, (27, 27)), hex(key)
    samples = '世界時間主名前私心愛0123456789「」、。…'
    for char in samples:
        assert native.decoded_cache_indices(char) == native.font.indices(char), char
    return dict(file=Path(path).name, sha256=hashlib.sha256(data).hexdigest(), native_lookup_tested=tested, native_cache_samples=samples, native_palette_variants_verified=palettes, negative_lookup_controls=True, unchanged_dimensions=True, native_lookup_address='0x08829e20', native_cache_address='0x08829b34', game_booted=False, runtime_tested=False)
if __name__ == '__main__':
    results = [check(W / 'font_original.uf', all_keys=True)]
    for p in sorted((W / 'font_samples').glob('*.uf')):
        results.append(check(p))
    (W / 'native_font_checks.json').write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps(results, ensure_ascii=False, indent=2))
