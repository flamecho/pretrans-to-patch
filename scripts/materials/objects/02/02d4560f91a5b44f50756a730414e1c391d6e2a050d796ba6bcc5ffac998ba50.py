"""Verify shared bearings, punctuation height and the actual native texture rectangle."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter
import hashlib
import json
from pathlib import Path
import zipfile
from PIL import Image, ImageDraw, ImageFont
import verify_shini_repair as verifier
from shini_dictionary import BUILD_ID
from shini_font import Map, atlas, box
from shini_native_quad import GlyphQuad
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_636b0062f2')
OUT = WORK / 'repair_v0.3.1'
PREFIX = 'atmosphere/contents/0100AFA01750C000/romfs/'

def placement():
    source = WORK / '死神と少女_简体中文修复候选_v0.3.0_适用1.0.2.zip'
    target = WORK / '死神と少女_简体中文修复候选_v0.3.1_适用1.0.2.zip'
    with zipfile.ZipFile(source) as old, zipfile.ZipFile(target) as new:
        for name in old.namelist():
            if name.startswith('atmosphere/') and (not name.endswith(('FONTDATA.BIN', 'FONTDATA.ARC'))):
                assert old.read(name) == new.read(name), name
        for archive, label in ((old, 'original'), (new, 'repaired')):
            for leaf in ('FONTDATA.BIN', 'FONTDATA.ARC'):
                (OUT / 'unpacked' / (label + '_' + leaf)).write_bytes(archive.read(PREFIX + leaf))
    old_fonts = verifier.unpack(OUT / 'unpacked/original_FONTDATA.BIN', OUT / 'unpacked/original_FONTDATA.ARC')
    new_fonts = verifier.unpack(OUT / 'unpacked/repaired_FONTDATA.BIN', OUT / 'unpacked/repaired_FONTDATA.ARC')
    assert list(old_fonts) == list(new_fonts)
    assert {name for name in old_fonts if old_fonts[name] != new_fonts[name]} == {'FONTMARU', 'RUBYFILE'}
    summary = json.loads((OUT / 'font_summary.json').read_text('utf-8'))
    metrics = json.loads((OUT / 'glyph_placement.json').read_text('utf-8'))
    assert {row['bearing_origin_y'] for row in metrics['main'].values()} == {49}
    assert {row['bearing_origin_y'] for row in metrics['ruby'].values()} == {25}
    old_image, image = (atlas(old_fonts['FONTMARU']), atlas(new_fonts['FONTMARU']))
    lookup = Map((WORK / 'main.flat').read_bytes())
    char_index = {char: int(index) for index, char in summary['all_wenkai_cells'].items()}
    machine = GlyphQuad((WORK / 'main.flat').read_bytes())
    count = Counter()
    native_cases = []
    for key, char in summary['all_wenkai_cells'].items():
        index = int(key)
        native = machine.sample(index)
        left, top, right, bottom = box(index)
        if index == 0:
            assert char.isspace() and (not image.crop(box(index)).getbbox())
            assert not native['quads']
            count['native_blank_glyphs_checked'] += 1
            continue
        sample = native['quads'][0]['texture_rectangle']
        expected_width = 30 if index <= 255 else 60
        assert sample == [left, top, expected_width, 60], (index, sample)
        assert native['quads'][1]['texture_rectangle'] == sample
        assert native['native_advance'] == expected_width
        glyph = image.crop((left, top, left + expected_width, top + 60))
        whole = image.crop((left, top, right, bottom))
        if not char.isspace():
            assert glyph.getbbox(), (index, char)
            assert whole.getbbox()[2] <= expected_width
        count['native_glyph_quads_checked'] += 1
        if char in '纱中字国夜，。！？Agjyp0123!,.:':
            native_cases.append(native)
    face = ImageFont.truetype(str(ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'), 55)
    reference = []
    for char in '中字国纱夜，。！？、；：「」『』':
        index = char_index[char]
        tile = Image.new('L', (60, 60))
        ImageDraw.Draw(tile).text((2, 49), char, font=face, anchor='ls', fill=255)
        actual = image.crop(box(index))
        assert tile.tobytes() == actual.tobytes(), (char, index)
        old_bbox = old_image.crop(box(index)).getbbox()
        new_bbox = actual.getbbox()
        reference.append({'char': char, 'glyph': index, 'before': old_bbox, 'after': new_bbox, 'baseline': 49})
        count['independent_fixed_baseline_references'] += 1
    for char in '，。、':
        bbox = image.crop(box(char_index[char])).getbbox()
        old_bbox = old_image.crop(box(char_index[char])).getbbox()
        assert bbox[1] >= 39 and bbox[1] > old_bbox[1] + 12, (char, bbox, old_bbox)
        count['punctuation_lower_position_checks'] += 1
    sample_strings = ['中字国纱夜，。！？；：「」', 'AaAgjyp0123!,.:', '日生光和远野纱夜。']
    preview = Image.new('RGB', (1050, 520), '#f7f5f0')
    draw = ImageDraw.Draw(preview)
    for row, ((label, source_image), text) in enumerate(((('v0.3.0', old_image), s) for s in sample_strings)):
        y = 25 + row * 160
        draw.text((12, y), label, fill='black')
        for edition, source_image in enumerate((old_image, image)):
            x = 140
            top = y + edition * 70
            for char in text:
                index = char_index[char]
                l, t, r, b = box(index)
                width = 30 if index < 256 else 60
                alpha = source_image.crop((l, t, l + width, t + 60))
                preview.paste('#202020', (x, top, x + width, top + 60), alpha)
                x += width
            if edition:
                draw.line((140, top + 49, x, top + 49), fill='#ad7c7c')
                draw.text((12, top), 'v0.3.1', fill='black')
    preview.save(OUT / 'baseline_comparison.png')
    report = {'checks': dict(count), 'baselines': {'main': 49, 'ruby': 25}, 'punctuation_references': reference, 'native_samples': native_cases, 'native_advance_and_rectangles_unchanged': True, 'only_fontmaru_and_rubyfile_changed': True, 'all_script_and_ips_payloads_identical': True, 'runtime_tested': False}
    (OUT / 'baseline_verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'baseline_checks': dict(count), 'preview': str(OUT / 'baseline_comparison.png')}, ensure_ascii=False, indent=2))
    verification_path = OUT / 'independent_verification.json'
    verification = json.loads(verification_path.read_text('utf-8'))
    verification['baseline_checks'] = report
    verification_path.write_text(json.dumps(verification, ensure_ascii=False, indent=2), encoding='utf-8')
if __name__ == '__main__':
    verifier.VERSION = '0.3.1'
    verifier.OUT = OUT
    verifier.IPS_NAME = f'atmosphere/exefs_patches/Shini_zh_102/{BUILD_ID.upper()}.ips'
    verifier.verify()
    placement()
