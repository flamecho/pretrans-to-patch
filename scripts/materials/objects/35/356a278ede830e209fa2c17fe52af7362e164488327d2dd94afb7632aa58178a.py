"""Small native UF proposals for the user-selected LXGW ZhiSong family."""
import _ptp_source_config_2acd589aad as _ptp_config
from preview_serif import BASE, WORK, ROOT, sha, dump, progress, subset, independent_decode, compose, SAMPLE, DETAIL, read_font, decode, utf8key, MemoryCpk, NativeCore, Image, ImageDraw, ImageFont, TTFont, bake_glyph_round
from pathlib import Path
import json
import zipfile
import numpy as np
FONT_ROOT = ROOT / 'resources/fonts/LXGWZhiSong_v1.003_20261206'
FACE = FONT_ROOT / 'LXGWZhiSongMN.ttf'
REPORT = ROOT / '解析报告/忍び恋うつつ_NS_霞鹜致宋_20261206'
CONFIGS = [{'native': 'advfont.ffu', 'before': '思源黑体 Medium', 'after': '霞鹜致宋 MN（轻微增粗）', 'raster_size': 68, 'baseline': 64, 'outline': 3.5, 'embolden': 0.25, 'edge_softness': 0.0, 'scale': 2, 'cell': [80, 80]}, {'native': 'font_Normal.ffu', 'before': '思源宋体 Bold', 'after': '霞鹜致宋 MN（适度增粗）', 'raster_size': 58, 'baseline': 59, 'outline': 2.0, 'embolden': 0.5, 'edge_softness': 0.35, 'scale': 2, 'cell': [72, 75]}, {'native': 'sysfont.ffu', 'before': '思源黑体 Bold', 'after': '霞鹜致宋 MN（轻微增粗）', 'raster_size': 28, 'baseline': 28, 'outline': 0.0, 'embolden': 0.35, 'edge_softness': 0.0, 'scale': 4, 'cell': [30, 33]}]

