"""Read back uniform FFUs through the independent decoder and native reader.

This verifies preview candidates only; it neither builds nor installs a patch.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2acd589aad as _ptp_config
from context import *
from font_format import decode
from native_core import NativeCore
from PIL import Image, ImageDraw, ImageFont

def main():
    manifest = json.loads((TASK / 'uniform_font_candidate_manifest.json').read_text('utf-8'))
    required = set(json.loads((TASK / 'required_characters.json').read_text('utf-8')))
    required.update(manifest['sample'])
    by_name = {row['file']: row for row in manifest['fonts']}
    names = ('sysfont', 'advfont', 'font_Normal')
    raw_fonts = {name: (TASK / 'uniform_font_candidate' / (name + '.ffu')).read_bytes() for name in names}
    core = NativeCore(raw_fonts)
    address = core.arena + 1310720
    proofs = []
    for index, name in enumerate(names):
        raw = raw_fonts[name]
        expected = by_name[name + '.ffu']
        assert sha(raw) == expected['candidate_sha256']
        source = Path(expected['source_outline'])
        assert sha(source.read_bytes()) == expected['source_outline_sha256']
        font = read_font(raw)
        original = read_font((TASK / 'v1_0_0_fonts' / (name + '.ffu')).read_bytes())
        assert font['prefix'] == original['prefix']
        assert font['footer'] == original['footer']
        assert len(expected['source_raster_record_hashes']) == len([char for char in required if not char.isspace()])
        native_results = []
        ink_bounds = []
        for char in sorted(required):
            bitmap, glyph = decode(font, char)
            digest = sha(struct.pack('<2I', glyph['width'], glyph['height']) + glyph['bytes'])
            if char.isspace():
                before = original['glyphs'][original['mapping'][utf8key(char)]]
                assert glyph['bytes'] == before['bytes']
                assert (glyph['width'], glyph['height']) == (before['width'], before['height'])
            else:
                assert digest == expected['source_raster_record_hashes'][char]
                bbox = bitmap.getchannel('A').getbbox()
                assert bbox is not None, ('blank required nonspace glyph', name, char)
                ink_bounds.append({'char': char, 'ink_bounds': bbox})
            core.cpu.mem_write(address, bytes(8))
            result = core.invoke(1227408, [core.font_states[index], utf8key(char), address, address + 4])
            sizes = list(struct.unpack('<2I', core.cpu.mem_read(address, 8)))
            assert result == 1 and sizes == [glyph['width'], glyph['height']], (name, char, result, sizes)
            native_results.append([char, *sizes])
        required_keys = {utf8key(char) for char in required}
        preserved = 0
        for key, old_index in original['mapping'].items():
            assert font['mapping'][key] == old_index
            if key not in required_keys:
                before, after = (original['glyphs'][old_index], font['glyphs'][old_index])
                assert (before['width'], before['height'], before['bytes']) == (after['width'], after['height'], after['bytes'])
                preserved += 1
        placement = core.render(manifest['sample'], index=index, size=35, spacing=-10, line_spacing=0)
        assert placement['glyph_count'] == len(manifest['sample'])
        for char, node in zip(manifest['sample'], placement['glyphs'], strict=True):
            glyph = font['glyphs'][font['mapping'][utf8key(char)]]
            assert node['char'] == char
            assert abs(node['right'] - node['left'] - glyph['width'] * 35 / glyph['height']) < 0.001
        proofs.append({'font': name + '.ffu', 'candidate_sha256': sha(raw), 'native_lookup_characters_checked': len(native_results), 'native_results_sha256': sha(json.dumps(native_results, ensure_ascii=False).encode('utf-8')), 'nonblank_source_raster_records_verified': len(ink_bounds), 'unused_original_records_preserved': preserved, 'ink_bounds': ink_bounds, 'sample_placement': placement})
        record(f'{name}统一候选原生读取检查通过：{len(required)}字映射和尺寸一致，{len(ink_bounds)}个非空白字形均与同一中文源字体的生成记录相符。')
    source_preview = Path(manifest['preview'])
    preview = Image.open(source_preview).convert('RGB')
    labelled = Image.new('RGB', (preview.width, preview.height + 54), '#edf0f4')
    labelled.paste(preview, (0, 54))
    draw = ImageDraw.Draw(labelled)
    label = ImageFont.truetype(_ptp_config.value('input_77a90ea0c2'), 24)
    draw.text((20, 12), '统一候选字体：霞鹜文楷  /  LXGWWenKai-Regular.ttf', font=label, fill='#1a2535')
    labelled_path = TASK / '统一字体候选_三套实际字库十字对照_标注.png'
    assert not labelled_path.exists()
    labelled.save(labelled_path)
    (REPORT_DIR / labelled_path.name).write_bytes(labelled_path.read_bytes())
    report = {'status': 'preview-verified-awaiting-user-confirmation', 'preview': str(labelled_path), 'preview_sha256': sha(labelled_path.read_bytes()), 'sample': manifest['sample'], 'source_family': '霞鹜文楷', 'fonts': proofs, 'runtime_tested': False, 'game_os_gpu_executed': False, 'new_patch_produced': False}
    save('uniform_font_preview_verification.json', report)
    dump('统一字体候选原生检查.json', report, REPORT_DIR)
    record('混合字形修正候选已完成三套实际字库十字预览及原生读取检查；等待用户确认此预览后继续，当前未制作新的补丁包，旧成品和工作目录均保留。')
    print(json.dumps({'status': report['status'], 'preview': report['preview'], 'required_with_sample': len(required), 'fonts': [{key: value for key, value in row.items() if key not in ('ink_bounds', 'sample_placement')} for row in proofs], 'runtime_tested': False, 'new_patch_produced': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
