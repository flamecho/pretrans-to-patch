"""Native small samples: Normal black outline thicker, sys slightly thinner."""
import _ptp_source_config_2acd589aad as _ptp_config
from preview_serif import WORK, sha, dump, progress, subset, independent_decode, compose, SAMPLE, read_font, decode, utf8key, NativeCore, Image, ImageDraw, ImageFont
from preview_zhisong import CONFIGS, FACE, REPORT, raster
from preview_zhisong_white import panel_for
from white_fill_only_v5 import thicken_white, indices_of
from pathlib import Path
import json
import numpy as np
ORIGIN = WORK / 'zhisong_preview_v2'
PREVIOUS = WORK / 'zhisong_preview_v5_white'
OUT = WORK / 'zhisong_preview_v6_outline'
EXTRAS = '少女，爱与希望。0123ABC！……——「」'

def white_mass(image):
    values = np.asarray(image, dtype=np.int64)
    return int((values[:, :, 0] * values[:, :, 3]).sum())

def add_normal_outline(char, previous, origin, cfg):
    """Keep every nonblack pixel byte-identical; grow only black coverage."""
    glyph = previous['glyphs'][previous['mapping'][utf8key(char)]]
    width, height, edge = raster(char, origin, {**cfg, 'outline': 3.0})
    assert (width, height) == (glyph['width'], glyph['height'])
    edge_glyph = {**glyph, 'bytes': edge}
    before = indices_of(glyph)
    drawn = indices_of(edge_glyph)
    after = before.copy()
    pal = np.asarray(previous['palette'], dtype=np.int32)
    colors = pal[before[:, :width]]
    new_edge_alpha = pal[drawn[:, :width], 3]
    pure_black = np.flatnonzero((pal[:, :3] == 0).all(axis=1))
    assert len(pure_black) > 1
    wanted = np.maximum(colors[:, :, 3], new_edge_alpha)
    costs = np.abs(wanted[:, :, None] - pal[pure_black, 3]).astype(np.float64)
    costs[pal[pure_black, 3] < colors[:, :, 3, None]] = np.inf
    chosen = pure_black[np.argmin(costs, axis=2)].astype(np.uint8)
    mutable = colors[:, :, 0] == 0
    after[:, :width][mutable] = chosen[mutable]
    updated = pal[after[:, :width]]
    changed = np.any(updated != colors, axis=2)
    assert np.array_equal(updated[~mutable], colors[~mutable])
    assert (updated[:, :, 3] >= colors[:, :, 3]).all()
    assert (updated[changed, :3] == 0).all()
    assert np.array_equal(after[:, width:], before[:, width:])
    assert (updated[:, :, 0] * updated[:, :, 3]).sum() == (colors[:, :, 0] * colors[:, :, 3]).sum()
    pixels = (after[:, ::2] << 4 | after[:, 1::2]).tobytes()
    return ((width, height, pixels), {'char': char, 'cell': [width, height], 'outline_vector_total_radius_before': 2.5, 'outline_vector_total_radius_after': 3.5, 'white_pixels_byte_identical': True, 'changed_pixels': int(changed.sum()), 'new_footprint_pixels': int(((colors[:, :, 3] == 0) & (updated[:, :, 3] > 0)).sum()), 'black_alpha_coverage_added': float((updated[:, :, 3] - colors[:, :, 3]).sum() / 255), 'changes_only_black_pixels': True, 'padding_unchanged': True})

