"""Native samples: reduce body white; increase Normal/sys white. No release."""
import _ptp_source_config_2acd589aad as _ptp_config
from preview_serif import WORK, sha, dump, progress, subset, independent_decode, compose, SAMPLE, read_font, decode, utf8key, NativeCore, Image, ImageDraw, ImageFont
from preview_zhisong import CONFIGS, FACE, REPORT
from preview_zhisong_white import body_panel, panel_for
from white_fill_only_v5 import thicken_white
from pathlib import Path
import json
import numpy as np
ORIGIN = WORK / 'zhisong_preview_v2'
PREVIOUS = WORK / 'zhisong_preview_v4_white'
OUT = WORK / 'zhisong_preview_v5_white'
FILL = {'advfont.ffu': 0.5, 'font_Normal.ffu': 1.75, 'sysfont.ffu': 1.0}
EXTRAS = '少女，爱与希望。0123ABC！……——「」'

def white_mass(image):
    pixels = np.asarray(image, dtype=np.int64)
    return int((pixels[:, :, 0] * pixels[:, :, 3]).sum())

def main():
    assert not OUT.exists(), 'Keep previous previews.'
    origin_manifest = json.loads((ORIGIN / 'preview_manifest.json').read_text('utf-8'))
    prior_manifest = json.loads((PREVIOUS / 'preview_manifest.json').read_text('utf-8'))
    package = Path(prior_manifest['baseline_package'])
    assert sha(package.read_bytes()) == prior_manifest['baseline_package_sha256']
    assert sha(FACE.read_bytes()) == prior_manifest['font_sha256']
    source_fonts, previous_fonts, input_hashes = ({}, {}, {})
    for cfg in CONFIGS:
        name = cfg['native']
        for folder, manifest, target in [(ORIGIN, origin_manifest, source_fonts), (PREVIOUS, prior_manifest, previous_fonts)]:
            path = folder / (name + '.candidate_sample.ffu')
            raw = path.read_bytes()
            expected = next((r for r in manifest['fonts'] if r['native'] == name))['candidate_sample_sha256']
            assert sha(raw) == expected
            target[name] = raw
            input_hashes[str(path)] = expected
    OUT.mkdir()
    progress(_ptp_config.value('text_data_fcb1ab132f'))
    chars = list(dict.fromkeys(SAMPLE + EXTRAS))
    records, panels, candidates = ([], [], {})
    for cfg in CONFIGS:
        name = cfg['native']
        origin = read_font(source_fonts[name])
        previous = read_font(previous_fonts[name])
        replacements, changes, retained = ({}, [], [])
        for char in chars:
            if char.isascii() or (name == 'sysfont.ffu' and char in '「」'):
                retained.append(char)
                continue
            replacements[char], proof = thicken_white(char, origin, cfg, FACE, FILL[name])
            changes.append(proof)
        candidate = OUT / (name + '.candidate_sample.ffu')
        candidate.write_bytes(subset(source_fonts[name], chars, replacements))
        candidates[name[:-4]] = candidate.read_bytes()
        parsed = read_font(candidate.read_bytes())
        assert parsed['prefix'] == origin['prefix'] == previous['prefix']
        assert parsed['footer'] == origin['footer'] == previous['footer']
        assert parsed['mapping'] == origin['mapping'] == previous['mapping']
        glyph_records, white_comparisons = ([], [])
        for char in chars:
            a, ga = decode(origin, char)
            b, gb = decode(previous, char)
            c, gc = decode(parsed, char)
            independent, proof = independent_decode(candidate, char)
            assert c.tobytes() == independent.tobytes()
            assert (ga['width'], ga['height']) == (gb['width'], gb['height']) == (gc['width'], gc['height'])
            assert ga['bytes'][ga['pixel_bytes']:] == gc['bytes'][gc['pixel_bytes']:]
            ar, br, cr = (np.asarray(im, dtype=np.int64) for im in (a, b, c))
            if cfg['outline']:
                assert np.array_equal(ar[:, :, 3], cr[:, :, 3])
                assert np.array_equal(ar[ar[:, :, 3] < 255], cr[ar[:, :, 3] < 255])
            if char in retained:
                assert ga['bytes'] == gb['bytes'] == gc['bytes']
            if char in SAMPLE:
                m0, m1, m2 = (white_mass(im) for im in (a, b, c))
                if name == 'advfont.ffu':
                    assert m0 < m2 < m1, (name, char, m0, m1, m2)
                    assert (cr[:, :, 0] <= br[:, :, 0]).all()
                else:
                    assert m2 > m1 > m0, (name, char, m0, m1, m2)
                white_comparisons.append({'char': char, 'origin': m0, 'last_preview': m1, 'new_preview': m2})
            glyph_records.append({'char': char, **proof})
        if name == 'sysfont.ffu':
            old_dash = np.asarray(decode(previous, '—')[0])[:, :, 3]
            new_dash = np.asarray(decode(parsed, '—')[0])[:, :, 3]
            x0 = np.where(old_dash >= 32)[1]
            x1 = np.where(new_dash >= 32)[1]
            assert (x0.min(), x0.max()) == (x1.min(), x1.max())
            assert white_mass(decode(parsed, '—')[0]) > white_mass(decode(previous, '—')[0])
        captions = [('初版：白色较细（参照）', ORIGIN / (name + '.candidate_sample.ffu')), ('上次：正文过粗 / normal、sys偏细', PREVIOUS / (name + '.candidate_sample.ffu')), ('本次：正文减粗' if name == 'advfont.ffu' else '本次：白色继续加粗', candidate)]
        rows = [(caption, [independent_decode(path, c)[0] for c in SAMPLE]) for caption, path in captions]
        preview = OUT / (name + '_粗细调整_十字对比.png')
        panels.append(panel_for(cfg, rows, preview))
        if name == 'advfont.ffu':
            body = OUT / '霞鹜致宋_正文减粗_十字对比.png'
            body_rows = rows
        supplementary = Image.new('RGB', (max(1300, sum((decode(parsed, c)[0].width for c in EXTRAS)) * 2 + 40), 120 + cfg['cell'][1] * 4), '#eef0f3')
        draw = ImageDraw.Draw(supplementary)
        label = ImageFont.truetype(_ptp_config.value('input_b08604d491'), 22)
        y = 10
        for caption, path in [('上次 / 标点与数字', PREVIOUS / (name + '.candidate_sample.ffu')), ('本次 / 标点与数字', candidate)]:
            draw.text((20, y), name + '：' + caption, font=label, fill='#142035')
            supplementary.paste(compose([independent_decode(path, c)[0] for c in EXTRAS], scale=2), (20, y + 35))
            y += cfg['cell'][1] * 2 + 55
        supplementary.save(OUT / (name + '_标点数字对比.png'))
        mass_before = sum((p['last_preview'] for p in white_comparisons))
        mass_after = sum((p['new_preview'] for p in white_comparisons))
        records.append({**cfg, 'fill_embolden_after': FILL[name], 'candidate_sample': str(candidate), 'candidate_sample_sha256': sha(candidate.read_bytes()), 'preview': str(preview), 'changes_against_v2': changes, 'retained_native_records': retained, 'glyph_records': glyph_records, 'white_comparison': white_comparisons, 'white_mass_change_vs_v4_percent': round((mass_after / mass_before - 1) * 100, 3), 'sys_dash_vertical_only': name == 'sysfont.ffu', 'native_dimensions_and_metadata_frozen': True})
    old_core = NativeCore({k[:-4]: v for k, v in previous_fonts.items()})
    new_core = NativeCore(candidates)
    measurements = []
    for index in (0, 1, 2):
        before = old_core.render(SAMPLE, index=index, size=35, spacing=-10, line_spacing=0)
        after = new_core.render(SAMPLE, index=index, size=35, spacing=-10, line_spacing=0)
        assert before == after and after['glyph_count'] == 10
        measurements.append({'font_index': index, 'positions_unchanged': True, 'measurement': after})
    assert measurements[1]['measurement']['glyphs'][1]['x'] - measurements[1]['measurement']['glyphs'][0]['x'] == 30.625
    body_panel(body_rows, measurements[1]['measurement'], body)
    other = OUT / '霞鹜致宋_normal_sys继续加粗_十字对比.png'
    image = Image.new('RGB', (max((p.width for p in panels[1:])), sum((p.height for p in panels[1:]))), '#eef0f3')
    y = 0
    for panel in panels[1:]:
        image.paste(panel, (0, y))
        y += panel.height
    image.save(other)
    for path, digest in input_hashes.items():
        assert sha(Path(path).read_bytes()) == digest
    assert sha(package.read_bytes()) == prior_manifest['baseline_package_sha256']
    report = {'status': 'preview-awaiting-user-approval', 'user_feedback': '正文白色过粗；normal和sys仍需加粗', 'sample': SAMPLE, 'sample_characters': len(SAMPLE), 'font': str(FACE), 'font_sha256': sha(FACE.read_bytes()), 'fonts': records, 'native_positions': measurements, 'baseline_package': str(package), 'baseline_package_sha256': prior_manifest['baseline_package_sha256'], 'preserved_input_hashes': input_hashes, 'body': str(body), 'other_fonts': str(other), 'generator_hashes': {str(p): sha(p.read_bytes()) for p in [Path(__file__), WORK / 'white_fill_only_v5.py']}, 'full_fonts_baked': False, 'new_patch_built': False, 'runtime_tested': False, 'text_line_controls_and_unrelated_resources_unchanged': True}
    dump(OUT / 'preview_manifest.json', report)
    dump(REPORT / '白色粗细_v5_预览记录.json', report)
    with (REPORT / '进度.md').open('a', encoding='utf-8') as handle:
        handle.write(_ptp_config.value('text_data_7f989709c1'))
    progress(_ptp_config.value('text_data_bdf0420d5c'))
    print(json.dumps({'body': str(body), 'other_fonts': str(other), 'change_vs_v4': [{'font': r['native'], 'white_mass_percent': r['white_mass_change_vs_v4_percent']} for r in records]}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
