"""Body white fill one step stronger; v6 outer alpha and other faces frozen."""
import _ptp_source_config_2acd589aad as _ptp_config
from preview_serif import BASE, WORK, sha, dump, progress, subset, independent_decode, compose, SAMPLE, read_font, decode, utf8key, NativeCore, Image, ImageDraw, ImageFont
from preview_zhisong import CONFIGS, FACE, REPORT
from white_fill_only_v5 import thicken_white
from pathlib import Path
import json
import numpy as np
PREVIOUS = WORK / 'zhisong_preview_v6_outline'
OUT = WORK / 'zhisong_preview_v7_body_white'
EXTRAS = '少女，爱与希望。0123ABC！……——「」'

def white_mass(image):
    rgba = np.asarray(image, dtype=np.int64)
    return int((rgba[:, :, 0] * rgba[:, :, 3]).sum())

def render_body(rows, positions, destination):
    label = ImageFont.truetype(_ptp_config.value('input_0b33384d2f'), 24)
    small = ImageFont.truetype(_ptp_config.value('input_0b33384d2f'), 21)
    panel = Image.new('RGB', (1400, 125 + 230 * len(rows)), '#eef0f3')
    draw = ImageDraw.Draw(panel)
    draw.text((20, 10), '正文：白色笔画加粗一档，黑色外轮廓保持', font=label, fill='#142035')
    draw.text((20, 47), f'相同十字：{SAMPLE}；字号35，字符起点间距30.625保持。', font=small, fill='#39465b')
    draw.text((20, 82), '实际UF字形＋原函数CPU坐标；先原显示尺寸，再4倍放大。静态预览，非游戏截图。', font=small, fill='#39465b')
    y = 124
    for caption, images in rows:
        draw.text((20, y), caption, font=small, fill='#142035')
        normal = Image.new('RGBA', (315, 35), '#737986')
        enlarged = Image.new('RGBA', (1250, 140), '#737986')
        for image, position in zip(images, positions, strict=True):
            normal.alpha_composite(image.resize((35, 35), Image.Resampling.LANCZOS), (round(position['left']), 0))
            enlarged.alpha_composite(image.resize((140, 140), Image.Resampling.LANCZOS), (round(position['left'] * 4), 0))
        panel.paste(normal.convert('RGB'), (20, y + 34))
        panel.paste(enlarged.convert('RGB'), (20, y + 80))
        y += 230
    panel.save(destination)

