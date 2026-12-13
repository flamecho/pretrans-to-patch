"""Read original game fonts and v6 native samples; comparison images only."""
import _ptp_source_config_2acd589aad as _ptp_config
from preview_serif import BASE, WORK, sha, dump, progress, subset, independent_decode, compose, SAMPLE, read_font, decode, utf8key, NativeCore, Image, ImageDraw, ImageFont
from preview_zhisong import CONFIGS, REPORT
from pathlib import Path
import json
CURRENT = WORK / 'zhisong_preview_v6_outline'
OUT = WORK / 'zhisong_v6_original_comparison'

def same_grid_panel(cfg, rows):
    width, height = cfg['cell']
    scale = cfg['scale']
    title = {'advfont.ffu': '正文', 'font_Normal.ffu': 'normal', 'sysfont.ffu': 'sys'}[cfg['native']]
    label = ImageFont.truetype(_ptp_config.value('input_c1d3586228'), 24)
    small = ImageFont.truetype(_ptp_config.value('input_c1d3586228'), 21)
    row_height = 42 + height + 18 + height * scale + 24
    panel = Image.new('RGB', (max(1450, width * 10 * scale + 40), 126 + row_height * 2), '#eef0f3')
    draw = ImageDraw.Draw(panel)
    draw.text((20, 10), title + '：原版游戏字库 vs 当前霞鹜致宋 MN', font=label, fill='#142035')
    draw.text((20, 46), f'相同十字：{SAMPLE}  |  同字格 {width}×{height}  |  下方大字为{scale}倍像素放大', font=small, fill='#39465b')
    draw.text((20, 81), '两行均从实际UF字库独立回读；保留各自调色板。字格图用于字形比较，非游戏截图。', font=small, fill='#39465b')
    y = 124
    for caption, images in rows:
        draw.text((20, y), caption + '（先原生字库像素，再放大）', font=small, fill='#142035')
        panel.paste(compose(images, grid=True), (20, y + 36))
        panel.paste(compose(images, grid=True, scale=scale), (20, y + 36 + height + 18))
        y += row_height
    return panel

def body_panel(rows, positions, destination):
    label = ImageFont.truetype(_ptp_config.value('input_c1d3586228'), 24)
    small = ImageFont.truetype(_ptp_config.value('input_c1d3586228'), 21)
    panel = Image.new('RGB', (1400, 585), '#eef0f3')
    draw = ImageDraw.Draw(panel)
    draw.text((20, 10), '正文：原版游戏字体 vs 当前霞鹜致宋 MN', font=label, fill='#142035')
    draw.text((20, 48), f'相同十字：{SAMPLE}；字号35，字符起点间距30.625保持一致。', font=small, fill='#39465b')
    draw.text((20, 82), '实际UF字形＋原程序隔离CPU坐标；每组先原显示尺寸，再4倍放大。非游戏/GPU截图。', font=small, fill='#39465b')
    y = 124
    for caption, images in rows:
        draw.text((20, y), caption, font=small, fill='#142035')
        small_strip = Image.new('RGBA', (315, 35), '#737986')
        large_strip = Image.new('RGBA', (1250, 140), '#737986')
        for image, position in zip(images, positions, strict=True):
            small_strip.alpha_composite(image.resize((35, 35), Image.Resampling.LANCZOS), (round(position['left']), 0))
            large_strip.alpha_composite(image.resize((140, 140), Image.Resampling.LANCZOS), (round(position['left'] * 4), 0))
        panel.paste(small_strip.convert('RGB'), (20, y + 34))
        panel.paste(large_strip.convert('RGB'), (20, y + 80))
        y += 230
    panel.save(destination)

