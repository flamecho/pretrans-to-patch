"""Bake the approved raster, retaining a common baseline and native symbol fallback."""
from copy import deepcopy
from collections import Counter
import hashlib
import sys
from project import *
sys.path.insert(0, str(DEPS))
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
from build_font_preview import FACE, glyph_mask
from revise_font_preview_v2 import load_font, CONNECTED_MARKS

def main():
    approval = json.loads((DURABLE / '已批准字体参数.json').read_text('utf8'))
    assert sha(FACE) == 'f017ad472e2a90092dbdb731421962327fb39281ceb61aad98c86d684d7ce53e'
    source = WORK / 'psarc/Media/resources.assets'
    env, fontobj, font, old_atlas = load_font(source)
    _, _, sample, sample_atlas = load_font(WORK / 'font_preview_v3/font_sample_v3.resources.assets')
    original = {g['index']: g for g in font['m_CharacterRects']}
    approved = {g['index']: g for g in sample['m_CharacterRects']}
    cmap = TTFont(FACE).getBestCmap()
    codepoints = sorted(set((cp for cp in cmap if 32 <= cp <= 65535)) | set(original))
    oversample = 8
    face = ImageFont.truetype(str(FACE), 23 * oversample)
    atlas = Image.new('L', (4096, 4096))
    records = []
    proof = {}
    fallback = []
    x = 1
    y = 1
    rowheight = 0
    counts = Counter()
    log(f'开始制作完整字库：覆盖所选字体全部BMP字形及原字库符号，共{len(codepoints)}个字符；保持已确认v3样本像素/步长，所有字形共用基线。')
    for index, cp in enumerate(codepoints):
        char = chr(cp)
        if cp in approved:
            mask = glyph_mask(sample_atlas, approved[cp])
            vert = deepcopy(approved[cp]['vert'])
            advance = approved[cp]['advance']
            kind = 'approved_v3'
        elif cp in cmap:
            high = Image.new('L', (128 * oversample, 80 * oversample))
            ImageDraw.Draw(high).text((32 * oversample, 40 * oversample), char, font=face, fill=255, anchor='ls', stroke_width=1, stroke_fill=255)
            assert high.crop((0, 0, high.width, 1)).getbbox() is None, (char, 'top clipped')
            assert high.crop((0, high.height - 1, high.width, high.height)).getbbox() is None, (char, 'bottom clipped')
            assert high.crop((0, 0, 1, high.height)).getbbox() is None, (char, 'left clipped')
            assert high.crop((high.width - 1, 0, high.width, high.height)).getbbox() is None, (char, 'right clipped')
            full = high.resize((128, 80), Image.Resampling.LANCZOS)
            bounds = full.getbbox() or (32, 40, 33, 41)
            mask = full.crop(bounds)
            vert = {'x': float(bounds[0] - 32), 'y': float(40 - bounds[1]), 'width': float(mask.width), 'height': float(-mask.height)}
            if cp in original:
                advance = original[cp]['advance'] + (0 if char in CONNECTED_MARKS else 2.0)
            else:
                advance = float(round(face.getlength(char) / oversample * 22 / 23) + 2)
            kind = 'selected_font'
        else:
            old = original[cp]
            mask = glyph_mask(old_atlas, old)
            vert = deepcopy(old['vert'])
            if old.get('flipped'):
                vert['width'] = float(mask.width)
                vert['height'] = float(-mask.height)
            advance = old['advance'] + (0 if char in CONNECTED_MARKS else 2.0)
            kind = 'original_symbol_fallback'
            fallback.append(char)
        if x + mask.width + 1 > atlas.width:
            x = 1
            y += rowheight + 2
            rowheight = 0
        assert y + mask.height + 1 <= atlas.height, (index, len(codepoints), y)
        atlas.paste(mask.transpose(Image.Transpose.FLIP_TOP_BOTTOM), (x, y))
        glyph = {'index': cp, 'uv': {'x': x / atlas.width, 'y': 1 - y / atlas.height, 'width': mask.width / atlas.width, 'height': -mask.height / atlas.height}, 'vert': vert, 'advance': float(advance), 'flipped': False}
        records.append(glyph)
        proof[char] = {'alpha_sha256': hashlib.sha256(mask.tobytes()).hexdigest(), 'width': mask.width, 'height': mask.height, 'kind': kind, 'advance': float(advance)}
        counts[kind] += 1
        x += mask.width + 2
        rowheight = max(rowheight, mask.height)
        if index and index % 2000 == 0:
            print('glyphs', index, 'atlas y', y, flush=True)
    font['m_CharacterRects'] = records
    fontobj.save_typetree(font)
    texobj = next((o for o in env.objects if o.path_id == 10))
    tex = texobj.read()
    rgba = Image.new('RGBA', atlas.size, 'white')
    rgba.putalpha(atlas)
    tex.image = rgba
    tex.save()
    output = WORK / 'complete_font/resources.assets'
    output.parent.mkdir(exist_ok=True)
    output.write_bytes(fontobj.assets_file.save())
    checkenv, _, check, checkatlas = load_font(output)
    assert check == font
    for g in check['m_CharacterRects']:
        p = proof[chr(g['index'])]
        mask = glyph_mask(checkatlas, g)
        assert (mask.width, mask.height) == (p['width'], p['height'])
        assert hashlib.sha256(mask.tobytes()).hexdigest() == p['alpha_sha256'], chr(g['index'])
    byid = {g['index']: g for g in check['m_CharacterRects']}
    for cp, g in approved.items():
        assert glyph_mask(checkatlas, byid[cp]).tobytes() == glyph_mask(sample_atlas, g).tobytes()
        assert byid[cp]['vert'] == g['vert'] and byid[cp]['advance'] == g['advance']
    before = {o.path_id: o.get_raw_data() for o in load_font(source)[0].objects}
    after = {o.path_id: o.get_raw_data() for o in checkenv.objects}
    assert set(before) == set(after)
    changed = sorted((pid for pid in before if before[pid] != after[pid]))
    assert changed == [10, 4384]
    report = {'font': str(FACE), 'font_sha256': sha(FACE), 'approved_revision': 'v3', 'raster_size': 23, 'stroke': 0.125, 'fullwidth_advance': 24, 'glyphs': len(records), 'counts': dict(counts), 'original_symbol_fallback_characters': fallback, 'atlas': [4096, 4096], 'used_height': y + rowheight, 'sample_pixels_and_metrics_identical': True, 'changed_object_ids': changed, 'output': str(output), 'sha256': sha(output), 'runtime_tested': False}
    save(WORK / 'font_glyph_proof.json', proof)
    save(WORK / 'font_advance_map.json', {str(g['index']): g['advance'] for g in records})
    save(DURABLE / '完整字库_独立回读.json', report)
    log(f'完整字库完成：{len(records)}字形，原生资源独立重开逐字像素核验通过；v3全部样本字形和度量一致。原字体缺少替代的符号保留原图形，正文/补译全文覆盖仍以最终打包清单复核。')
if __name__ == '__main__':
    main()