def main():
    assert not OUT.exists(), 'Preserve all earlier revisions.'
    previous_manifest = json.loads((PREVIOUS / 'preview_manifest.json').read_text('utf-8'))
    origin_manifest = json.loads((WORK / 'zhisong_preview_v2/preview_manifest.json').read_text('utf-8'))
    thick_manifest = json.loads((WORK / 'zhisong_preview_v4_white/preview_manifest.json').read_text('utf-8'))
    assert sha(FACE.read_bytes()) == previous_manifest['font_sha256']
    package = Path(previous_manifest['baseline_package'])
    assert sha(package.read_bytes()) == previous_manifest['baseline_package_sha256']
    sources, inputs = ({}, {})
    for record in previous_manifest['fonts']:
        path = Path(record['candidate_sample'])
        raw = path.read_bytes()
        assert sha(raw) == record['candidate_sample_sha256']
        sources[record['native']] = raw
        inputs[str(path)] = sha(raw)
    original_path = BASE / 'original_fonts/advfont.ffu'
    original = original_path.read_bytes()
    assert sha(original) == origin_manifest['fonts'][0]['original_font_sha256']
    inputs[str(original_path)] = sha(original)
    thick_record = next((r for r in thick_manifest['fonts'] if r['native'] == 'advfont.ffu'))
    thick_path = Path(thick_record['candidate_sample'])
    thick_raw = thick_path.read_bytes()
    assert sha(thick_raw) == thick_record['candidate_sample_sha256']
    inputs[str(thick_path)] = sha(thick_raw)
    thick_font = read_font(thick_raw)
    OUT.mkdir()
    cfg = {**CONFIGS[0], 'embolden': 0.5}
    before = read_font(sources['advfont.ffu'])
    chars = list(dict.fromkeys(SAMPLE + EXTRAS))
    changes, raster_proofs, retained = ({}, [], [])
    for char in chars:
        if char.isascii():
            retained.append(char)
            continue
        changes[char], proof = thicken_white(char, before, cfg, FACE, 0.75)
        raster_proofs.append(proof)
    paths = {}
    for name, source in sources.items():
        path = OUT / (name + '.candidate_sample.ffu')
        path.write_bytes(subset(source, chars, changes) if name == 'advfont.ffu' else source)
        paths[name] = path
        if name != 'advfont.ffu':
            assert path.read_bytes() == source
    candidate = paths['advfont.ffu']
    after = read_font(candidate.read_bytes())
    assert before['mapping'] == after['mapping']
    assert before['prefix'] == after['prefix'] and before['footer'] == after['footer']
    checked, comparisons = ([], [])
    for char in chars:
        old_image, old_g = decode(before, char)
        image, new_g = decode(after, char)
        independent, proof = independent_decode(candidate, char)
        assert image.tobytes() == independent.tobytes()
        assert (old_g['width'], old_g['height']) == (new_g['width'], new_g['height'])
        assert old_g['bytes'][old_g['pixel_bytes']:] == new_g['bytes'][new_g['pixel_bytes']:]
        old_rgba, new_rgba = (np.asarray(old_image), np.asarray(image))
        assert np.array_equal(old_rgba[:, :, 3], new_rgba[:, :, 3])
        assert np.array_equal(old_rgba[old_rgba[:, :, 3] < 255], new_rgba[old_rgba[:, :, 3] < 255])
        assert (new_rgba[:, :, :3] >= old_rgba[:, :, :3]).all()
        if char in retained:
            assert old_g['bytes'] == new_g['bytes']
        if char in SAMPLE:
            high = decode(thick_font, char)[0]
            low_mass, new_mass, high_mass = [white_mass(im) for im in (old_image, image, high)]
            assert low_mass < new_mass < high_mass, (char, low_mass, new_mass, high_mass)
            comparisons.append({'char': char, 'previous_white_mass': low_mass, 'current_white_mass': new_mass, 'previous_overthick_white_mass': high_mass})
        checked.append({'char': char, **proof})
    old_core = NativeCore({k[:-4]: v for k, v in sources.items()})
    new_core = NativeCore({k[:-4]: p.read_bytes() for k, p in paths.items()})
    old_measurement = old_core.render(SAMPLE, index=1, size=35, spacing=-10, line_spacing=0)
    new_measurement = new_core.render(SAMPLE, index=1, size=35, spacing=-10, line_spacing=0)
    assert old_measurement == new_measurement and new_measurement['glyph_count'] == 10
    assert new_measurement['glyphs'][1]['x'] - new_measurement['glyphs'][0]['x'] == 30.625
    original_sample = OUT / 'advfont.ffu.original_ten.ffu'
    original_sample.write_bytes(subset(original, SAMPLE))
    rows = []
    for caption, path in [('原版游戏字体（参照）', original_sample), ('上次正文：白色较细（v6）', PREVIOUS / 'advfont.ffu.candidate_sample.ffu'), ('本次正文：白色加粗一档，黑色外轮廓不变（v7）', candidate)]:
        images = [independent_decode(path, c)[0] for c in SAMPLE]
        rows.append((caption, images))
    body = OUT / '正文_原版_上次_本次白色加粗_十字.png'
    render_body(rows, new_measurement['glyphs'], body)
    cell = Image.new('RGB', (1640, 125 + 212 * len(rows)), '#eef0f3')
    draw = ImageDraw.Draw(cell)
    label = ImageFont.truetype(_ptp_config.value('input_0b33384d2f'), 23)
    draw.text((20, 12), '正文同字格：80×80，2倍像素放大；字格、基线、描边外轮廓不变', font=label, fill='#142035')
    draw.text((20, 50), '原版 / v6 / v7：少女王子物語夢愛希望。实际UF独立回读，非游戏截图。', font=label, fill='#39465b')
    y = 104
    for caption, images in rows:
        draw.text((20, y), caption, font=label, fill='#142035')
        cell.paste(compose(images, grid=True, scale=2), (20, y + 36))
        y += 212
    cell_path = OUT / '正文_同字格_白色加粗_十字.png'
    cell.save(cell_path)
    extra_rows = []
    for path in [PREVIOUS / 'advfont.ffu.candidate_sample.ffu', candidate]:
        extra_rows.append([independent_decode(path, c)[0] for c in EXTRAS])
    extra_panel = Image.new('RGB', (sum((i.width for i in extra_rows[0])) * 2 + 40, 440), '#eef0f3')
    draw = ImageDraw.Draw(extra_panel)
    for index, (caption, images) in enumerate(zip(('上次正文 / 标点数字', '本次正文 / 标点数字'), extra_rows, strict=True)):
        y = 10 + index * 210
        draw.text((20, y), caption, font=label, fill='#142035')
        extra_panel.paste(compose(images, scale=2), (20, y + 35))
    extra_path = OUT / '正文_白色加粗_标点数字对比.png'
    extra_panel.save(extra_path)
    for path, digest in inputs.items():
        assert sha(Path(path).read_bytes()) == digest
    assert sha(package.read_bytes()) == previous_manifest['baseline_package_sha256']
    fonts = []
    for name, path in paths.items():
        fonts.append({'native': name, 'candidate_sample': str(path), 'candidate_sample_sha256': sha(path.read_bytes()), 'byte_identical_to_v6': name != 'advfont.ffu'})
    report = {'status': 'preview-awaiting-user-approval', 'user_feedback': '正文白色加粗，黑色保持', 'sample': SAMPLE, 'sample_characters': 10, 'font': str(FACE), 'font_sha256': sha(FACE.read_bytes()), 'baseline_package': str(package), 'baseline_package_sha256': previous_manifest['baseline_package_sha256'], 'fill_embolden_before': 0.5, 'fill_embolden_after': 0.75, 'alpha_and_partial_alpha_black_edges_byte_identical': True, 'native_dimensions_palette_mapping_footer_and_extras_frozen': True, 'body_metric_before_equals_after': True, 'native_body_measurement': new_measurement, 'fonts': fonts, 'required_sample_checks': checked, 'raster_checks': raster_proofs, 'sample_mass_comparisons': comparisons, 'retained_ascii': retained, 'white_mass_increase_vs_v6_percent': round((sum((r['current_white_mass'] for r in comparisons)) / sum((r['previous_white_mass'] for r in comparisons)) - 1) * 100, 3), 'body': str(body), 'same_grid': str(cell_path), 'punctuation': str(extra_path), 'preserved_input_hashes': inputs, 'full_fonts_baked': False, 'new_patch_built': False, 'runtime_tested': False, 'text_and_line_controls_unchanged': True, 'generator': str(Path(__file__)), 'generator_sha256': sha(Path(__file__).read_bytes())}
    dump(OUT / 'preview_manifest.json', report)
    dump(REPORT / '正文白色加粗_v7_预览记录.json', report)
    with (REPORT / '进度.md').open('a', encoding='utf-8') as handle:
        handle.write(_ptp_config.value('text_data_cafb0549c6'))
    progress(_ptp_config.value('text_data_155c41c23d'))
    print(json.dumps({'body': str(body), 'same_grid': str(cell_path), 'white_increase_vs_v6_percent': report['white_mass_increase_vs_v6_percent']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
