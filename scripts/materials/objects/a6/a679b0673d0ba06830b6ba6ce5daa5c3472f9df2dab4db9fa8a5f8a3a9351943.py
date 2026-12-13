"""Exercise the actual disc libccc scalar conversion routines, CPU only."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import sys
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_9e27b74a4c'))
sys.path.insert(0, str(WORK))
sys.path.insert(0, _ptp_config.value('input_6142d15d0f'))
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN
from unicorn.mips_const import *
from resume_intake import progress

def main():
    image = (WORK / 'original/libccc.unpacked.elf').read_bytes()
    assert image[:4] == b'\x7fELF'
    code = bytearray(image[160:160 + 3980])
    moved = []
    for pc in range(0, 3440, 4):
        word = struct.unpack_from('<I', code, pc)[0]
        if word >> 26 == 15 and word & 65535 == 0:
            struct.pack_into('<I', code, pc, word | 2)
            moved.append(hex(pc))
    uc = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
    uc.mem_map(0, 1048576)
    uc.mem_write(0, bytes(code))
    stop, stack = (983040, 917504)
    args = (UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_A3)

    def word(address, value):
        uc.mem_write(address, struct.pack('<I', value))

    def call(address, values):
        for reg, value in zip(args, values):
            uc.reg_write(reg, value)
        uc.reg_write(UC_MIPS_REG_SP, stack)
        uc.reg_write(UC_MIPS_REG_RA, stop)
        uc.emu_start(address, stop, count=500000)
        assert uc.reg_read(UC_MIPS_REG_PC) == stop
        return uc.reg_read(UC_MIPS_REG_V0)
    mapping = json.loads((REPORT / 'glyph-map.json').read_text(encoding='utf-8'))
    table = (WORK / 'build/font/jis-unicode.bin').read_bytes()
    uc.mem_write(262144, table)
    call(2788, [262144, 0])
    word(131076, ord('?'))
    word(131080, ord('?'))
    cases, mismatches = (0, [])
    for char, record in mapping.items():
        raw = bytes.fromhex(record['bytes'])
        uc.mem_write(393216, raw + b'\x00')
        word(393472, 393216)
        jis = call(588, [393472])
        actual = struct.unpack_from('<H', table, jis * 2)[0]
        if actual != ord(char):
            mismatches.append({'char': char, 'code': raw.hex(), 'jis': hex(jis), 'actual': hex(actual)})
        cases += 1
    assert not mismatches, mismatches
    rows = json.loads((REPORT / 'translation-layout.json').read_text(encoding='utf-8'))
    texts = [r for r in rows if r['kind'] == 'shared_visible_candidate']
    for row in texts:
        text = row['target_layout']
        raw = b''.join((bytes.fromhex(mapping[c]['bytes']) if c not in '\r\n' else c.encode() for c in text))
        uc.mem_write(393216, raw + b'\x00')
        for address, codec in ((1844, 'utf-8'), (2080, 'utf-16-le')):
            uc.mem_write(397312, bytes(8192))
            result = call(address, [397312, 8192, 393216])
            expected = text.encode(codec)
            actual = bytes(uc.mem_read(397312, len(expected) + (2 if codec == 'utf-16-le' else 1)))
            assert actual == expected + (b'\x00\x00' if codec == 'utf-16-le' else b'\x00'), (row['index'], codec, actual, expected)
            assert result == len(text), (row['index'], result, len(text))
    report = {'disc_module_sha256': hashlib.sha256((WORK / 'original/PSP_GAME/USRDIR/MODULES/LIBCCC.PRX').read_bytes()).hexdigest(), 'native_sjis_decode_glyph_cases': cases, 'shared_text_conversion_cases': len(texts) * 2, 'conversion_functions': {'decode_sjis': '0x24c', 'sjis_to_utf8': '0x734', 'sjis_to_utf16': '0x820', 'set_table': '0xae4'}, 'harness_only_bss_lui_adjustments': moved, 'shipped_libccc_unchanged': True, 'runtime_tested': False}
    (REPORT / 'native-ccc-verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(report)
    progress(f'原盘libccc隔离CPU转换通过：{cases}字符逐字SJIS解码、192项公共文字UTF-8/UTF-16共384例；系统转换表可正确输出中文，原盘模块未修改。')
if __name__ == '__main__':
    main()
