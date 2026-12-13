raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_99339a0b05 as _ptp_config
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent))
from production_common import *
import struct
import math
from bws_ffu_font import read_uf
CACHE = Path(_ptp_config.value('input_463f4c7867'))
assert file_digest(CACHE / 'eboot.elf') == 'a19cf64bc87a99d7678e397899896a554c8f4ba28a6d85951202c1e5a66267a8'
sys.path.insert(0, str(CACHE))
from native_cpu import CPU, UC_HOOK_CODE, UC_ARM_REG_R6, UC_ARM_REG_PC, UC_ARM_REG_S0, UC_ARM_REG_S1

def fp(cpu, address, value=None):
    if value is None:
        return struct.unpack('<f', cpu.uc.mem_read(address, 4))[0]
    cpu.uc.mem_write(address, struct.pack('<f', value))
report = []
for name in ('advfont.ffu', 'sysfont.ffu'):
    data = (BUILD / 'font' / name).read_bytes()
    font = read_uf(data)
    cpu = CPU()
    cpu.uc.mem_write(301989888, data)
    assert cpu.call(2164987206, 268435456, 301989888) == 0
    found = []

    def stop_lookup(uc, addr, size, user):
        found.append(uc.reg_read(UC_ARM_REG_R6))
        uc.reg_write(UC_ARM_REG_PC, 805306369)
    hook = cpu.uc.hook_add(UC_HOOK_CODE, stop_lookup, begin=2164991840, end=2164991840)
    total = 0
    nonascii = 0
    for key, index in font.mapping.items():
        raw = key.to_bytes(max(1, (key.bit_length() + 7) // 8), 'big')
        char = raw.decode('utf-8')
        assert len(char) == 1
        if key == 0:
            continue
        cpu.uc.mem_write(292552704, raw + b'\x00')
        result = cpu.call(2164989802, 268435456, 292552704, 292552960)
        code, used = struct.unpack('<II', cpu.uc.mem_read(292552960, 8))
        assert result == 0 and code == key and (used == len(raw)), (name, char, result, code, used)
        total += 1
        if len(raw) == 1:
            continue
        found.clear()
        cpu.call(2164991484, 268435456, key, 292553216, 292553220)
        expected = 301989888 + struct.unpack_from('<I', data, 24)[0] + index * 8
        assert found == [expected], (name, char, found, expected)
        nonascii += 1
    cpu.uc.hook_del(hook)
    placements = []
    if name == 'advfont.ffu':
        for char in '天地世界光明永遠約束花宫和叶，。！？ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789':
            key = int.from_bytes(char.encode('utf-8'), 'big')
            w, h, _ = font.glyphs[font.mapping[key]]
            text, ct, entry, glyph = (291504128, 291569664, 291635200, 291700736)
            cpu.uc.mem_write(text, bytes(256))
            cpu.uc.mem_write(ct, bytes(256))
            cpu.word(entry, 1)
            cpu.word(entry + 8, 268435456)
            fp(cpu, text + 88, 600)
            cpu.word(ct + 28, glyph)
            cpu.word(ct + 44, 40)
            cpu.word(ct + 48, 50)
            cpu.word(ct + 64, 136)
            cpu.word(ct + 76, 0)
            cpu.word(ct + 80, -5 & 4294967295)
            cpu.word(ct + 84, -4 & 4294967295)
            fp(cpu, ct + 88, 1)
            fp(cpu, ct + 92, 1)
            cpu.word(ct + 120, entry)
            fp(cpu, ct + 124, 0.7)
            cpu.uc.reg_write(UC_ARM_REG_S0, struct.unpack('<I', struct.pack('<f', w))[0])
            cpu.uc.reg_write(UC_ARM_REG_S1, struct.unpack('<I', struct.pack('<f', h))[0])
            cpu.call(2165813288, text, ct)
            advance = fp(cpu, ct + 8)
            assert math.isclose(advance, 24.5, abs_tol=0.0001)
            placements.append(dict(char=char, width=w, advance=advance, quad_width=w * 0.7))
    row = dict(file=name, sha256=digest(data), glyph_count=len(font.glyphs), native_initializer_return=0, native_utf8_decode_cases=total, native_nonascii_lookup_cases=nonascii, native_u16_index_limit_passed=True, body_placement_cases=placements, method='Isolated CPU calls to original font functions, no game/graphics/audio initialized', runtime_tested=False)
    report.append(row)
    print(name, 'native decoder', total, 'native lookups', nonascii, flush=True)
save_json(BUILD / 'native_font_verification.json', report)
record(_ptp_config.value('text_data_807481d597'))