def main():
    assert not OUT.exists(), 'Preserve all earlier images.'
    current_manifest = json.loads((CURRENT / 'preview_manifest.json').read_text('utf-8'))
    origin_manifest = json.loads((WORK / 'zhisong_preview_v2/preview_manifest.json').read_text('utf-8'))
    inputs = {}
    original_fonts, current_fonts = ({}, {})
    for cfg in CONFIGS:
        name = cfg['native']
        original_path = BASE / 'original_fonts' / name
        current_path = CURRENT / (name + '.candidate_sample.ffu')
        original, current = (original_path.read_bytes(), current_path.read_bytes())
        original_expected = next((r for r in origin_manifest['fonts'] if r['native'] == name))['original_font_sha256']
        current_expected = next((r for r in current_manifest['fonts'] if r['native'] == name))['candidate_sample_sha256']
        assert sha(original) == original_expected
        assert sha(current) == current_expected
        inputs[str(original_path)] = original_expected
        inputs[str(current_path)] = current_expected
        original_fonts[name[:-4]], current_fonts[name[:-4]] = (original, current)
    OUT.mkdir()
    progress('按用户要求制作原版游戏字体与当前v6的对比：逐套核对原版字库哈希并回读相同十字；不改变任何字体参数，分别展示正文、normal、sys的同字格和放大效果。')
    records, panels = ([], [])
    body_rows = None
    for cfg in CONFIGS:
        name = cfg['native']
        original_path = OUT / (name + '.original_ten.ffu')
        original_path.write_bytes(subset(original_fonts[name[:-4]], SAMPLE))
        current_path = CURRENT / (name + '.candidate_sample.ffu')
        rows, glyphs = ([], [])
        for caption, path, reference in [('原版游戏字体', original_path, original_fonts[name[:-4]]), ('当前方案：霞鹜致宋 MN（v6）', current_path, current_fonts[name[:-4]])]:
            parsed = read_font(path.read_bytes())
            full = read_font(reference)
            images = []
            for char in SAMPLE:
                image, proof = independent_decode(path, char)
                other, glyph = decode(parsed, char)
                source_glyph = full['glyphs'][full['mapping'][utf8key(char)]]
                assert image.tobytes() == other.tobytes()
                assert glyph['bytes'] == source_glyph['bytes']
                assert [glyph['width'], glyph['height']] == cfg['cell']
                images.append(image)
                glyphs.append({'row': caption, 'char': char, **proof})
            rows.append((caption, images))
        panel = same_grid_panel(cfg, rows)
        image_path = OUT / (name + '_原版游戏_vs_当前方案_十字.png')
        panel.save(image_path)
        panels.append(panel)
        records.append({'native': name, 'cell': cfg['cell'], 'image': str(image_path), 'original_sample': str(original_path), 'original_sample_sha256': sha(original_path.read_bytes()), 'original_full_sha256': inputs[str(BASE / 'original_fonts' / name)], 'current_sample_sha256': inputs[str(current_path)], 'glyph_records': glyphs})
        if name == 'advfont.ffu':
            body_rows = rows
    original_core = NativeCore(original_fonts)
    current_core = NativeCore(current_fonts)
    original_body = original_core.render(SAMPLE, index=1, size=35, spacing=-10, line_spacing=0)
    current_body = current_core.render(SAMPLE, index=1, size=35, spacing=-10, line_spacing=0)
    assert original_body == current_body
    assert original_body['glyph_count'] == 10
    assert original_body['glyphs'][1]['x'] - original_body['glyphs'][0]['x'] == 30.625
    body = OUT / '正文_原版游戏字体_vs_当前霞鹜致宋_十字.png'
    body_panel(body_rows, original_body['glyphs'], body)
    other = OUT / 'normal_sys_原版游戏字体_vs_当前霞鹜致宋_十字.png'
    composite = Image.new('RGB', (max((p.width for p in panels[1:])), sum((p.height for p in panels[1:]))), '#eef0f3')
    y = 0
    for panel in panels[1:]:
        composite.paste(panel, (0, y))
        y += panel.height
    composite.save(other)
    for path, digest in inputs.items():
        assert sha(Path(path).read_bytes()) == digest
    report = {'status': 'comparison-images-only-awaiting-user-approval', 'sample': SAMPLE, 'sample_characters': 10, 'candidate_revision': 'v6', 'fonts': records, 'input_hashes': inputs, 'original_and_current_body_positions_equal': True, 'native_body_measurement': original_body, 'body': str(body), 'other_fonts': str(other), 'font_parameters_changed': False, 'full_fonts_baked': False, 'new_patch_built': False, 'runtime_tested': False, 'generator': str(Path(__file__)), 'generator_sha256': sha(Path(__file__).read_bytes())}
    dump(OUT / 'comparison_manifest.json', report)
    dump(REPORT / '原版游戏_vs_v6_十字对比记录.json', report)
    progress('原版游戏字体与v6当前方案对比图已生成：三套相同十字按同字格回读，正文原版与候选原生坐标一致，步长30.625保持。当前仅新增对比图，未改字库或补丁。')
    print(json.dumps({'body': str(body), 'other_fonts': str(other)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
