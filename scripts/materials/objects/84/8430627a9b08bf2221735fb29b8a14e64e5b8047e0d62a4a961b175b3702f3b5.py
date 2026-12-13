"""Make a versioned ten-glyph B+edge preview, not a complete game font."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_7959bc26cb as _ptp_config
from dataclasses import asdict
import hashlib
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from build_font_preview import CHARS, FONT_ROOT, LABEL_FONT, line, mask_hash, rasterize
from intake import REPORT, ROOT, progress, save
from native_font_sample import NativeFont, decode_bc4_block

def outlined_masks(original, fills, radius_native_pixels=1.0):
    """Keep the chosen fill; composite a separately rasterized rounded edge behind it."""
    scale = 4
    stroke_width = round(radius_native_pixels * scale)
    assert stroke_width > 0 and stroke_width == radius_native_pixels * scale
    padding = 8 * scale
    width, height = (original.tglp.cell_width, original.tglp.cell_height)
    face = ImageFont.truetype(str(FONT_ROOT / 'SourceHanSerifSC-SemiBold.otf'), 48 * scale)
    result = {}
    records = []
    for char in CHARS:
        stroke = Image.new('L', (width * scale + padding * 2, height * scale + padding * 2))
        ImageDraw.Draw(stroke).text((padding, padding + original.tglp.baseline * scale), char, font=face, fill=255, anchor='ls', stroke_width=stroke_width, stroke_fill=255)
        bounds = stroke.getbbox()
        assert bounds is not None
        assert bounds[0] >= padding and bounds[1] >= padding
        assert bounds[2] <= padding + width * scale
        assert bounds[3] <= padding + height * scale
        stroke = stroke.crop((padding, padding, padding + width * scale, padding + height * scale))
        stroke = stroke.resize((width, height), Image.Resampling.LANCZOS)
        fill = np.asarray(fills[char], dtype=np.uint32)
        edge = np.asarray(stroke, dtype=np.uint32)
        combined = fill + ((255 - fill) * edge * 127 + 32512) // 65025
        assert np.all(combined >= fill)
        assert np.all(combined[fill == 255] == 255)
        image = Image.fromarray(combined.astype(np.uint8))
        assert image.getbbox()[2] < width and image.getbbox()[3] < height
        result[char] = image
        records.append({'char': char, 'fill_input_sha256': mask_hash(fills[char]), 'rounded_stroke_sha256': mask_hash(stroke), 'combined_input_sha256': mask_hash(image), 'high_resolution_stroke_bbox': list(bounds), 'padded_high_resolution_cell': [padding, padding, padding + width * scale, padding + height * scale]})
    return (result, records)

def independently_check(font, chars):
    """Check every BC4 block touched by the sample via Pillow's compiled codec."""
    blocks = set()
    for char in chars:
        _, sheet, left, top = font.box(char)
        for y in range(font.tglp.cell_height):
            for x in range(font.tglp.cell_width):
                blocks.add(font.address(sheet, (left + x) // 4, (font.texture.height - 1 - top - y) // 4))
    error = 0
    for address in sorted(blocks):
        block = font.data[address:address + 8]
        independent = Image.frombytes('L', (4, 4), block, 'bcn', 4)
        independent_values = np.asarray(independent).reshape(-1).astype(int)
        local = np.frombuffer(decode_bc4_block(block), dtype=np.uint8).astype(int)
        error = max(error, int(np.max(np.abs(independent_values - local))))
    assert error == 0
    return {'status': 'PASS', 'independent_decoder': 'Pillow compiled BC4 decoder', 'blocks_compared': len(blocks), 'maximum_error': error}

def main():
    output = ROOT / 'font_preview_v2_B_light_edge'
    assert not output.exists(), 'Inspect the existing preview rather than overwrite it'
    original = NativeFont((ROOT / 'original_font_members/main.bffnt').read_bytes())
    selected = NativeFont((ROOT / 'font_preview_v1/preview_only_B_main.bffnt').read_bytes())
    previous = json.loads((REPORT / '字体预览与覆盖_v1.json').read_text('utf-8'))
    previous_b, = [item for item in previous['candidates'] if item['label'] == 'B']
    fills = rasterize(FONT_ROOT / 'SourceHanSerifSC-SemiBold.otf', 48, original)
    for item in previous_b['samples']:
        assert mask_hash(fills[item['char']]) == item['input_mask_sha256']
    masks, raster_records = outlined_masks(original, fills)
    data = original.replace_samples(masks)
    readback = NativeFont(data)
    assert len(data) == len(original.data)
    assert readback.font.char_map == original.font.char_map
    assert asdict(readback.font.finf) == asdict(original.font.finf)
    check = independently_check(readback, CHARS)
    output.mkdir()
    native_file = output / 'preview_only_B_light_edge_main.bffnt'
    native_file.write_bytes(data)
    readback = NativeFont(native_file.read_bytes())
    for item in raster_records:
        char = item['char']
        index = original.font.char_map[ord(char)]
        width = readback.font.get_char_width(index)
        previous_width = original.font.get_char_width(index)
        assert (width.char_width, width.left) == (previous_width.char_width, previous_width.left)
        image = readback.glyph(char)
        assert image.getbbox()
        image.save(output / f'B_light_edge_{ord(char):04X}.png')
        item.update({'glyph_index': index, 'native_decoded_sha256': mask_hash(image), 'native_ink_bbox': list(image.getbbox()), 'native_widths': asdict(width)})
    canvas = Image.new('RGB', (1320, 932), '#1d2a36')
    draw = ImageDraw.Draw(canvas)
    title = ImageFont.truetype(str(LABEL_FONT), 32)
    label = ImageFont.truetype(str(LABEL_FONT), 23)
    small = ImageFont.truetype(str(LABEL_FONT), 19)
    draw.text((30, 20), '誓愿院篇｜B 加浅色细描边 · 十字字库对照', font=title, fill='#f2f6fa')
    draw.text((30, 72), '相同十字：星空月夜心恋世界約束\u3000｜\u3000实际 BC4 小样保存后回读，以下为 2 倍展示', font=small, fill='#bbccda')
    rows = [(original, '原游戏日文字库', '原字形与原外缘'), (selected, 'B · 上版无额外描边', '思源宋体 SemiBold / 48 px'), (readback, 'B · 新版浅色细描边', '约 1 px 圆润外缘 / 强度 127')]
    for i, (font, name, detail) in enumerate(rows):
        top = 118 + i * 174
        draw.rounded_rectangle((20, top, 1300, top + 160), radius=10, fill='#263746')
        draw.text((35, top + 24), name, font=label, fill='#f5f7fa')
        draw.text((35, top + 66), detail, font=small, fill='#b3c6d6')
        strip = line(font)
        enlarged = strip.resize((strip.width * 2, strip.height * 2), Image.Resampling.NEAREST)
        canvas.paste(enlarged, (280, top + 15), enlarged)
        strip.save(output / f'row_{i}_native_pixels.png')
    draw.text((30, 659), '原生像素大小对照（1 倍；非游戏最终显示倍率）', font=label, fill='#f2f6fa')
    for x, font, name in [(35, original, '原版'), (695, readback, 'B 加浅色细边')]:
        draw.rounded_rectangle((x - 10, 704, x + 590, 812), radius=8, fill='#263746')
        draw.text((x, 709), name, font=small, fill='#bbccda')
        strip = line(font)
        canvas.paste(strip, (x + 15, 744), strip)
    draw.text((30, 837), 'B 的实心笔画、48 px 栅格、基线与原全角步长 47 保留；单独增加浅色边层。', font=small, fill='#cedbe5')
    draw.text((30, 870), 'CPU 字库覆盖遮罩预览，非游戏截图；最终颜色及缩放仍由原生渲染器决定。', font=small, fill='#a3b8c9')
    draw.text((30, 900), '仅写入十字预览小样；未制作完整字库或正式补丁。', font=small, fill='#a3b8c9')
    preview = REPORT / '十字字库对比_v2_B浅色描边.png'
    assert not preview.exists()
    canvas.save(preview)
    record = {'preview_only': True, 'sample_text': CHARS, 'sample_characters': len(CHARS), 'user_selected_family_and_weight': 'B / Source Han Serif SC SemiBold', 'user_requested_revision': '参照原字体加上浅色描边', 'revised_preview_approved': False, 'raster_size': 48, 'oversample': 4, 'baseline': original.tglp.baseline, 'original_cell': [original.tglp.cell_width, original.tglp.cell_height], 'fill_masks_identical_to_v1_B': True, 'outline': {'method': 'separate rounded FreeType stroke, fill composited over edge', 'radius_native_pixels': 1.0, 'maximum_edge_strength': 127, 'reference': 'decoded original samples have a strong outer-band mode of 127/255', 'color_limit': 'single-channel BC4 coverage; native runtime color and GPU compositing are not established by this CPU preview'}, 'native_sample_file': str(native_file), 'native_sample_sha256': hashlib.sha256(data).hexdigest(), 'font_mapping_and_finf_unchanged': True, 'samples': raster_records, 'independent_codec_check': check, 'coverage': {'required_current_upper_bound': 3157, 'original_map': 7111, 'missing_from_selected_face': 0, 'scope': previous['coverage_scope'], 'unchanged_from': str(REPORT / '字体预览与覆盖_v1.json')}, 'preview_png': str(preview), 'patch_production_started': False, 'runtime_tested': False}
    save(REPORT / '字体浅色描边预览_v2.json', record)
    state = json.loads((REPORT / '当前阶段.json').read_text('utf-8'))
    state.update({'phase': 'awaiting_revised_B_outline_preview_approval', 'font_selected': 'B', 'font_weight': 'SemiBold', 'outline_requested': '参照原字体的浅色细描边', 'font_preview': str(preview), 'font_family_weight_approved': True, 'font_preview_approved': False, 'patch_production_started': False})
    save(REPORT / '当前阶段.json', state)
    progress(_ptp_config.value('text_data_c8aa189358'))
    print(json.dumps({'preview': str(preview), 'sample_file': str(native_file), 'independent_codec_check': check, 'status': 'awaiting_revised_preview_approval'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
