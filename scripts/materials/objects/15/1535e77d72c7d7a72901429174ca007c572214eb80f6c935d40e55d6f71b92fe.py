"""CPU-only native scalar helpers. Does not launch a game or emulator."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import sys
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_c3402c16e7'))
sys.path.insert(0, str(WORK))
sys.path.insert(0, _ptp_config.value('input_ba6af595ed'))
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN
from unicorn.mips_const import *
from native_probe import progress

def main():
    image = (WORK / 'build/native/EBOOT.readback.elf').read_bytes()
    assert image == (WORK / 'build/native/EBOOT.edited.elf').read_bytes()
    mapping = json.loads((REPORT / 'glyph-map.json').read_text(encoding='utf-8'))
    build = json.loads((REPORT / 'resource-build.json').read_text(encoding='utf-8'))
    rows = json.loads((REPORT / 'translation-layout.json').read_text(encoding='utf-8'))
    uc = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
    uc.mem_map(0, 67108864)
    uc.mem_write(0, image[192:192 + 639464])
    args = (UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_A3, UC_MIPS_REG_T0, UC_MIPS_REG_T1, UC_MIPS_REG_T2, UC_MIPS_REG_T3)
    stop = 67043328
    stack = 66977792

    def word(address, value):
        uc.mem_write(address, struct.pack('<I', value))

    def call(address, values, limit=100000):
        for reg, value in zip(args, values):
            uc.reg_write(reg, value & 4294967295)
        uc.reg_write(UC_MIPS_REG_SP, stack)
        uc.reg_write(UC_MIPS_REG_RA, stop)
        uc.emu_start(address, stop, count=limit)
        assert uc.reg_read(UC_MIPS_REG_PC) == stop, (hex(address), hex(uc.reg_read(UC_MIPS_REG_PC)))
        return uc.reg_read(UC_MIPS_REG_V0)

    def string(address):
        return bytes(uc.mem_read(address, 512)).split(b'\x00', 1)[0]

    def encode(value):
        return b''.join((c.encode() if c in '\n\r' else bytes.fromhex(mapping[c]['bytes']) for c in value))
    manager = 50462720
    base = 16777216
    word(759172, manager)
    word(manager, base)
    uc.mem_write(base + 12978176, (WORK / 'build/native/cmn.pak').read_bytes())
    assert call(94596, []) == 1
    count = struct.unpack('<I', bytes(uc.mem_read(763992, 4)))[0]
    assert count == 2402, count
    buffer = build['new_index_buffer']['offset_in_segment1']
    index_bytes = bytes(uc.mem_read(buffer, count * 2))
    font_object = 50331648
    word(font_object + 5024, buffer)
    word(font_object + 5028, count)
    temp = 50528256
    search_cases = 0
    for char, record in mapping.items():
        if 'slot' not in record:
            continue
        code = bytes.fromhex(record['bytes'])
        uc.mem_write(temp, code + b'\x00')
        result = call(230116, [font_object, temp])
        assert result == record['slot'] * 2, (char, result, record)
        search_cases += 1
    call(230736, [font_object, buffer, count, 18, 0, 0, 0, 0])
    assert struct.unpack('<I', bytes(uc.mem_read(font_object + 5036, 4)))[0] == 784
    assert struct.unpack('<I', bytes(uc.mem_read(font_object + 5040, 4)))[0] == 4
    library = 50593792
    pointers = 50659328
    strings = 50724864
    word(812236, library)
    word(library + 224, pointers)
    word(library + 228, 214)
    cursor = strings
    for row in rows:
        if row['kind'] != 'nameplate':
            continue
        word(pointers + row['index'] * 4, cursor)
        blob = encode(row['target_layout']) + b'\x00'
        uc.mem_write(cursor, blob)
        cursor += len(blob)
    assert string(call(104544, [0])) == encode('莉莉')
    scenario = [r for r in rows if r['kind'] == 'message' and '『莉莉』' in r['target_layout']]
    name_cases = 0
    for row in scenario:
        for name in ('莉莉', '春花月天地心夢愛物'):
            src, dst, namep = (50790400, 50794496, 50798592)
            uc.mem_write(src, encode(row['target_layout']) + b'\x00')
            uc.mem_write(namep, encode(name) + b'\x00')
            uc.mem_write(dst, bytes(512))
            call(4828, [0, dst, src, namep], limit=300000)
            expect = encode(row['target_layout'].replace('『莉莉』', name))
            assert string(dst) == expect, (row['index'], name)
            name_cases += 1
    report = {'native_init_glyph_count': count, 'native_binary_search_cases': search_cases, 'native_page_cells': 784, 'native_page_count': 4, 'native_default_name': '莉莉', 'dynamic_name_helper_cases': name_cases, 'dynamic_name_test_lengths': [2, 9], 'index_buffer_sha256': hashlib.sha256(index_bytes).hexdigest(), 'cpu_scope': 'Original scalar MIPS functions in isolated Unicorn memory; pointers explicitly seeded in unrelocated harness; no game, PSP emulator or hardware launched.', 'eboot_readback_exact': True, 'runtime_tested': False}
    (REPORT / 'native-cpu-verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(report)
    progress(f'隔离CPU核验通过：原生初始化{count}字、实际二分查找{search_cases}例、4分页，动态姓名替换{name_cases}例（默认2字/9字自定义名），加密EBOOT解密回读完全一致。未启动游戏。')
if __name__ == '__main__':
    main()
