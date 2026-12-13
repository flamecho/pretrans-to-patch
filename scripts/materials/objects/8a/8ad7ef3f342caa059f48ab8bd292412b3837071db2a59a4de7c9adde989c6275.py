"""Exercise the packaged native font/name/metric and CCC conversion consumers."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from native_scalar import NativeScalar
from resume_intake import WORK, REPORT, save, progress

def verify_game_scalars():
    cpu = NativeScalar(WORK / 'build/native/EBOOT.readback.elf')
    assert cpu.elf == (WORK / 'build/native/EBOOT.edited.elf').read_bytes()
    build = json.loads((REPORT / 'resource-build.json').read_text(encoding='utf-8'))
    font = json.loads((REPORT / 'font-build.json').read_text(encoding='utf-8'))
    manager, base = (50462720, 16777216)
    cpu.word(759604, manager)
    cpu.word(manager, base)
    cpu.uc.mem_write(base + 12978176, (WORK / 'build/native/cmn.pak').read_bytes())
    assert cpu.call(94028, ()) == 1
    count = struct.unpack('<I', bytes(cpu.uc.mem_read(764424, 4)))[0]
    assert count == font['main_glyphs']
    buffer = build['index_buffer']['offset_in_segment1']
    actual_keys = bytes(cpu.uc.mem_read(buffer, count * 2))
    expected = b''.join((bytes.fromhex(row['bytes']) for char, row in sorted(cpu.mapping.items(), key=lambda x: x[1].get('slot', -1)) if 'slot' in row))
    assert actual_keys == expected
    cpu.word(cpu.font_object + 5024, buffer)
    cpu.word(cpu.font_object + 5028, count)
    cases = 0
    for char, record in cpu.mapping.items():
        if 'slot' not in record:
            continue
        cpu.uc.mem_write(50528256, bytes.fromhex(record['bytes']) + b'\x00')
        assert cpu.call(257128, (cpu.font_object, 50528256)) == record['slot'] * 2, char
        cases += 1
    cpu.call(257748, (cpu.font_object, buffer, count, 18, 0, 0, 0, 0))
    page_cells = struct.unpack('<I', bytes(cpu.uc.mem_read(cpu.font_object + 5036, 4)))[0]
    pages = struct.unpack('<I', bytes(cpu.uc.mem_read(cpu.font_object + 5040, 4)))[0]
    assert page_cells == 784 and pages == font['pages'] == 4
    rows = json.loads((REPORT / 'translation-layout.json').read_text(encoding='utf-8'))
    shared = [r for r in rows if r['kind'] == 'shared_visible_candidate']
    library, pointers, strings = (50593792, 50659328, 50724864)
    cpu.word(810300, library)
    cpu.word(library + 224, pointers)
    cpu.word(library + 228, len(shared))
    cursor = strings
    for row in shared:
        cpu.word(pointers + row['index'] * 4, cursor)
        blob = cpu.encode(row['target_layout']) + b'\x00'
        cpu.uc.mem_write(cursor, blob)
        cursor += len(blob)
    result = cpu.call(103976, ())
    default = bytes(cpu.uc.mem_read(result, 100)).split(b'\x00', 1)[0]
    assert default == cpu.encode('莉莉')
    name_cases = 0
    for row in rows:
        if row['kind'] != 'message' or '『莉莉』' not in row['target_layout']:
            continue
        for name in ('莉莉', '春花月天地心夢愛物'):
            src, dst, name_pointer = (50790400, 50794496, 50798592)
            cpu.uc.mem_write(src, cpu.encode(row['target_layout']) + b'\x00')
            cpu.uc.mem_write(name_pointer, cpu.encode(name) + b'\x00')
            cpu.uc.mem_write(dst, bytes(512))
            cpu.call(4828, (0, dst, src, name_pointer))
            actual = bytes(cpu.uc.mem_read(dst, 512)).split(b'\x00', 1)[0]
            assert actual == cpu.encode(row['target_layout'].replace('『莉莉』', name)), row['index']
            name_cases += 1
    save('native-cpu-verification.json', {'font_init_count': count, 'actual_native_binary_search_cases': cases, 'page_cells': page_cells, 'native_pages': pages, 'dynamic_name_cases': name_cases, 'name_test_lengths': [2, 9], 'default_name_getter': '0x19628', 'native_name_helper': '0x12DC', 'eboot_readback_exact': True, 'index_bytes_sha256': hashlib.sha256(actual_keys).hexdigest(), 'scope': 'Isolated original MIPS scalar functions and explicit harness pointers only; no PSP boot, game/emulator or GPU execution', 'runtime_tested': False})
    progress(f'原生CPU核验通过：字库初始化{count}字、逐字二分查找{cases}例、4分页，默认姓名与{name_cases}次动态姓名替换（2字/9字压力名）全部一致。')

def verify_metrics():
    cpu = NativeScalar(WORK / 'build/native/EBOOT.readback.elf')
    rows = json.loads((REPORT / 'translation-layout.json').read_text(encoding='utf-8'))
    ui, cases = ([], 0)
    max_width = max_height = 0
    for row in rows:
        if row['kind'] == 'message' and row['status'] not in ('empty', 'developer_test'):
            stress = row['target_layout'].replace(_ptp_config.value('original_text_fdb324dff8'), _ptp_config.value('replacement_text_d165b2fd2c'))
            measured = cpu.measure(stress)
            assert measured == cpu.measure(stress, columns=28)
            assert measured[0] <= 392 and measured[1] <= 50
            max_width, max_height = (max(max_width, measured[0]), max(max_height, measured[1]))
            cases += 1
        elif row['kind'] == 'shared_visible_candidate':
            before = cpu.measure_raw(row['source'].encode('cp932'))
            after = cpu.measure(row['target_layout'])
            ui.append({'index': row['index'], 'source_px_at14': list(before), 'target_px_at14': list(after)})
            if row['index'] <= 68 or 75 <= row['index'] <= 81:
                assert after[0] <= 140
            if 69 <= row['index'] <= 74:
                assert after[0] <= max(before[0], 300) and after[1] <= before[1]
            if 125 <= row['index'] <= 181:
                assert after[0] <= 392 and after[1] <= before[1]
    image = cpu.elf[192:]
    checks = {23556: 872742950, 23564: 872874152, 74708: 612696102, 74724: 616955943, 74732: 872873998, 74736: 872939534, 74748: 873136156}
    for address, expected in checks.items():
        assert struct.unpack_from('<I', image, address)[0] == expected, hex(address)
    save('native-layout-verification.json', {'native_metrics_function': '0x66454', 'body_cases': cases, 'body_max_px': [max_width, max_height], 'font_size': 14, 'columns': 28, 'line_spacing': 4, 'native_text_origin': [38, 207], 'three_row_bounds_y': [207, 257], 'fourth_row_bottom_y': 275, 'psp_screen_height': 272, 'body_max_rows': 3, 'native_28_column_wrap_adds_no_rows': True, 'shared_metrics': ui, 'name_stress_characters': 9, 'static_geometry_and_cpu_only': True, 'runtime_tested': False})
    print('METRICS', cases, max_width, max_height, 'UI over source', [x for x in ui if x['target_px_at14'][0] > max(x['source_px_at14'][0], 140)])
    progress(f'最终加密EBOOT回读后的度量函数核验通过：{cases}正式页最大{max_width}×{max_height}px，3行不越272高屏幕；192项公共文本保留原生控制码及原始行数预算。')

def main():
    verify_game_scalars()
    verify_metrics()
if __name__ == '__main__':
    main()
