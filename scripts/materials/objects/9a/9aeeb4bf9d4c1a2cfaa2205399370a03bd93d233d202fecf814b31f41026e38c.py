"""Ten-glyph outline-only preview, using the actual uniform-font FFUs.

Only the ten review glyphs are changed in these candidate FFUs. White pixels,
mappings, and all other glyphs remain unchanged. Normal gets one transparent
bottom storage row before expansion, since its old outline touches the edge.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2acd589aad as _ptp_config
from context import *
from font_format import decode
from native_core import NativeCore
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import bws_ffu_font as uf
DESTINATION = TASK / 'outline_bolder_preview_r2'
SAMPLE = '少女王子物語夢愛希望'

def glyph_record_hash(glyph):
    return sha(struct.pack('<2I', glyph['width'], glyph['height']) + glyph['bytes'])

def expand_black_outline(font, char, pixels=1, bottom_padding=0):
    bitmap, source = decode(font, char)
    width, height = bitmap.size
    if bottom_padding:
        larger = Image.new('RGBA', (width, height + bottom_padding))
        larger.paste(bitmap)
        bitmap = larger
        height += bottom_padding
    alpha = bitmap.getchannel('A')
    padded = Image.new('L', (width + 2 * pixels, height + 2 * pixels))
    padded.paste(alpha, (pixels, pixels))
    extended = padded.filter(ImageFilter.MaxFilter(pixels * 2 + 1))
    outside = extended.copy()
    ImageDraw.Draw(outside).rectangle((pixels, pixels, pixels + width - 1, pixels + height - 1), fill=0)
    assert outside.getbbox() is None, ('expanded outline would clip', char, alpha.getbbox())
    expanded = extended.crop((pixels, pixels, pixels + width, pixels + height))
    palette = font['palette']
    black = [index for index, color in enumerate(palette) if color[:3] == (0, 0, 0) and color[3] > 0]
    assert black
    stride = (width + 7) // 8 * 8
    indices = [part for value in source['bytes'][:source['pixel_bytes']] for part in (value >> 4, value & 15)]
    indices += [font['transparent_index']] * (stride * bottom_padding)
    previous = list(indices)
    new_alpha = expanded.tobytes()
    fill_positions, changed = ([], 0)
    for y in range(height):
        for x in range(width):
            position = y * stride + x
            old_index = indices[position]
            red, green, blue, opacity = palette[old_index]
            if (red, green, blue) != (0, 0, 0) and opacity > 0:
                fill_positions.append(position)
                continue
            wanted = new_alpha[y * width + x]
            if wanted > opacity:
                new_index = min(black, key=lambda index: abs(palette[index][3] - wanted))
                assert palette[new_index][3] >= opacity
                if new_index != old_index:
                    indices[position] = new_index
                    changed += 1
    assert changed > 0, ('no black outline expansion', char)
    packed = bytes((indices[index] << 4 | indices[index + 1] for index in range(0, len(indices), 2)))
    packed += source['bytes'][source['pixel_bytes']:]
    assert all((previous[position] == indices[position] for position in fill_positions))
    return ((width, height, packed), {'char': char, 'black_pixels_added_or_darkened': changed, 'fill_pixel_indices_identical': True, 'expanded_outline_fits_written_cell': True, 'before_ink_bounds': alpha.getbbox(), 'after_ink_bounds': expanded.getbbox(), 'bottom_storage_padding': bottom_padding})

def main():
    assert not DESTINATION.exists()
    DESTINATION.mkdir()
    record(_ptp_config.value('text_data_18d504d2c8'))
    source_manifest = json.loads((TASK / 'uniform_font_candidate_manifest.json').read_text('utf-8'))
    expected = {row['file']: row for row in source_manifest['fonts']}
    old_fonts, new_fonts, proofs = ({}, {}, [])
    for name in ('advfont.ffu', 'font_Normal.ffu', 'sysfont.ffu'):
        source_path = TASK / 'uniform_font_candidate' / name
        raw = source_path.read_bytes()
        assert sha(raw) == expected[name]['candidate_sha256']
        old = read_font(raw)
        glyphs = [(row['width'], row['height'], row['bytes']) for row in old['glyphs']]
        edits = []
        changed_indices = set()
        if name != 'sysfont.ffu':
            for char in SAMPLE:
                index = old['mapping'][utf8key(char)]
                glyphs[index], proof = expand_black_outline(old, char, bottom_padding=1 if name == 'font_Normal.ffu' else 0)
                changed_indices.add(index)
                edits.append(proof)
            output = uf.write_uf(uf.UF(raw[:32], old['prefix'], old['footer'], glyphs, dict(old['mapping'])))
        else:
            output = raw
        (DESTINATION / name).write_bytes(output)
        actual = read_font((DESTINATION / name).read_bytes())
        assert actual['mapping'] == old['mapping']
        assert actual['prefix'] == old['prefix'] and actual['footer'] == old['footer']
        assert len(actual['glyphs']) == len(old['glyphs'])
        for index, (before, after) in enumerate(zip(old['glyphs'], actual['glyphs'], strict=True)):
            if index not in changed_indices:
                assert (before['width'], before['height']) == (after['width'], after['height'])
                assert before['bytes'] == after['bytes']
            else:
                assert after['width'] == before['width']
                assert after['height'] == before['height'] + (1 if name == 'font_Normal.ffu' else 0)
        sample_proofs = []
        for char in SAMPLE:
            before_image, before = decode(old, char)
            after_image, after = decode(actual, char)
            if after_image.height != before_image.height:
                padded_before = Image.new('RGBA', after_image.size)
                padded_before.paste(before_image)
                before_image = padded_before
            for before_color, after_color in zip(before_image.get_flattened_data(), after_image.get_flattened_data(), strict=True):
                if before_color[:3] != (0, 0, 0) and before_color[3] > 0:
                    assert before_color == after_color, ('white fill changed', name, char)
                elif before_color != after_color:
                    assert after_color[:3] == (0, 0, 0) and after_color[3] >= before_color[3]
            sample_proofs.append({'char': char, 'before_record_sha256': glyph_record_hash(before), 'after_record_sha256': glyph_record_hash(after), 'white_fill_unchanged': True, 'before_dimensions': [before['width'], before['height']], 'after_dimensions': [after['width'], after['height']]})
        old_fonts[name], new_fonts[name] = (old, actual)
        proofs.append({'font': name, 'source_sha256': sha(raw), 'candidate_sha256': sha(output), 'only_sample_glyphs_changed': sorted(changed_indices), 'outline_expansion_bitmap_pixels': 1 if name != 'sysfont.ffu' else 0, 'white_fill_palette_and_unused_glyphs_unchanged': True, 'bottom_storage_padding': 1 if name == 'font_Normal.ffu' else 0, 'native_quad_height_unchanged_white_display_scale_factor': 75 / 76 if name == 'font_Normal.ffu' else 1, 'sample_records': sample_proofs, 'expansion_details': edits})
    core = NativeCore({Path(name).stem: (DESTINATION / name).read_bytes() for name in new_fonts})
    address = core.arena + 1310720
    for index, name in enumerate(('sysfont.ffu', 'advfont.ffu', 'font_Normal.ffu')):
        font = new_fonts[name]
        for char in SAMPLE:
            core.cpu.mem_write(address, bytes(8))
            result = core.invoke(1227408, [core.font_states[index], utf8key(char), address, address + 4])
            sizes = list(struct.unpack('<2I', core.cpu.mem_read(address, 8)))
            glyph = font['glyphs'][font['mapping'][utf8key(char)]]
            assert result == 1 and sizes == [glyph['width'], glyph['height']]
    image = Image.new('RGB', (1380, 1070), '#edf0f4')
    draw = ImageDraw.Draw(image)
    heading = ImageFont.truetype(_ptp_config.value('input_5846bf589e'), 28)
    label = ImageFont.truetype(_ptp_config.value('input_5846bf589e'), 22)
    draw.text((20, 14), '黑色描边加粗对比 · 霞鹜文楷 · 实际字库十字样本', font=heading, fill='#1a2535')
    draw.text((20, 56), '黑色轮廓向外增加 1 个字库像素；白色笔画的粗细和像素保持。', font=label, fill='#364258')
    draw.text((20, 88), 'normal 下方增加 1 像素字格余量以防裁边（75 → 76）；正文和 sys 字格尺寸保持。', font=label, fill='#364258')
    draw.text((20, 120), '上行：上一版统一字体候选\u3000下行：描边加粗候选\u3000｜\u3000放大读回预览，非游戏截图', font=label, fill='#364258')
    y = 168
    for name, factor, title in (('advfont.ffu', 1.25, '正文 advfont.ffu'), ('font_Normal.ffu', 1.25, 'normal / font_Normal.ffu'), ('sysfont.ffu', 3, 'sys / sysfont.ffu（无黑色描边，保持原样）')):
        draw.text((20, y), title, font=heading, fill='#1a2535')
        y += 43
        rows = [('上一版', old_fonts[name]), ('加粗后', new_fonts[name])]
        if name == 'sysfont.ffu':
            rows = [('保持原样', new_fonts[name])]
        for caption, font in rows:
            draw.text((20, y + 38), caption, font=label, fill='#1a2535')
            for column, char in enumerate(SAMPLE):
                bitmap, _ = decode(font, char)
                bitmap = bitmap.resize((round(bitmap.width * factor), round(bitmap.height * factor)), Image.Resampling.NEAREST)
                cell = Image.new('RGBA', (108, 110), '#727987')
                assert bitmap.width <= cell.width and bitmap.height <= cell.height
                cell.alpha_composite(bitmap, ((108 - bitmap.width) // 2, (110 - bitmap.height) // 2))
                image.paste(cell.convert('RGB'), (150 + column * 118, y))
            y += 118
        y += 24
    image = image.crop((0, 0, image.width, y))
    preview = DESTINATION / '描边加粗1px_实际字库十字对照_v2.png'
    image.save(preview)
    durable_preview = REPORT_DIR / preview.name
    assert not durable_preview.exists()
    durable_preview.write_bytes(preview.read_bytes())
    result = {'status': 'outline-preview-awaiting-user-confirmation', 'source_family': '霞鹜文楷', 'sample': SAMPLE, 'candidate_directory': str(DESTINATION), 'preview': str(durable_preview), 'preview_sha256': sha(preview.read_bytes()), 'sample_only': True, 'full_font_generated_with_thicker_outline': False, 'new_patch_produced': False, 'runtime_tested': False, 'native_sample_lookup_passed': True, 'fonts': proofs}
    dump('manifest.json', result, DESTINATION)
    dump('描边加粗1px十字候选记录_v2.json', result, REPORT_DIR)
    record(_ptp_config.value('text_data_8cf2fccef8'))
    print(json.dumps({'status': result['status'], 'preview': str(durable_preview), 'sample_only': True, 'runtime_tested': False, 'fonts': [{'file': row['font'], 'outline_expansion': row['outline_expansion_bitmap_pixels']} for row in proofs]}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