def main():
    assert not OUT.exists(), 'Keep all earlier previews.'
    old_manifest = json.loads((PREVIOUS / 'preview_manifest.json').read_text('utf-8'))
    origin_manifest = json.loads((ORIGIN / 'preview_manifest.json').read_text('utf-8'))
    assert sha(FACE.read_bytes()) == old_manifest['font_sha256']
    package = Path(old_manifest['baseline_package'])
    assert sha(package.read_bytes()) == old_manifest['baseline_package_sha256']
    sources, origins, hashes = ({}, {}, {})
    for cfg in CONFIGS:
        name = cfg['native']
        for folder, manifest, target in [(PREVIOUS, old_manifest, sources), (ORIGIN, origin_manifest, origins)]:
            path = folder / (name + '.candidate_sample.ffu')
            raw = path.read_bytes()
            expected = next((r for r in manifest['fonts'] if r['native'] == name))['candidate_sample_sha256']
            assert sha(raw) == expected
            target[name] = raw
            hashes[str(path)] = expected
    OUT.mkdir()
    progress(_ptp_config.value('text_data_70255f088f'))
    chars = list(dict.fromkeys(SAMPLE + EXTRAS))
    candidates, records, panels = ({}, [], [])
    for cfg in CONFIGS:
        name = cfg['native']
        source = sources[name]
        previous = read_font(source)
        origin = read_font(origins[name])
        changes, proofs, retained = ({}, [], [])
        if name != 'advfont.ffu':
            for char in chars:
                if char.isascii() or (name == 'sysfont.ffu' and char in '「」'):
                    retained.append(char)
                    continue
                if name == 'font_Normal.ffu':
                    changes[char], proof = add_normal_outline(char, previous, origin, cfg)
                else:
                    changes[char], proof = thicken_white(char, origin, cfg, FACE, 0.75)
                proofs.append(proof)
        candidate = OUT / (name + '.candidate_sample.ffu')
        candidate.write_bytes(source if name == 'advfont.ffu' else subset(source, chars, changes))
        raw = candidate.read_bytes()
        candidates[name[:-4]] = raw
        after = read_font(raw)
        assert after['prefix'] == previous['prefix'] and after['footer'] == previous['footer']
        assert after['mapping'] == previous['mapping']
        glyph_records = []
        for char in chars:
            before_img, before_g = decode(previous, char)
            after_img, after_g = decode(after, char)
            check_img, proof = independent_decode(candidate, char)
            assert check_img.tobytes() == after_img.tobytes()
            assert (before_g['width'], before_g['height']) == (after_g['width'], after_g['height'])
            assert before_g['bytes'][before_g['pixel_bytes']:] == after_g['bytes'][after_g['pixel_bytes']:]
            if name == 'advfont.ffu' or char in retained:
                assert before_g['bytes'] == after_g['bytes']
            if char in SAMPLE:
                if name == 'font_Normal.ffu':
                    assert white_mass(before_img) == white_mass(after_img)
                    before_pixels = np.asarray(before_img)
                    after_pixels = np.asarray(after_img)
                    assert np.array_equal(before_pixels[before_pixels[:, :, 0] > 0], after_pixels[before_pixels[:, :, 0] > 0])
                    assert after_pixels[:, :, 3].astype(np.int64).sum() > before_pixels[:, :, 3].astype(np.int64).sum()
                elif name == 'sysfont.ffu':
                    reference = decode(origin, char)[0]
                    assert white_mass(reference) < white_mass(after_img) < white_mass(before_img)
            glyph_records.append({'char': char, **proof})
        if name == 'advfont.ffu':
            assert raw == source
        else:
            rows = [('上次：normal描边较细 / sys较粗', [independent_decode(PREVIOUS / (name + '.candidate_sample.ffu'), c)[0] for c in SAMPLE]), ('本次：黑色描边加粗，白色保持' if name == 'font_Normal.ffu' else '本次：白色笔画稍细', [independent_decode(candidate, c)[0] for c in SAMPLE])]
            preview = OUT / (name + '_v5_v6_十字对比.png')
            width, height = cfg['cell']
            scale = cfg['scale']
            panel = Image.new('RGB', (max(1450, width * scale * 10 + 40), 135 + len(rows) * (height * scale + 51)), '#eef0f3')
            draw = ImageDraw.Draw(panel)
            label = ImageFont.truetype(_ptp_config.value('input_6be6ebdb21'), 24)
            small = ImageFont.truetype(_ptp_config.value('input_6be6ebdb21'), 21)
            title = 'normal：黑色描边加粗，白色笔画保持' if name == 'font_Normal.ffu' else 'sys：白色笔画稍微调细'
            draw.text((20, 10), title + ' / 霞鹜致宋 MN', font=label, fill='#142035')
            draw.text((20, 47), f'同十字：{SAMPLE}  |  原字格 {width}×{height}  |  {scale}倍像素放大', font=small, fill='#39465b')
            draw.text((20, 80), '实际UF字库写入后独立回读；字号、基线、字格、字距保持。静态预览，非游戏截图。', font=small, fill='#39465b')
            y = 122
            for caption, images in rows:
                draw.text((20, y), caption, font=small, fill='#142035')
                panel.paste(compose(images, grid=True, scale=scale), (20, y + 32))
                y += height * scale + 51
            panel.save(preview)
            panels.append(panel)
            supplementary = Image.new('RGB', (max(1300, sum((decode(after, c)[0].width for c in EXTRAS)) * 2 + 40), 120 + height * 4), '#eef0f3')
            draw = ImageDraw.Draw(supplementary)
            y = 10
            for caption, path in [('上次', PREVIOUS / (name + '.candidate_sample.ffu')), ('本次', candidate)]:
                draw.text((20, y), name + '：' + caption + ' / 标点数字基线', font=small, fill='#142035')
                supplementary.paste(compose([independent_decode(path, c)[0] for c in EXTRAS], scale=2), (20, y + 35))
                y += height * 2 + 55
            supplementary.save(OUT / (name + '_标点数字对比.png'))
        records.append({**cfg, 'candidate_sample': str(candidate), 'candidate_sample_sha256': sha(raw), 'prior_sample_sha256': sha(source), 'entire_font_byte_identical': name == 'advfont.ffu', 'changes': proofs, 'glyph_records': glyph_records, 'retained_native_ascii_and_symbols': retained, 'white_fill_v5_frozen': name == 'font_Normal.ffu', 'system_fill_embolden_after': 0.75 if name == 'sysfont.ffu' else None})
    old_core = NativeCore({k[:-4]: v for k, v in sources.items()})
    new_core = NativeCore(candidates)
    measurements = []
    for index in (0, 1, 2):
        a = old_core.render(SAMPLE, index=index, size=35, spacing=-10, line_spacing=0)
        b = new_core.render(SAMPLE, index=index, size=35, spacing=-10, line_spacing=0)
        assert a == b and b['glyph_count'] == 10
        measurements.append({'font_index': index, 'positions_unchanged': True, 'measurement': b})
    overview = OUT / '霞鹜致宋_normal描边加粗_sys稍细_十字对比.png'
    image = Image.new('RGB', (max((p.width for p in panels)), sum((p.height for p in panels))), '#eef0f3')
    y = 0
    for panel in panels:
        image.paste(panel, (0, y))
        y += panel.height
    image.save(overview)
    for path, digest in hashes.items():
        assert sha(Path(path).read_bytes()) == digest
    assert sha(package.read_bytes()) == old_manifest['baseline_package_sha256']
    report = {'status': 'preview-awaiting-user-approval', 'user_feedback': 'normal描边加粗，sys细一些', 'sample': SAMPLE, 'sample_characters': len(SAMPLE), 'font': str(FACE), 'font_sha256': sha(FACE.read_bytes()), 'baseline_package': str(package), 'baseline_package_sha256': old_manifest['baseline_package_sha256'], 'fonts': records, 'preserved_input_hashes': hashes, 'native_positions': measurements, 'overview': str(overview), 'generator': str(Path(__file__)), 'generator_sha256': sha(Path(__file__).read_bytes()), 'full_fonts_baked': False, 'new_patch_built': False, 'runtime_tested': False, 'text_line_controls_and_unrelated_resources_unchanged': True}
    dump(OUT / 'preview_manifest.json', report)
    dump(REPORT / '描边与粗细_v6_预览记录.json', report)
    with (REPORT / '进度.md').open('a', encoding='utf-8') as handle:
        handle.write(_ptp_config.value('text_data_684d23199b'))
    progress(_ptp_config.value('text_data_030c9bdc91'))
    print(json.dumps({'overview': str(overview), 'normal': str(OUT / 'font_Normal.ffu_v5_v6_十字对比.png'), 'sys': str(OUT / 'sysfont.ffu_v5_v6_十字对比.png')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
