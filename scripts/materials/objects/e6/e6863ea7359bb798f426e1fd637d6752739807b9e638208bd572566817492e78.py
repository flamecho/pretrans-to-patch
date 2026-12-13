"""Write/read back small white-fill-only samples; never produce a full patch."""
import _ptp_source_config_2acd589aad as _ptp_config
from preview_serif import BASE, WORK, ROOT, sha, dump, progress, subset, independent_decode, compose, SAMPLE, read_font, decode, utf8key, NativeCore, Image, ImageDraw, ImageFont
from preview_zhisong import CONFIGS, FACE, REPORT
from white_fill_only import thicken_white
import json
from pathlib import Path
import numpy as np
PREVIOUS = WORK / 'zhisong_preview_v2'
OUT = WORK / 'zhisong_preview_v4_white'
FILL = {'advfont.ffu': 1.0, 'font_Normal.ffu': 1.25, 'sysfont.ffu': 0.5}
EXTRAS = '少女，爱与希望。0123ABC！……——「」'

def panel_for(cfg, rows, destination):
    w, h = cfg['cell']
    scale = cfg['scale']
    panel = Image.new('RGB', (max(1450, 10 * w * scale + 40), 135 + len(rows) * (h * scale + 51)), '#eef0f3')
    draw = ImageDraw.Draw(panel)
    label = ImageFont.truetype(_ptp_config.value('input_611ca838c7'), 24)
    small = ImageFont.truetype(_ptp_config.value('input_611ca838c7'), 21)
    draw.text((20, 10), cfg['native'] + '：霞鹜致宋 MN / 仅加粗白色笔画', font=label, fill='#142035')
    draw.text((20, 47), f'同十字：{SAMPLE}  |  原字格 {w}×{h}  |  {scale}倍像素放大', font=small, fill='#39465b')
    desc = '黑边透明度逐像素不变；字号、字格、基线、字距保持。' if cfg['outline'] else '此套本身没有黑描边，仅增加白色笔画覆盖；原字格、基线、字距保持。'
    draw.text((20, 80), desc + '非游戏截图。', font=small, fill='#39465b')
    y = 122
    for caption, images in rows:
        draw.text((20, y), caption, font=small, fill='#142035')
        panel.paste(compose(images, grid=True, scale=scale), (20, y + 32))
        y += h * scale + 51
    panel.save(destination)
    return panel

def body_panel(rows, measured, destination):
    small = ImageFont.truetype(_ptp_config.value('input_611ca838c7'), 22)
    panel = Image.new('RGB', (1400, 125 + len(rows) * 185), '#eef0f3')
    draw = ImageDraw.Draw(panel)
    draw.text((20, 12), '正文十字：霞鹜致宋 MN，白色笔画增粗前后对比', font=small, fill='#142035')
    draw.text((20, 47), '字号35，字距参数-10，起点间距30.625；实际字库＋原函数CPU坐标，4倍放大。', font=small, fill='#39465b')
    draw.text((20, 80), '黑色外轮廓逐像素保持；本图为静态预览，非游戏/GPU截图。', font=small, fill='#39465b')
    y = 120
    for caption, images in rows:
        draw.text((20, y), caption, font=small, fill='#142035')
        strip = Image.new('RGBA', (1250, 140), '#737986')
        for image, glyph in zip(images, measured['glyphs'], strict=True):
            strip.alpha_composite(image.resize((140, 140), Image.Resampling.LANCZOS), (round(glyph['left'] * 4), 0))
        panel.paste(strip.convert('RGB'), (20, y + 32))
        y += 185
    panel.save(destination)

