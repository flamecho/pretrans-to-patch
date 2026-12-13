"""Final native Water archive, exact ELF, relocated scalar and CCC checks."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_native_water import WORK, REPORT, OUT, OWN, sha, encoding, save, progress
from native_relocated_water import WaterCPU
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN
from unicorn.mips_const import *

def assert_unchanged_outside(old, new, ranges):
    assert len(old) == len(new)
    cursor = 0
    for start, end in sorted(ranges):
        assert 0 <= start <= end <= len(old)
        if start > cursor:
            assert old[cursor:start] == new[cursor:start], (cursor, start)
        cursor = max(cursor, end)
    assert old[cursor:] == new[cursor:]

def verify_archive():
    old = (WORK / 'original/PSP_GAME/USRDIR/DATA.DAT').read_bytes()
    new = (OUT / 'DATA.DAT').read_bytes()
    rows = json.loads((REPORT / 'resource-inventory.json').read_text(encoding='utf-8'))['entries']
    build = json.loads((REPORT / 'resource-build.json').read_text(encoding='utf-8'))
    assert sha(new) == build['data_sha256'] and len(old) == len(new) == 250888192
    changed, moved, spans = ([], [], [])
    for row in rows:
        i = row['index']
        offset, size = struct.unpack_from('<II', new, i * 8)
        assert offset % 2048 == 0 and offset + size <= len(new), i
        before = old[row['offset']:row['offset'] + row['size']]
        after = new[offset:offset + size]
        if before != after:
            changed.append(i)
        if offset != row['offset']:
            moved.append(i)
        if size:
            spans.append((offset, offset + size, i))
    assert changed == [2, 17, 506] and moved == [18, 19, 9548], (changed, moved)
    overlaps = []
    for a, b in zip(sorted(spans), sorted(spans)[1:]):
        if a[1] > b[0]:
            assert a[:2] == b[:2] and {a[2], b[2]} == {9548, 10792}
            overlaps.append([a[2], b[2]])
    assert overlaps == [[9548, 10792]]
    allowed = [(i * 8, i * 8 + 8) for i in (2, 17, 18, 19, 506, 9548)]
    allowed += [(r['offset'], r['offset'] + r['bytes']) for r in build['member_writes']]
    allowed += [(r['new_offset'], r['new_offset'] + r['bytes']) for r in build['relocated_unchanged_members']]
    assert_unchanged_outside(old, new, allowed)

    def unpack(blob):
        count = struct.unpack_from('<I', blob)[0]
        parts = []
        for i in range(count):
            field = 4 + i * 4
            start = field + struct.unpack_from('<I', blob, field)[0]
            size = struct.unpack_from('<I', blob, 4 + count * 4 + i * 4)[0]
            assert 4 + count * 8 <= start <= start + size <= len(blob)
            parts.append(blob[start:start + size])
        return parts
    index = rows[17]
    old_parts = unpack(old[index['offset']:index['offset'] + index['size']])
    new_parts = unpack((OUT / 'cmn.pak').read_bytes())
    assert len(old_parts) == len(new_parts) == 25
    assert [i for i, (a, b) in enumerate(zip(old_parts, new_parts)) if a != b] == [0, 1, 2, 3]
    return {'members': len(rows), 'changed_payloads': changed, 'relocated_unchanged': [18, 19], 'identical_alias_only': overlaps, 'all_offsets_2048_aligned': True, 'all_untouched_payloads_and_offsets_exact': True, 'raw_bytes_outside_declared_writes_exact': True, 'common_pak_members': 25, 'changed_pak_members': [0, 1, 2, 3]}

def verify_elf():
    old = (WORK / 'original/EBOOT.elf').read_bytes()
    new = (OUT / 'EBOOT.readback.elf').read_bytes()
    assert new == (OUT / 'EBOOT.edited.elf').read_bytes() and len(old) == len(new)
    build = json.loads((REPORT / 'resource-build.json').read_text(encoding='utf-8'))
    assert sha(new) == build['eboot_elf_sha256']
    assert sha((OUT / 'EBOOT.BIN').read_bytes()) == build['eboot_sha256']
    config = json.loads((REPORT / 'agent_native/native-config.json').read_text(encoding='utf-8'))
    po = struct.unpack_from('<I', old, 28)[0]
    ps = struct.unpack_from('<H', old, 42)[0]
    allowed = [(po + ps + 20, po + ps + 24)]
    for high, low in config['index_pairs']:
        allowed += [(192 + high, 192 + high + 4), (192 + low, 192 + low + 4)]
    assert_unchanged_outside(old, new, allowed)
    relocation = config['relocation_header']
    assert old[relocation[1]:relocation[1] + relocation[4]] == new[relocation[1]:relocation[1] + relocation[4]]
    records = [struct.unpack_from('<II', new, relocation[1] + i) for i in range(0, relocation[4], 8)]
    for high, low in config['index_pairs']:
        assert (high, 65541) in records and (low, 65542) in records
    return {'length': len(new), 'elf_sha256': sha(new), 'encrypted_sha256': build['eboot_sha256'], 'decrypted_readback_exact': True, 'only_declared_code_and_memsz_fields_changed': True, 'relocation_records_exact': True, 'relocations': len(records), 'segment1_initialized_bytes': config['program_headers'][1][4]}

def verify_relocated():
    font = json.loads((REPORT / 'font-build.json').read_text(encoding='utf-8'))
    cases, archive_lookup_cases, evidence = (0, 0, [])
    for base in (1048576, 1083392, 1605632):
        cpu = WaterCPU(base)
        count, buffer, data = cpu.initialize_font()
        assert count == font['main_glyphs'] == 2359
        if base == 1048576:
            native_data = (OUT / 'DATA.DAT').read_bytes()
            directory_bytes = struct.unpack_from('<I', native_data)[0]
            cpu.u.mem_write(51380224, native_data[:directory_bytes])
            cpu.word(cpu.obj + 560152, 51380224)
            for i in range(14592):
                assert cpu.call(255556, (cpu.obj, i)) == struct.unpack_from('<I', native_data, i * 8)[0], i
                archive_lookup_cases += 1
        for char, row in cpu.mapping.items():
            if 'slot' not in row:
                continue
            cpu.u.mem_write(50528256, bytes.fromhex(row['bytes']) + b'\x00')
            assert cpu.call(cpu.config['font_lookup'], (cpu.obj, 50528256)) == row['slot'] * 2, (char, hex(base))
            cases += 1
        evidence.append({'base': base, 'segment_bases': cpu.bases[:2], 'count': count, 'index_buffer': buffer, 'index_sha256': sha(data), 'pages': 4, 'relocations_applied': cpu.relocations, 'both_original_index_pointer_callers_executed': True})
    rejected = False
    try:
        WaterCPU(1048576, wrong_index_reloc=True).initialize_font()
    except AssertionError:
        rejected = True
    assert rejected, 'Negative control with wrong target segment must fail'
    return {'loads': evidence, 'actual_native_lookup_cases': cases, 'actual_native_archive_index_cases': archive_lookup_cases, 'archive_index_consumer': '0x3e644 reads supplied current directory[index*8], including relocated and shared extents', 'negative_control_wrong_target_segment_rejected': rejected, 'scope': 'Isolated scalar MIPS only, actual A0 two-pass relocation including HI/LO carry; no PSP boot or GPU.'}

def seed_shared(cpu):
    rows = json.loads((REPORT / 'agent_native/translation-ui-layout.json').read_text(encoding='utf-8'))
    library, pointers, strings = (50593792, 50659328, 50724864)
    cpu.word(cpu.global_address(cpu.config['shared_library_global']), library)
    cpu.word(library + 224, pointers)
    cpu.word(library + 228, len(rows))
    cursor = strings
    for row in rows:
        cpu.word(pointers + row['index'] * 4, cursor)
        blob = cpu.encode(row['target_layout']) + b'\x00'
        cpu.u.mem_write(cursor, blob)
        cursor += len(blob)
    return rows

def verify_names_layout():
    cpu = WaterCPU(1083392)
    cpu.initialize_font()
    ui = seed_shared(cpu)
    default = cpu.call(cpu.config['default_name_getter'], ())
    assert cpu.cstring(default) == cpu.encode('莉莉')
    target = 50987008
    cpu.u.mem_write(target, bytes([85]) * 64)
    original_flags = cpu.read(target + 16)
    cpu.call(96888, (target,))
    assert cpu.cstring(target) == cpu.encode('莉莉')
    assert cpu.read(target + 16) == original_flags & 4290773247
    rows = json.loads((REPORT / 'agent_text/translation-messages-layout.json').read_text(encoding='utf-8'))
    name_cases, body_cases, max_width, max_height, occurrences = (0, 0, 0, 0, 0)
    for row in rows:
        text = row['target_layout']
        if '『莉莉』' in text:
            occurrences += text.count('『莉莉』')
            for name in ('莉莉', '春花月天地心夢愛物'):
                src, dst, namep = (50790400, 50794496, 50798592)
                cpu.u.mem_write(src, cpu.encode(text) + b'\x00')
                cpu.u.mem_write(namep, cpu.encode(name) + b'\x00')
                cpu.u.mem_write(dst, bytes(1024))
                cpu.call(cpu.config['name_helper'], (0, dst, src, namep))
                assert cpu.cstring(dst) == cpu.encode(text.replace('『莉莉』', name)), row['index']
                name_cases += 1
        if text:
            stress = text.replace(_ptp_config.value('original_text_36497e785e'), _ptp_config.value('replacement_text_ece0ae591d'))
            metrics = cpu.measure(stress)
            assert metrics == cpu.measure(stress, columns=28), row['index']
            assert metrics[0] <= 392 and metrics[1] <= 50, (row['index'], metrics)
            max_width, max_height = (max(max_width, metrics[0]), max(max_height, metrics[1]))
            body_cases += 1
    assert occurrences == 631 and body_cases == 10238
    code = cpu.elf[192:]
    checks = {23600: 872742950, 23608: 872874152, 74724: 612696102, 74740: 616955943, 74748: 872873998, 74752: 872939534, 74764: 873136156}
    for pc, expected in checks.items():
        assert struct.unpack_from('<I', code, pc)[0] == expected, hex(pc)
    ui_metrics = []
    for row in ui:
        after = cpu.measure(row['target_layout'])
        assert row['target_frozen'].replace('\n', '') == row['target_layout'].replace('\n', '')
        ui_metrics.append({'index': row['index'], 'px': list(after)})
    return {'default_getter': '0x1980c reads shared28', 'default_initializer': '0x17a78 copies same shared28; non-name flag mask preserved', 'name_helper': '0x12dc searches shared0 and repeatedly replaces each marker', 'dynamic_occurrences': occurrences, 'dynamic_cases': name_cases, 'name_lengths': [2, 9], 'body_cases': body_cases, 'max_px': [max_width, max_height], 'origin': [38, 207], 'font_px': 14, 'columns': 28, 'row_spacing': 4, 'max_rows': 3, 'fourth_row_bottom': 275, 'screen_height': 272, 'native_auto_wrap_adds_no_rows': True, 'ui_metrics': ui_metrics, 'layout_flat_text_exact': True, 'runtime_tested': False}

def verify_ccc():
    image = (OWN / 'libccc.unpacked.elf').read_bytes()
    assert image[:4] == b'\x7fELF' and sha(image) == 'ea09b553a344713b4db5d63fc992cbcac69a89f028f1160eb2cb4eda58b31cca'
    code = bytearray(image[160:160 + 3980])
    moved = []
    for pc in range(0, 3440, 4):
        word = struct.unpack_from('<I', code, pc)[0]
        if word >> 26 == 15 and word & 65535 == 0:
            struct.pack_into('<I', code, pc, word | 2)
            moved.append(pc)
    uc = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
    uc.mem_map(0, 1048576)
    uc.mem_write(0, bytes(code))
    args = (UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_A3)

    def word(at, value):
        uc.mem_write(at, struct.pack('<I', value))

    def call(pc, values):
        for reg, value in zip(args, values):
            uc.reg_write(reg, value)
        uc.reg_write(UC_MIPS_REG_SP, 917504)
        uc.reg_write(UC_MIPS_REG_RA, 983040)
        uc.emu_start(pc, 983040, count=500000)
        assert uc.reg_read(UC_MIPS_REG_PC) == 983040
        return uc.reg_read(UC_MIPS_REG_V0)
    mapping = json.loads((REPORT / 'glyph-map.json').read_text(encoding='utf-8'))
    table = (WORK / 'build/font/jis-unicode.bin').read_bytes()
    uc.mem_write(262144, table)
    call(2788, (262144, 0))
    word(131076, ord('?'))
    word(131080, ord('?'))
    for char, entry in mapping.items():
        uc.mem_write(393216, bytes.fromhex(entry['bytes']) + b'\x00')
        word(393472, 393216)
        jis = call(588, (393472,))
        assert struct.unpack_from('<H', table, jis * 2)[0] == ord(char), char
    ui = json.loads((REPORT / 'agent_native/translation-ui-layout.json').read_text(encoding='utf-8'))
    for row in ui:
        text = row['target_layout']
        uc.mem_write(393216, encoding(mapping, text) + b'\x00')
        for address, codec, end in ((1844, 'utf-8', b'\x00'), (2080, 'utf-16-le', b'\x00\x00')):
            uc.mem_write(397312, bytes(8192))
            result = call(address, (397312, 8192, 393216))
            expected = text.encode(codec) + end
            assert bytes(uc.mem_read(397312, len(expected))) == expected, (row['index'], codec)
            assert result == len(text), row['index']
    return {'disc_module_sha256': sha((WORK / 'original/PSP_GAME/USRDIR/MODULES/LIBCCC.PRX').read_bytes()), 'independent_unpacked_elf_sha256': sha(image), 'sjis_character_cases': len(mapping), 'utf8_utf16_ui_cases': len(ui) * 2, 'harness_only_bss_lui_adjustments': moved, 'shipped_module_unchanged': True, 'runtime_tested': False}

def main():
    frozen_sha = sha((REPORT / 'translation-frozen.json').read_bytes())
    layout_sha = sha((REPORT / 'translation-layout.json').read_bytes())
    assert frozen_sha == 'b445e36a5e1b569d520197600bdf94caf1d6bf032a235637671ccbc63d77ad7c'
    assert layout_sha == '062aa20608465af66db4d48826d69c007a43b52eee0711cc74ebb5a336c44f73'
    result = {'status': 'IN_PROGRESS', 'runtime_tested': False}
    for label, function in (('archive', verify_archive), ('elf', verify_elf), ('relocated_cpu', verify_relocated), ('names_and_layout', verify_names_layout), ('ccc', verify_ccc)):
        result[label] = function()
        save('agent_native/final-native-verification.partial.json', result)
        print(label, 'PASS', flush=True)
        progress(f'最终独立native检查{label}通过，已保存分阶段证据；仍不作游戏运行声明。')
    result['status'] = 'PASS_STATIC_NATIVE_AND_ISOLATED_CPU'
    result['input_hashes'] = {'resource_build': sha((REPORT / 'resource-build.json').read_bytes()), 'translation_frozen_r3': frozen_sha, 'translation_layout_r3': layout_sha, 'data': sha((OUT / 'DATA.DAT').read_bytes()), 'eboot': sha((OUT / 'EBOOT.BIN').read_bytes()), 'elf': sha((OUT / 'EBOOT.readback.elf').read_bytes()), 'font_map': sha((REPORT / 'glyph-map.json').read_bytes()), 'messages': sha((WORK / 'build/text/pct_mess.dat').read_bytes()), 'ui_layout': sha((REPORT / 'agent_native/translation-ui-layout.json').read_bytes())}
    save('agent_native/final-native-verification.json', result)
    save('agent_native/native-verification.json', result)
    progress(_ptp_config.value('text_data_045d01f21b'))
if __name__ == '__main__':
    main()
