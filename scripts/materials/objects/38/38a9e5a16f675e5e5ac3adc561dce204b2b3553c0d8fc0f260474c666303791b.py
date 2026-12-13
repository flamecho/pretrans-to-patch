"""Increase the selected B edge one supersampled step; preserve previous previews."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_7959bc26cb as _ptp_config
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
import hashlib
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from build_font_outline_preview import independently_check, outlined_masks
from build_font_preview import CHARS, FONT_ROOT, LABEL_FONT, line, mask_hash, rasterize
from intake import REPORT, ROOT, progress, save
from native_font_sample import NativeFont

def main():
    output = ROOT / 'font_preview_v3_B_thicker_light_edge'
    preview = REPORT / '十字字库对比_v3_B描边加粗.png'
    record_path = REPORT / '字体浅色描边预览_v3.json'
    assert not any((path.exists() for path in (output, preview, record_path)))
    prior = json.loads((REPORT / '字体浅色描边预览_v2.json').read_text('utf-8'))
    original = NativeFont((ROOT / 'original_font_members/main.bffnt').read_bytes())
    old = NativeFont(Path(prior['native_sample_file']).read_bytes())
    assert hashlib.sha256(old.data).hexdigest() == prior['native_sample_sha256']
    fills = rasterize(FONT_ROOT / 'SourceHanSerifSC-SemiBold.otf', 48, original)
    for sample in prior['samples']:
        assert mask_hash(fills[sample['char']]) == sample['fill_input_sha256']
    radius = 1.25
    masks, samples = outlined_masks(original, fills, radius_native_pixels=radius)
    data = original.replace_samples(masks)
    readback = NativeFont(data)
    assert readback.font.char_map == original.font.char_map
    assert asdict(readback.font.finf) == asdict(original.font.finf)
    assert len(data) == len(original.data)
    checks = independently_check(readback, CHARS)
    output.mkdir()
    native_file = output / 'preview_only_B_thicker_light_edge_main.bffnt'
    native_file.write_bytes(data)
    readback = NativeFont(native_file.read_bytes())
    for sample in samples:
        char = sample['char']
        index = original.font.char_map[ord(char)]
        width = readback.font.get_char_width(index)
        old_width = old.font.get_char_width(index)
        assert (width.left, width.char_width) == (old_width.left, old_width.char_width)
        image = readback.glyph(char)
        a, b = (np.asarray(image).astype(int), np.asarray(old.glyph(char)).astype(int))
        assert int(np.abs(a - b).sum()) > 0
        assert int(a.sum()) > int(b.sum())
        image.save(output / f'B_thicker_edge_{ord(char):04X}.png')
        sample.update({'glyph_index': index, 'native_decoded_sha256': mask_hash(image), 'native_ink_bbox': list(image.getbbox()), 'native_widths': asdict(width), 'decoded_difference_from_v2': {'changed_pixels': int(np.count_nonzero(a != b)), 'coverage_sum_increase': int(a.sum() - b.sum())}})
    canvas = Image.new('RGB', (1320, 932), '#1d2a36')
    draw = ImageDraw.Draw(canvas)
    title = ImageFont.truetype(str(LABEL_FONT), 32)
    label = ImageFont.truetype(str(LABEL_FONT), 23)
    small = ImageFont.truetype(str(LABEL_FONT), 19)
    draw.text((30, 20), '誓愿院篇｜B 浅色描边加粗 · 十字字库对照', font=title, fill='#f2f6fa')
    draw.text((30, 72), '相同十字：星空月夜心恋世界約束\u3000｜\u3000实际字库保存后回读，以下为 2 倍展示', font=small, fill='#bbccda')
    rows = [(original, '原游戏日文字库', '原字形与原外缘'), (old, 'B · 上版浅色描边', '描边半径 1.00 px'), (readback, 'B · 新版描边加粗', '描边半径 1.25 px / 加粗 25%')]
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
    for x, font, name in [(35, old, '上版 1.00 px'), (695, readback, '新版 1.25 px')]:
        draw.rounded_rectangle((x - 10, 704, x + 590, 812), radius=8, fill='#263746')
        draw.text((x, 709), name, font=small, fill='#bbccda')
        strip = line(font)
        canvas.paste(strip, (x + 15, 744), strip)
    draw.text((30, 837), '只加宽浅色外缘；B 的实心笔画、48 px 栅格、基线及步长均保留。', font=small, fill='#cedbe5')
    draw.text((30, 870), 'CPU 字库覆盖遮罩预览，非游戏截图；最终颜色及缩放仍由原生渲染器决定。', font=small, fill='#a3b8c9')
    draw.text((30, 900), '仅制作十字预览小样，修订效果待确认。', font=small, fill='#a3b8c9')
    canvas.save(preview)
    record = {'preview_only': True, 'sample_text': CHARS, 'sample_characters': len(CHARS), 'user_selected_family_and_weight': 'B / Source Han Serif SC SemiBold', 'user_requested_revision': '描边加粗一点', 'revised_preview_approved': False, 'raster_size': 48, 'oversample': 4, 'baseline': original.tglp.baseline, 'original_cell': [original.tglp.cell_width, original.tglp.cell_height], 'fill_masks_identical_to_v1_B_and_v2': True, 'outline': {**prior['outline'], 'radius_native_pixels': radius, 'previous_radius_native_pixels': 1.0, 'radius_increase_percent': 25, 'cell_fit': '1.25px stroke fits the unchanged sample cells. 1.5px would extend 束 0.25px past the left boundary; no shift or clipping was used.'}, 'native_sample_file': str(native_file), 'native_sample_sha256': hashlib.sha256(data).hexdigest(), 'font_mapping_and_finf_unchanged': True, 'left_bearing_and_advance_unchanged': True, 'samples': samples, 'independent_codec_check': checks, 'coverage': prior['coverage'], 'preview_png': str(preview), 'patch_production_started': False, 'runtime_tested': False}
    save(record_path, record)
    state = json.loads((REPORT / '当前阶段.json').read_text('utf-8'))
    state.update({'updated_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'), 'phase': 'awaiting_revised_B_thicker_outline_preview_approval', 'outline_requested': '浅色描边在v2基础上再加粗一点', 'outline_radius_native_pixels': radius, 'font_preview': str(preview), 'font_preview_approved': False, 'patch_production_started': False})
    save(REPORT / '当前阶段.json', state)
    progress(_ptp_config.value('text_data_9a515993b5'))
    print(json.dumps({'preview': str(preview), 'sample_count': len(samples), 'radius_native_pixels': radius, 'independent_check': checks, 'status': state['phase']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
