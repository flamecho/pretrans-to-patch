"""Validate approved samples and final-font lookup/raster on current MIPS code."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json
from pathlib import Path
from hyakki_intake import WORK, REPORT, progress, save_json, sha256, load_cpk
import hyakki_font_preview as codec
from hyakki_native_cpu import NativeCPU
from hyakki_resource_cpu import add_memcpy
ROOT = WORK / 'build_v0_1_2'
PREVIEW = REPORT / '字体预览_寒蝉全圆_v1_20261209_run5'
CPK = ROOT / 'replacements/PSP_GAME/USRDIR/DATA/DATA0.cpk'
IMAGE = (WORK / 'build/translated_EBOOT.elf').read_bytes()[192:]

def verify_fonts():
    proof = json.loads((ROOT / 'chillround_font_build_proof.json').read_text('utf-8'))
    samples = json.loads((PREVIEW / 'preview_manifest.json').read_text('utf-8'))
    samples_by_name = {row['file']: row for row in samples['font_samples']}
    results = []
    sentence = '睁开眼睛。映入眼帘的是看惯了的、自己房间的天花板。'
    for row in proof['fonts']:
        blob = Path(row['path']).read_bytes()
        assert sha256(blob) == row['target_sha256']
        full = codec.read_fnt(blob)
        sample_path = PREVIEW / 'native_fnt_samples' / row['name']
        sample_blob = sample_path.read_bytes()
        approved = samples_by_name[row['name']]
        assert sha256(sample_blob) == approved['candidate_fnt_sha256']
        sample = codec.read_fnt(sample_blob)
        for cp, glyph in sample['glyphs'].items():
            final = full['glyphs'][cp]
            assert final['record'][:7] == glyph['record'][:7] and final['payload'] == glyph['payload'], (row['name'], cp)
        cpu = NativeCPU(IMAGE)
        obj = cpu.alloc(256)
        raw = cpu.alloc(len(blob))
        cpu.uc.mem_write(raw, blob)
        cpu.call(71280, obj)
        assert cpu.call(71424, obj, raw) == 1
        for cp, glyph in full['glyphs'].items():
            pointer = cpu.call(71548, obj, cp)
            assert pointer and bytes(cpu.uc.mem_read(pointer, 10)) == glyph['record'], (row['name'], cp)
            assert cpu.call(70848, obj, cp) == glyph['advance']
        assert cpu.call(71548, obj, 65535) == 0
        selected = set(sample['glyphs'])
        selected.update((ord(c) for c in sentence + '，。！？：；、（）「」『』……——·♡ヴ㏍' if ord(c) in full['glyphs']))
        geometries = {}
        for cp, glyph in full['glyphs'].items():
            geometries.setdefault((glyph['width'], glyph['height'], glyph['left'], glyph['top']), cp)
        selected.update(geometries.values())
        stride = 64
        height = 96
        dest = cpu.alloc(stride * height)
        for cp in sorted(selected):
            glyph = full['glyphs'][cp]
            width, rows = (glyph['width'], glyph['height'])
            for origin in (16, 17):
                expected = bytearray(stride * height)
                cpu.uc.mem_write(dest, bytes(expected))
                advance = cpu.call(71880, obj, dest + 8 * stride, origin, 0, stride, cp)
                assert advance == glyph['advance']
                for y in range(rows):
                    for x in range(width):
                        index = y * width + x
                        packed = glyph['payload'][index // 2]
                        value = packed >> 4 if index % 2 == 0 else packed & 15
                        dx, dy = (origin + glyph['left'] + x, 8 + glyph['top'] + y)
                        assert 0 <= dx < stride * 2 and 0 <= dy < height
                        at, shift = (dy * stride + dx // 2, (dx & 1) * 4)
                        expected[at] = expected[at] & ~(15 << shift) | value << shift
                actual = bytes(cpu.uc.mem_read(dest, len(expected)))
                assert actual == bytes(expected), (row['name'], f'U+{cp:04X}', origin, next(((i, a, b) for i, (a, b) in enumerate(zip(actual, expected)) if a != b)))
        results.append({'font': row['name'], 'sha256': sha256(blob), 'all_native_glyph_lookups': len(full['glyphs']), 'all_advances_exact': True, 'approved_glyphs_exact': len(sample['glyphs']), 'native_raster_glyphs_checked': len(selected), 'destination_even_and_odd_x_checked': True, 'all_distinct_storage_geometries_checked': len(geometries)})
        save_json(ROOT / 'native_font_check_checkpoint.json', results)
        print('PASS native font', row['name'], len(selected), 'raster glyphs', flush=True)
        progress(f'v0.1.2原生CPU字库校验{len(results)}/18：全部字符查找/字步、批准十字和{len(selected)}个代表字形的双对齐绘字逐像素一致。')
    result = {'status': 'PASS', 'current_translated_elf_sha256': sha256((WORK / 'build/translated_EBOOT.elf').read_bytes()), 'lookup_function': '0x1177C', 'raster_function': '0x118C8', 'fonts': results, 'runtime_tested': False, 'scope': 'Isolated MIPS CPU calls; not game/GPU execution.'}
    save_json(ROOT / 'native_font_cpu_proof_v0.1.2.json', result)
    save_json(REPORT / 'native_font_cpu_proof_v0.1.2.json', result)

def verify_toc():
    helper = load_cpk()
    archive = helper.CPK(str(CPK))
    raw = bytes(archive.toc.raw[:archive.toc.table_size + 8])
    cpu = NativeCPU(IMAGE)
    add_memcpy(cpu)
    allocator = cpu.alloc(16)
    cpu.write_word(allocator, 120296)
    cpu.write_word(allocator + 8, 26120)
    src = cpu.alloc(len(raw))
    cpu.uc.mem_write(src, raw)
    handle = cpu.call(941104, allocator, src, len(raw))
    assert handle
    obj, header, output = (cpu.alloc(48), cpu.alloc(128), cpu.alloc(64))
    cpu.uc.mem_write(header + 96, 7 .to_bytes(2, 'little'))
    cpu.write_word(obj + 8, header)
    cpu.write_word(obj, handle)
    cpu.write_word(obj + 4, len(archive.entries))
    checked = []
    for index, entry in enumerate(archive.entries):
        assert cpu.call(830560, obj, output, index) == 1
        values = (cpu.word(output + 8), cpu.word(output + 12), cpu.word(output + 16) | cpu.word(output + 20) << 32)
        assert values == (entry['FileSize'], entry['ExtractSize'], entry['offset'])
        checked.append({'id': entry['id'], 'packed_size': values[0], 'extract_size': values[1], 'offset': values[2]})
    archive.f.close()
    save_json(REPORT / 'native_cpk_cpu_proof_v0.1.2.json', {'status': 'PASS', 'cpk_sha256': sha256(CPK.read_bytes()), 'all_final_toc_entries_checked': len(checked), 'entries': checked, 'current_translated_executable': True, 'runtime_tested': False})
    progress('v0.1.2最终CPK的5077项偏移和大小由当前译后程序的原生UTF/TOC函数精确回读。')
if __name__ == '__main__':
    verify_fonts()
    verify_toc()
