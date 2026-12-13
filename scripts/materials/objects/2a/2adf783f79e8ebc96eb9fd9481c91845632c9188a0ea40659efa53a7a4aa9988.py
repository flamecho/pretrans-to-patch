"""Use accepted MAIN glyphs verbatim, retaining FD's font metadata/shader."""
import _ptp_source_config_c2377310ae as _ptp_config
from copy import deepcopy
import hashlib
import re
from fd_common import ROOT, OLD, MAIN, DURABLE, load, save, sha, log
import UnityPy
from PIL import Image, ImageDraw, ImageFont

def glyph(atlas, record):
    uv = record['uv']
    image = atlas.crop((round(uv['x'] * atlas.width), round((1 - uv['y']) * atlas.height), round((uv['x'] + uv['width']) * atlas.width), round((1 - uv['y'] - uv['height']) * atlas.height)))
    return image.transpose(Image.Transpose.ROTATE_90 if record['flipped'] else Image.Transpose.FLIP_TOP_BOTTOM)

def render(atlas, records, text, colored):
    records = {g['index']: g for g in records}
    image = Image.new('RGBA', (round(sum((records[ord(c)]['advance'] for c in text))) + 16, 46), (240, 234, 217, 255))
    for dx, dy, tint in [(-1, -1, (128, 128, 128, 192)), (1, 1, (200, 200, 200, 64)), (0, 0, (255, 255, 255, 255))]:
        cursor = 8.0
        for char in text:
            record = records[ord(char)]
            bitmap = glyph(atlas, record)
            if not colored:
                alpha = bitmap.getchannel('A')
                bitmap = Image.new('RGBA', alpha.size, (255, 255, 255, 255))
                bitmap.putalpha(alpha)
            bitmap = Image.merge('RGBA', [band.point(lambda value, factor=factor: (value * factor + 127) // 255) for band, factor in zip(bitmap.split(), tint)])
            image.alpha_composite(bitmap, (round(cursor + record['vert']['x']) + dx, 29 - round(record['vert']['y']) + dy))
            cursor += record['advance']
    return image.convert('RGB')

def main():
    output = ROOT / 'font/Media/resources.assets'
    assert not output.exists(), 'Do not overwrite a completed font.'
    source = OLD / 'extract/cache/psarc/Media/resources.assets'
    accepted = MAIN / 'revision_ui_outline_20261205/outline_rgba32_v022/Media/resources.assets'
    locks = load(ROOT / 'input_lock.json')
    assert sha(accepted) == locks['main_accepted_resources']['sha256']
    fd = UnityPy.load(str(source))
    md = UnityPy.load(str(accepted))
    objects = {o.path_id: o for o in fd.objects}
    reference = {o.path_id: o for o in md.objects}
    before = {pid: hashlib.sha256(o.get_raw_data()).hexdigest() for pid, o in objects.items()}
    font = objects[5670].read_typetree()
    original_font = deepcopy(font)
    old_atlas = objects[10].read().image.convert('RGBA')
    main_font = reference[4384].read_typetree()
    main_atlas = reference[10].read().image
    assert {k: v for k, v in font.items() if k != 'm_CharacterRects'} == {k: v for k, v in main_font.items() if k != 'm_CharacterRects'}
    clean = lambda script: re.sub('GpuProgramID \\d+', 'GpuProgramID N', script)
    assert clean(objects[25].read_typetree()['m_Script']) == clean(reference[25].read_typetree()['m_Script'])
    font['m_CharacterRects'] = deepcopy(main_font['m_CharacterRects'])
    objects[5670].save_typetree(font)
    objects[10].save_typetree(reference[10].read_typetree())
    material = objects[9].read_typetree()
    material['m_Shader'] = {'m_FileID': 0, 'm_PathID': 25}
    objects[9].save_typetree(material)
    output.parent.mkdir(parents=True)
    output.write_bytes(objects[5670].assets_file.save())
    reopened = UnityPy.load(str(output))
    written = {o.path_id: o for o in reopened.objects}
    changed = sorted((pid for pid, obj in written.items() if hashlib.sha256(obj.get_raw_data()).hexdigest() != before[pid]))
    assert set(written) == set(objects) and changed == [9, 10, 5670]
    actual_font = written[5670].read_typetree()
    actual_atlas = written[10].read().image
    assert actual_font == main_font and actual_atlas.tobytes() == main_atlas.tobytes()
    assert written[25].get_raw_data() == objects[25].get_raw_data()
    all_proof = {}
    for record in actual_font['m_CharacterRects']:
        bitmap = glyph(actual_atlas, record)
        all_proof[str(record['index'])] = hashlib.sha256(bitmap.tobytes()).hexdigest()
    assert len(all_proof) == 14613
    intake = load(ROOT / 'intake_report.json')
    assert not intake['missing_from_accepted_main'] and (not intake['fd_original_mapping_missing_from_main'])
    sample = '春夏秋冬花月山水天地'
    preview = DURABLE / 'FD原版_MAIN已验收_FD重制_实际十字对比.png'
    canvas = Image.new('RGB', (1220, 755), (246, 244, 239))
    draw = ImageDraw.Draw(canvas)
    labels = ImageFont.truetype(_ptp_config.value('input_9fdd0f0e74'), 23)
    draw.text((25, 20), 'FAN DISC重制：沿用MAIN已验收的寒蝉全圆体与连续深灰描边', font=labels, fill=(35, 38, 42))
    for row, (caption, atlas, ft, colored) in enumerate([('FD原版实际日文字库', old_atlas, original_font, False), ('MAIN v0.2.2已验收字库', main_atlas, main_font, True), ('FD重制写入后独立回读', actual_atlas, actual_font, True)]):
        y = 85 + row * 205
        draw.text((25, y), caption, font=labels, fill=(35, 38, 42))
        picture = render(atlas, ft['m_CharacterRects'], sample, colored)
        canvas.paste(picture, (650, y - 12))
        canvas.paste(picture.resize((picture.width * 4, picture.height * 4), Image.Resampling.NEAREST), (25, y + 32))
    draw.text((25, 720), '实际字库静态回读，非运行截图。后两行字形、位置、步长及RGBA像素完全一致。', font=labels, fill=(65, 70, 79))
    canvas.save(preview)
    save(ROOT / 'font/glyph_rgba_hashes.json', all_proof)
    save(ROOT / 'font/advance_map.json', {str(g['index']): g['advance'] for g in actual_font['m_CharacterRects']})
    report = {'status': 'PASS_ACCEPTED_MAIN_RGBA32_FONT_EXACT_REUSE', 'font': '寒蝉全圆体 v3.200 Regular', 'source_font': _ptp_config.value('input_a2592b14b4'), 'source_font_sha256': 'f017ad472e2a90092dbdb731421962327fb39281ceb61aad98c86d684d7ce53e', 'reference_main_version': '0.2.2 user accepted', 'glyphs': 14613, 'required_fixed_codepoints': 3418, 'missing_required': [], 'original_fd_8206_mappings_retained': True, 'all_rgba_pixels_vertices_uv_and_advances_exactly_equal_main': True, 'changed_object_ids': changed, 'fd_existing_shader_program_bytes_unchanged': True, 'rgba_texture_bytes': 67108864, 'raster_size': 23, 'fill_stroke_pixels': 0.125, 'outline_color_rgb': [68, 68, 68], 'outline_radius_pixels': 1, 'native_font_size': 22, 'native_line_spacing': 44, 'pixel_scale': actual_font['m_PixelScale'], 'resource_sha256': sha(output), 'preview': str(preview), 'runtime_tested': False, 'approval_basis': 'User explicitly requested exactly the accepted MAIN font/style; no new font selection.'}
    save(ROOT / 'font/report.json', report)
    save(DURABLE / '同字体字库_独立回读.json', report)
    log(_ptp_config.value('text_data_71af22cab4'))
if __name__ == '__main__':
    main()