def raster(char, native, cfg):
    glyph = native['glyphs'][native['mapping'][utf8key(char)]]
    default = native['glyphs'][native['mapping'][utf8key('少')]]
    width = glyph['width'] if cfg['native'] == 'sysfont.ffu' and char in '—…' else max(glyph['width'], default['width'])
    pixels = bake_glyph_round(char, FACE, width, glyph['height'], native['palette'], raster_size=cfg['raster_size'], baseline=cfg['baseline'], outline=cfg['outline'], embolden=cfg['embolden'], edge_softness=cfg['edge_softness'], supersample=4)
    if width != glyph['width']:
        stride = (width + 7) // 8 * 8
        packed = np.frombuffer(pixels, dtype=np.uint8).reshape(glyph['height'], stride // 2)
        indices = np.empty((glyph['height'], stride), dtype=np.uint8)
        indices[:, ::2], indices[:, 1::2] = (packed >> 4, packed & 15)
        assert not np.asarray(native['palette'], dtype=np.uint8)[indices[:, glyph['width']:width], 3].any(), char
        stride2 = (glyph['width'] + 7) // 8 * 8
        clipped = np.full((glyph['height'], stride2), native['transparent_index'], dtype=np.uint8)
        clipped[:, :glyph['width']] = indices[:, :glyph['width']]
        pixels = (clipped[:, ::2] << 4 | clipped[:, 1::2]).tobytes()
    return (glyph['width'], glyph['height'], pixels)

def main():
    out = WORK / 'zhisong_preview_v2'
    assert not out.exists(), 'Preserve previous sample revisions.'
    out.mkdir()
    provenance = json.loads((FONT_ROOT / '来源与校验.json').read_text('utf-8'))
    assert provenance['font']['sha256'] == sha(FACE.read_bytes())
    assert (FONT_ROOT / 'LICENSE.md').is_file()
    verification = json.loads((BASE / 'build/final_zip_verification.json').read_text('utf-8'))
    package = Path(verification['archive'])
    assert sha(package.read_bytes()) == verification['archive_sha256']
    with zipfile.ZipFile(package) as z:
        manifest = json.loads(z.read('PATCH_MANIFEST.json'))
        system = next((r for r in manifest['payloads'] if r['path'].endswith('/SYSTEM.cpk')))
        raw = z.read(system['path'])
        assert sha(raw) == system['sha256']
        archive = MemoryCpk(raw)
        fonts = {Path(e['name']).name: archive.raw(e) for e in archive.entries if e['name'].endswith('.ffu')}
    required = json.loads((BASE / 'fonts_final/required_characters.json').read_text('utf-8'))
    with TTFont(FACE) as tt:
        cmap = tt.getBestCmap()
        missing = [c for c in required if ord(c) not in cmap or tt.getGlyphID(cmap[ord(c)]) == 0]
        assert not missing, missing
        metadata = {'weight_class': tt['OS/2'].usWeightClass, 'mapped_characters': len(cmap), 'family': tt['name'].getDebugName(1), 'style': tt['name'].getDebugName(2)}
    progress('按用户新指定的霞鹜致宋制作三套字库预览；官方MN v1.003已检查本次3230个所需字符全部有非.notdef映射，仅预览小样，成品和冻结正文不变。')
    label = ImageFont.truetype(_ptp_config.value('input_27524bb07c'), 24)
    small = ImageFont.truetype(_ptp_config.value('input_27524bb07c'), 21)
    extras = '少女，爱与希望。0123ABC！……——「」'
    chars = list(dict.fromkeys(SAMPLE + extras))
    panels = []
    reports = []
    candidate_fonts = {}
    body_rows = []
    for cfg in CONFIGS:
        native = read_font(fonts[cfg['native']])
        assert all((utf8key(c) in native['mapping'] for c in chars))
        replacements = {c: raster(c, native, cfg) for c in chars if not c.isascii() and (not (cfg['native'] == 'sysfont.ffu' and c in '「」'))}
        if cfg['native'] == 'sysfont.ffu':
            original_native = read_font((BASE / 'original_fonts' / cfg['native']).read_bytes())
            for c in '「」':
                g = original_native['glyphs'][original_native['mapping'][utf8key(c)]]
                replacements[c] = (g['width'], g['height'], g['bytes'][:g['pixel_bytes']])
        candidate = out / (cfg['native'] + '.candidate_sample.ffu')
        candidate.write_bytes(subset(fonts[cfg['native']], chars, replacements))
        candidate_fonts[cfg['native'][:-4]] = candidate.read_bytes()
        current = out / (cfg['native'] + '.current_sample.ffu')
        current.write_bytes(subset(fonts[cfg['native']], chars))
        original = out / (cfg['native'] + '.original_sample.ffu')
        original.write_bytes(subset((BASE / 'original_fonts' / cfg['native']).read_bytes(), SAMPLE))
        parsed = read_font(candidate.read_bytes())
        assert parsed['prefix'] == native['prefix'] and parsed['footer'] == native['footer']
        rows = []
        records = []
        for caption, path in [('原版日文字库', original), ('当前：' + cfg['before'], current), ('拟用：' + cfg['after'], candidate)]:
            images = []
            f = read_font(path.read_bytes())
            for char in SAMPLE:
                image, proof = independent_decode(path, char)
                im2, g = decode(f, char)
                assert image.tobytes() == im2.tobytes()
                assert [g['width'], g['height']] == cfg['cell']
                images.append(image)
                records.append({'row': caption, 'char': char, **proof})
            rows.append((caption, images))
        w, h = cfg['cell']
        scale = cfg['scale']
        panel = Image.new('RGB', (max(1450, w * 10 * scale + 40), 130 + 3 * (h * scale + 52)), '#eef0f3')
        d = ImageDraw.Draw(panel)
        d.text((20, 10), cfg['native'] + '：' + cfg['before'] + ' → 霞鹜致宋 MN', font=label, fill='#142035')
        d.text((20, 47), f'同十字：{SAMPLE}  |  原字格 {w}×{h}  |  {scale}倍像素放大', font=small, fill='#39465b')
        d.text((20, 80), '从实际UF字库回读；原字号、字格、字距和行距保持。非游戏截图。', font=small, fill='#39465b')
        y = 122
        for caption, images in rows:
            d.text((20, y), caption, font=small, fill='#142035')
            panel.paste(compose(images, grid=True, scale=scale), (20, y + 32))
            y += h * scale + 52
        image_path = out / (cfg['native'] + '_十字对比.png')
        panel.save(image_path)
        panels.append(panel)
        extra_images = [independent_decode(candidate, c)[0] for c in extras]
        compose(extra_images, scale=2).save(out / (cfg['native'] + '_标点数字基线.png'))
        reports.append({**cfg, 'source_font': str(FACE), 'source_font_sha256': sha(FACE.read_bytes()), 'current_font_sha256': sha(fonts[cfg['native']]), 'original_font_sha256': sha((BASE / 'original_fonts' / cfg['native']).read_bytes()), 'candidate_sample': str(candidate), 'candidate_sample_sha256': sha(candidate.read_bytes()), 'preview': str(image_path), 'records': records, 'retained_latin_digits': True, 'original_native_narrow_brackets': '「」' if cfg['native'] == 'sysfont.ffu' else '', 'natural_native_cell_anchored_dash_and_ellipsis': cfg['native'] == 'sysfont.ffu'})
        if cfg['native'] == 'advfont.ffu':
            body_rows = rows
    core = NativeCore(candidate_fonts)
    measurement = core.render(SAMPLE, index=1, size=35, spacing=-10, line_spacing=0)
    assert measurement['glyph_count'] == 10 and measurement['glyphs'][1]['x'] - measurement['glyphs'][0]['x'] == 30.625
    screen = Image.new('RGB', (1400, 655), '#eef0f3')
    d = ImageDraw.Draw(screen)
    d.text((20, 12), '普通正文十字：字号35，原字距参数-10，字符起点间距30.625', font=small, fill='#142035')
    d.text((20, 47), '实际UF字形＋原程序隔离CPU坐标，4倍放大；非游戏/GPU截图。', font=small, fill='#39465b')
    y = 90
    for caption, images in body_rows:
        d.text((20, y), caption, font=small, fill='#142035')
        strip = Image.new('RGBA', (1250, 140), '#737986')
        for im, g in zip(images, measurement['glyphs'], strict=True):
            strip.alpha_composite(im.resize((140, 140), Image.Resampling.LANCZOS), (round(g['left'] * 4), 0))
        screen.paste(strip.convert('RGB'), (20, y + 32))
        y += 185
    body = out / '霞鹜致宋_正文十字_原生间距.png'
    screen.save(body)
    overview = Image.new('RGB', (max((im.width for im in panels)), sum((im.height for im in panels)) + 90), '#eef0f3')
    d = ImageDraw.Draw(overview)
    d.text((20, 12), '《忍び、恋うつつ》霞鹜致宋 MN / 三套实际字库十字对比', font=label, fill='#142035')
    d.text((20, 49), '按各套原字格分别绘制，粗细与描边分开校准；等待用户确认。', font=small, fill='#39465b')
    y = 90
    for panel in panels:
        overview.paste(panel, (0, y))
        y += panel.height
    overview_path = out / '霞鹜致宋_三套十字对比.png'
    overview.save(overview_path)
    report = {'status': 'preview-awaiting-user-approval', 'requested_font': '霞鹜致宋', 'selected_variant': 'MN', 'baseline_package': str(package), 'baseline_package_sha256': verification['archive_sha256'], 'baseline_runtime_payloads': manifest['payloads'], 'fonts': reports, 'sample': SAMPLE, 'sample_characters': 10, 'font_metadata': metadata, 'required_characters_cmap_preflight': len(required), 'missing_required_characters': missing, 'native_body_measurement': measurement, 'overview': str(overview_path), 'body': str(body), 'font_provenance': str(FONT_ROOT / '来源与校验.json'), 'license': 'IPA Font License v1.0', 'preexisting_font_samples_superseded_but_preserved': True, 'full_fonts_baked': False, 'new_patch_built': False, 'all_text_line_controls_and_unrelated_resources_frozen': True, 'runtime_tested': False}
    dump(out / 'preview_manifest.json', report)
    dump(REPORT / '霞鹜致宋_预览记录.json', report)
    note = _ptp_config.value('text_data_4a9f519c96')
    (REPORT / '进度.md').write_text(note, encoding='utf-8')
    assert sha(package.read_bytes()) == verification['archive_sha256']
    progress('霞鹜致宋MN三套实际字格十字预览已完成，所需3230字cmap无缺字；正文原生步长30.625保持。等待用户确认新方案，未生成新版补丁或完整字库。')
    print(json.dumps({'status': report['status'], 'body': str(body), 'overview': str(overview_path), 'previews': [r['preview'] for r in reports], 'missing': missing}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