def main():
    assert not OUT.exists(), 'Keep all earlier previews; select a new revision directory.'
    previous_manifest = json.loads((PREVIOUS / 'preview_manifest.json').read_text('utf-8'))
    assert sha(FACE.read_bytes()) == previous_manifest['fonts'][0]['source_font_sha256']
    package = Path(previous_manifest['baseline_package'])
    assert sha(package.read_bytes()) == previous_manifest['baseline_package_sha256']
    previous_inputs = {}
    source_fonts = {}
    for cfg in CONFIGS:
        path = PREVIOUS / (cfg['native'] + '.candidate_sample.ffu')
        raw = path.read_bytes()
        record = next((r for r in previous_manifest['fonts'] if r['native'] == cfg['native']))
        assert sha(raw) == record['candidate_sample_sha256']
        source_fonts[cfg['native']] = raw
        previous_inputs[str(path)] = sha(raw)
    OUT.mkdir()
    progress(_ptp_config.value('text_data_493e3b67c1'))
    records = []
    candidates = {}
    body_rows = []
    comparison_panels = []
    for cfg in CONFIGS:
        name = cfg['native']
        source = source_fonts[name]
        before = read_font(source)
        chars = list(dict.fromkeys(SAMPLE + EXTRAS))
        assert len(before['mapping']) == len(chars)
        changes = {}
        changes_proof = []
        retained = []
        for char in chars:
            if char.isascii() or (name == 'sysfont.ffu' and char in '「」'):
                retained.append(char)
                continue
            changes[char], proof = thicken_white(char, before, cfg, FACE, FILL[name])
            changes_proof.append(proof)
        candidate = OUT / (name + '.candidate_sample.ffu')
        candidate.write_bytes(subset(source, chars, changes))
        candidates[name[:-4]] = candidate.read_bytes()
        after = read_font(candidate.read_bytes())
        assert before['prefix'] == after['prefix'] and before['footer'] == after['footer']
        assert before['mapping'] == after['mapping']
        decoded_proofs = []
        for char in chars:
            before_img, old_glyph = decode(before, char)
            after_img, new_glyph = decode(after, char)
            independent, proof = independent_decode(candidate, char)
            assert independent.tobytes() == after_img.tobytes()
            assert (old_glyph['width'], old_glyph['height']) == (new_glyph['width'], new_glyph['height'])
            assert old_glyph['bytes'][old_glyph['pixel_bytes']:] == new_glyph['bytes'][new_glyph['pixel_bytes']:]
            a = np.asarray(before_img, dtype=np.int32)
            b = np.asarray(after_img, dtype=np.int32)
            if cfg['outline']:
                assert np.array_equal(a[:, :, 3], b[:, :, 3])
                assert (b[:, :, :3] >= a[:, :, :3]).all()
                assert np.array_equal(a[a[:, :, 3] < 255], b[a[:, :, 3] < 255])
            if char in retained:
                assert old_glyph['bytes'] == new_glyph['bytes']
            if char in SAMPLE:
                assert (b[:, :, 0] * b[:, :, 3]).sum() > (a[:, :, 0] * a[:, :, 3]).sum(), (name, char, 'no increase')
            decoded_proofs.append({'char': char, **proof})
        original = PREVIOUS / (name + '.original_sample.ffu')
        rows = []
        for caption, path in [('原版日文字库（参照）', original), ('上次：霞鹜致宋 MN', PREVIOUS / (name + '.candidate_sample.ffu')), ('本次：只加粗白色笔画', candidate)]:
            images = [independent_decode(path, char)[0] for char in SAMPLE]
            rows.append((caption, images))
        preview = OUT / (name + '_白色加粗_十字对比.png')
        comparison_panels.append(panel_for(cfg, rows, preview))
        before_extra = [independent_decode(PREVIOUS / (name + '.candidate_sample.ffu'), c)[0] for c in EXTRAS]
        after_extra = [independent_decode(candidate, c)[0] for c in EXTRAS]
        supplementary = Image.new('RGB', (max(sum((i.width for i in after_extra)) * 2 + 40, 1300), 120 + cfg['cell'][1] * 4), '#eef0f3')
        draw = ImageDraw.Draw(supplementary)
        label = ImageFont.truetype(_ptp_config.value('input_611ca838c7'), 22)
        y = 10
        for caption, images in [('上次：霞鹜致宋 MN / 标点数字基线', before_extra), ('本次：只加粗白色笔画 / 标点数字基线', after_extra)]:
            draw.text((20, y), caption, font=label, fill='#142035')
            supplementary.paste(compose(images, scale=2), (20, y + 35))
            y += cfg['cell'][1] * 2 + 55
        supplementary.save(OUT / (name + '_白色加粗_标点基线.png'))
        if name == 'advfont.ffu':
            body_rows = rows[1:]
        records.append({**cfg, 'fill_embolden_after': FILL[name], 'previous_sample_sha256': sha(source), 'candidate_sample': str(candidate), 'candidate_sample_sha256': sha(candidate.read_bytes()), 'preview': str(preview), 'retained_native_symbols_and_ascii': retained, 'changes': changes_proof, 'decoded_glyph_records': decoded_proofs, 'metadata_palette_mapping_and_extras_unchanged': True, 'white_fill_only': True})
    old_core = NativeCore({k[:-4]: v for k, v in source_fonts.items()})
    new_core = NativeCore(candidates)
    measurements = []
    for index in (0, 1, 2):
        before_measurement = old_core.render(SAMPLE, index=index, size=35, spacing=-10, line_spacing=0)
        after_measurement = new_core.render(SAMPLE, index=index, size=35, spacing=-10, line_spacing=0)
        assert before_measurement == after_measurement
        assert after_measurement['glyph_count'] == 10
        measurements.append({'font_index': index, 'style': 'verified body' if index == 1 else 'metric regression probe only', 'before_equals_after': True, 'measurement': after_measurement})
    body_measurement = measurements[1]['measurement']
    assert body_measurement['glyphs'][1]['x'] - body_measurement['glyphs'][0]['x'] == 30.625
    body = OUT / '霞鹜致宋_只增粗白色_正文十字.png'
    body_panel(body_rows, body_measurement, body)
    other = OUT / '霞鹜致宋_只增粗白色_其他两套十字.png'
    panels = comparison_panels[1:]
    combined = Image.new('RGB', (max((p.width for p in panels)), sum((p.height for p in panels))), '#eef0f3')
    y = 0
    for panel in panels:
        combined.paste(panel, (0, y))
        y += panel.height
    combined.save(other)
    for path, expected in previous_inputs.items():
        assert sha(Path(path).read_bytes()) == expected
    assert sha(package.read_bytes()) == previous_manifest['baseline_package_sha256']
    result = {'status': 'preview-awaiting-user-approval', 'sample': SAMPLE, 'sample_characters': len(SAMPLE), 'requested_change': '只增粗白色部分；描边字库逐像素冻结原透明度和外轮廓', 'font': str(FACE), 'font_sha256': sha(FACE.read_bytes()), 'baseline_package': str(package), 'baseline_package_sha256': previous_manifest['baseline_package_sha256'], 'previous_preview_inputs': previous_inputs, 'fonts': records, 'native_positions': measurements, 'body': str(body), 'other_fonts': str(other), 'full_fonts_baked': False, 'new_patch_built': False, 'runtime_tested': False, 'text_line_controls_and_unrelated_resources_unchanged': True}
    dump(OUT / 'preview_manifest.json', result)
    dump(REPORT / '白色加粗_v4_预览记录.json', result)
    note = _ptp_config.value('text_data_5f33810559')
    with (REPORT / '进度.md').open('a', encoding='utf-8') as handle:
        handle.write(note)
    progress(_ptp_config.value('text_data_16cf4b68ff'))
    print(json.dumps({'body': str(body), 'other_fonts': str(other), 'fonts': [{'native': r['native'], 'changed_pixels': sum((p['changed_pixels'] for p in r['changes'])), 'alpha_changed_pixels': sum((p['alpha_changed_pixels'] for p in r['changes'])), 'new_footprint_pixels': sum((p['outside_previous_footprint_pixels'] for p in r['changes']))} for r in records], 'status': result['status']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
