"""Write a small native font sample and preview the decoded RGBA4444 glyphs.

No release, DLL, native module or installed game file is changed.
"""
import _ptp_source_config_c2377310ae as _ptp_config
from copy import deepcopy
from pathlib import Path
import hashlib
import json
import struct
import sys
from project import DEPS, DURABLE, FONTS, WORK, log, save, sha
sys.path.insert(0, str(DEPS))
import UnityPy
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
from build_font_preview import glyph_mask
OUT = WORK / 'revision_ui_outline_20261205'
REPORT = DURABLE / '辞典与描边修订_20261205'
SAMPLE = '春夏秋冬花月山水天地'
SENTENCE = '（再紧张也没用……吧。'
SENTENCE2 = '差不多该走了）'
OUTLINE = 34

def outline_rgba(fill_mask):
    fill = Image.new('L', (fill_mask.width + 2, fill_mask.height + 2))
    fill.paste(fill_mask, (1, 1))
    border = fill.filter(ImageFilter.MaxFilter(3))
    rgba = bytearray()
    for f, o in zip(fill.tobytes(), border.tobytes()):
        a = 255 - ((255 - f) * (255 - o) + 127) // 255
        color = (255 * f + (OUTLINE * o * (255 - f) + 127) // 255 + a // 2) // a if a else 0
        rgba.extend((color, color, color, a))
    return (Image.frombytes('RGBA', fill.size, bytes(rgba)), fill)

def encode_rgba4444(image):
    raw = image.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()
    output = bytearray(len(raw) // 2)
    for index in range(0, len(raw), 4):
        r, g, b, a = (min(15, (v + 8) // 17) for v in raw[index:index + 4])
        value = r << 12 | g << 8 | b << 4 | a
        struct.pack_into('<H', output, index // 2, value)
    return bytes(output)

def glyph_rgba(atlas, glyph):
    uv = glyph['uv']
    image = atlas.crop((round(uv['x'] * atlas.width), round((1 - uv['y']) * atlas.height), round((uv['x'] + uv['width']) * atlas.width), round((1 - uv['y'] - uv['height']) * atlas.height)))
    return image.transpose(Image.Transpose.ROTATE_90 if glyph['flipped'] else Image.Transpose.FLIP_TOP_BOTTOM)

def render(atlas, records, text, color_texture=False):
    glyphs = {g['index']: g for g in records}
    width = round(sum((glyphs[ord(c)]['advance'] for c in text))) + 16
    out = Image.new('RGBA', (width, 46), (240, 234, 217, 255))
    for dx, dy, tint in [(-1, -1, (128, 128, 128, 192)), (1, 1, (200, 200, 200, 64)), (0, 0, (255, 255, 255, 255))]:
        cursor = 8.0
        for c in text:
            g = glyphs[ord(c)]
            if color_texture:
                image = glyph_rgba(atlas, g)
                channels = [ch.point(lambda v, t=t: (v * t + 127) // 255) for ch, t in zip(image.split(), tint)]
                image = Image.merge('RGBA', channels)
            else:
                mask = glyph_mask(atlas, g)
                image = Image.new('RGBA', mask.size, tint[:3] + (255,))
                image.putalpha(mask.point(lambda v: (v * tint[3] + 127) // 255))
            x = round(cursor + g['vert']['x']) + dx
            y = 29 - round(g['vert']['y']) + dy
            out.alpha_composite(image, (x, y))
            cursor += g['advance']
    return out.convert('RGB')

def main():
    OUT.mkdir(exist_ok=True)
    REPORT.mkdir(exist_ok=True)
    target = OUT / 'outline_sample_v2.resources.assets'
    assert not target.exists(), 'Do not overwrite an existing preview.'
    baseline = WORK / 'repair_crlf_resources_20261205/Media/resources.assets'
    assert sha(baseline) == 'a2e0769050a96a4bf361afc792fa4a428145a217c128d2a4200509b98163d262'
    env = UnityPy.load(str(baseline))
    objects = {o.path_id: o for o in env.objects}
    original_raw = {pid: o.get_raw_data() for pid, o in objects.items()}
    font = objects[4384].read_typetree()
    current_font = deepcopy(font)
    current_atlas = objects[10].read().image.getchannel('A')
    current = {g['index']: g for g in font['m_CharacterRects']}
    chars = sorted(set(SAMPLE + SENTENCE + SENTENCE2 + '，。！？；：「」……——'), key=ord)
    atlas = Image.new('RGBA', (512, 256))
    records = []
    expected = {}
    x, y, row_h = (2, 2, 0)
    for char in chars:
        old = current[ord(char)]
        mask = glyph_mask(current_atlas, old)
        image, fill = outline_rgba(mask)
        if x + image.width + 2 > atlas.width:
            x, y, row_h = (2, y + row_h + 4, 0)
        assert y + image.height + 2 <= atlas.height
        atlas.paste(image.transpose(Image.Transpose.FLIP_TOP_BOTTOM), (x, y))
        vert = deepcopy(old['vert'])
        vert.update(x=vert['x'] - 1, y=vert['y'] + 1, width=vert['width'] + 2, height=vert['height'] - 2)
        g = {'index': ord(char), 'uv': {'x': x / 512, 'y': 1 - y / 256, 'width': image.width / 512, 'height': -image.height / 256}, 'vert': vert, 'advance': old['advance'], 'flipped': False}
        records.append(g)
        expected[char] = {'image': image, 'fill': fill, 'old': old}
        x += image.width + 4
        row_h = max(row_h, image.height)
    font['m_CharacterRects'] = records
    objects[4384].save_typetree(font)
    tex = objects[10].read()
    tex.m_Width, tex.m_Height = atlas.size
    tex.m_TextureFormat = 13
    tex.image_data = encode_rgba4444(atlas)
    tex.m_CompleteImageSize = len(tex.image_data)
    tex.m_MipCount = 1
    tex.m_StreamData.path = ''
    tex.m_StreamData.offset = tex.m_StreamData.size = 0
    tex.save()
    material = objects[9].read_typetree()
    material['m_Shader'] = {'m_FileID': 0, 'm_PathID': 25}
    objects[9].save_typetree(material)
    target.write_bytes(objects[4384].assets_file.save())
    reopened = UnityPy.load(str(target))
    actual = {o.path_id: o for o in reopened.objects}
    written_font = actual[4384].read_typetree()
    written_atlas = actual[10].read().image
    assert written_atlas.mode == 'RGBA'
    proof = {}
    for g in written_font['m_CharacterRects']:
        c = chr(g['index'])
        image = glyph_rgba(written_atlas, g)
        expected_image = expected[c]['image']
        for wanted, got in zip(expected_image.tobytes(), image.tobytes()):
            assert got == min(15, (wanted + 8) // 17) * 17, (c, wanted, got)
        old = expected[c]['old']
        assert g['advance'] == old['advance']
        assert g['vert']['x'] + 1 == old['vert']['x'] and g['vert']['y'] - 1 == old['vert']['y']
        proof[c] = {'rgba_sha256': hashlib.sha256(image.tobytes()).hexdigest(), 'fill_alpha_sha256': hashlib.sha256(expected[c]['fill'].tobytes()).hexdigest(), 'advance': g['advance'], 'original_fill_pixels_and_native_pen_positions_preserved': True}
    changed = [pid for pid in actual if actual[pid].get_raw_data() != original_raw[pid]]
    assert sorted(changed) == [9, 10, 4384]
    assert actual[25].get_raw_data() == original_raw[25]
    source = UnityPy.load(str(WORK / 'psarc/Media/resources.assets'))
    sourceobjs = {o.path_id: o for o in source.objects}
    jp_font = sourceobjs[4384].read_typetree()
    jp_atlas = sourceobjs[10].read().image.getchannel('A')
    canvas = Image.new('RGB', (1360, 1220), (246, 244, 239))
    draw = ImageDraw.Draw(canvas)
    label = ImageFont.truetype(str(FONTS / 'NotoSansCJKsc-Regular.otf'), 22)
    title = ImageFont.truetype(str(FONTS / 'NotoSansCJKsc-Medium.otf'), 29)
    draw.text((30, 18), 'TOKYO ヤマノテ BOYS · 连续深色描边对比', font=title, fill=(30, 34, 42))
    draw.text((30, 67), '同样十字：春夏秋冬花月山水天地 ｜ 实际游戏字库写入、重新解码后取样', font=label, fill=(60, 65, 73))
    for y, caption, image in [(130, '原版日文字库 / 原描边', render(jp_atlas, jp_font['m_CharacterRects'], SAMPLE)), (365, '当前中文字库 / 原描边', render(current_atlas, current_font['m_CharacterRects'], SAMPLE)), (600, '拟调整 / 完整深灰轮廓', render(written_atlas, written_font['m_CharacterRects'], SAMPLE, True))]:
        draw.text((30, y), caption, font=label, fill=(30, 34, 42))
        canvas.paste(image, (500, y - 13))
        canvas.paste(image.resize((image.width * 4, image.height * 4), Image.Resampling.NEAREST), (30, y + 35))
    draw.text((30, 865), '截图对白：当前效果 / 拟调整效果（2倍像素放大）', font=label, fill=(30, 34, 42))
    for col, (name, colored, texatlas, ft) in enumerate([('当前', False, current_atlas, current_font), ('拟调整', True, written_atlas, written_font)]):
        draw.text((30 + col * 665, 910), name, font=label, fill=(30, 34, 42))
        for j, sentence in enumerate([SENTENCE, SENTENCE2]):
            image = render(texatlas, ft['m_CharacterRects'], sentence, colored)
            canvas.paste(image.resize((image.width * 2, image.height * 2), Image.Resampling.NEAREST), (30 + col * 665, 947 + j * 91))
    draw.text((30, 1170), 'CPU静态材质模拟，非游戏截图。字体、字号、基线、字距、行距和正文不变。', font=label, fill=(65, 70, 79))
    preview = REPORT / '描边对比_v2_十字与截图对白_待确认.png'
    canvas.save(preview)
    report = {'status': 'native_font_sample_static_verified_awaiting_visual_confirmation', 'preview': str(preview), 'sample': SAMPLE, 'sample_resource': str(target), 'sample_resource_sha256': sha(target), 'changed_objects': changed, 'shader': 'existing native PSV Sprites/Default2 (pathID25); program bytes unchanged', 'outline_color_rgb': [OUTLINE] * 3, 'outline_radius_native_px': 1, 'texture_format': 'RGBA4444 / 13', 'alpha_rgb_quantization': 'nearest 4bit; native decoder exact', 'raster_family_size_fill_and_advance_change': False, 'native_source_fill_alpha_preserved_before_color_composition': True, 'other_objects_including_all_crlf_scripts_byte_identical': True, 'glyphs': proof, 'runtime_tested': False, 'game_installed': False, 'full_font_estimated_texture_bytes': 4096 * 4096 * 2, 'baseline_full_font_texture_bytes': 4096 * 4096, 'limitation': 'GPU result and font peak memory require user validation; preview does not establish them.'}
    save(REPORT / '描边小样_v2_独立回读.json', report)
    log(_ptp_config.value('text_data_733d610cb2'))
    print(json.dumps({k: v for k, v in report.items() if k != 'glyphs'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
