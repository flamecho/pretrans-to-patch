"""Produce ten-glyph, native-BC4 preview candidates only; never a game patch."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_7959bc26cb as _ptp_config
from dataclasses import asdict
from pathlib import Path
import hashlib
import json
import sys
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
from intake import REPORT, ROOT, progress, save
from native_font_sample import NativeFont
CHARS = '星空月夜心恋世界約束'
FONT_ROOT = Path(_ptp_config.value('input_a7d8b3b2da'))
LABEL_FONT = Path(_ptp_config.value('input_0acc9d86c9'))
PRESETS = [('A', 'Regular', 49), ('B', 'SemiBold', 48)]

def mask_hash(image):
    return hashlib.sha256(image.tobytes()).hexdigest()

def line(font):
    widths = [font.font.get_char_width(font.font.char_map[ord(char)]) for char in CHARS]
    result = Image.new('RGBA', (sum((w.char_width for w in widths)) + 10, font.tglp.cell_height), (255, 255, 255, 0))
    pen = 0
    for char, width in zip(CHARS, widths):
        mask = font.glyph(char).crop((0, 0, width.glyph_width, font.tglp.cell_height))
        glyph = Image.new('RGBA', mask.size, 'white')
        glyph.putalpha(mask)
        result.alpha_composite(glyph, (pen + width.left, 0))
        pen += width.char_width
    return result

def rasterize(path, size, native):
    scale = 4
    face = ImageFont.truetype(str(path), size * scale)
    masks = {}
    for char in CHARS:
        bounds = face.getbbox(char, anchor='ls')
        assert bounds[0] >= 0 and bounds[2] <= native.tglp.cell_width * scale
        assert bounds[1] + native.tglp.baseline * scale >= 0
        assert bounds[3] + native.tglp.baseline * scale < native.tglp.cell_height * scale
        image = Image.new('L', (native.tglp.cell_width * scale, native.tglp.cell_height * scale), 0)
        ImageDraw.Draw(image).text((0, native.tglp.baseline * scale), char, font=face, fill=255, anchor='ls')
        masks[char] = image.resize((native.tglp.cell_width, native.tglp.cell_height), Image.Resampling.LANCZOS)
    return masks

def main():
    assert len(CHARS) == 10
    output = ROOT / 'font_preview_v1'
    assert not output.exists(), 'Preview exists: inspect it rather than overwriting'
    output.mkdir()
    original_path = ROOT / 'original_font_members/main.bffnt'
    original = NativeFont(original_path.read_bytes())
    baseline = NativeFont((ROOT / 'baseline_font_members/main.bffnt').read_bytes())
    required = set((ROOT / 'font_required_current_upper_bound.txt').read_text('utf-8'))
    fonts = [('原版', original), ('当前补丁', baseline)]
    records = []
    for label, weight, size in PRESETS:
        path = FONT_ROOT / ('SourceHanSerifSC-' + weight + '.otf')
        face = TTFont(path)
        cmap = face.getBestCmap()
        missing = sorted((c for c in required if ord(c) not in cmap or cmap.get(ord(c)) == '.notdef'))
        mapping_missing = sorted((chr(cp) for cp in original.font.char_map if cp not in cmap))
        face.close()
        assert not missing, repr(missing)
        masks = rasterize(path, size, original)
        candidate_bytes = original.replace_samples(masks)
        candidate_path = output / ('preview_only_' + label + '_main.bffnt')
        candidate_path.write_bytes(candidate_bytes)
        readback = NativeFont(candidate_path.read_bytes())
        assert original.font.char_map == readback.font.char_map
        assert asdict(original.font.finf) == asdict(readback.font.finf)
        assert readback.texture.array_count == original.texture.array_count
        samples = []
        for char in CHARS:
            glyph = readback.glyph(char)
            width = readback.font.get_char_width(readback.font.char_map[ord(char)])
            assert width.char_width == original.font.get_char_width(original.font.char_map[ord(char)]).char_width
            assert glyph.getbbox() and glyph.getbbox()[3] < readback.tglp.cell_height
            glyph.save(output / (label + '_' + f'{ord(char):04X}' + '.png'))
            samples.append({'char': char, 'glyph_index': readback.font.char_map[ord(char)], 'input_mask_sha256': mask_hash(masks[char]), 'native_decoded_mask_sha256': mask_hash(glyph), 'decoded_ink_bbox': glyph.getbbox(), 'native_widths': asdict(width)})
        records.append({'label': label, 'font': str(path), 'weight': weight, 'raster_size': size, 'baseline': original.tglp.baseline, 'oversample': 4, 'extra_outline_or_synthetic_bold': False, 'native_sample_file': str(candidate_path), 'sha256': hashlib.sha256(candidate_bytes).hexdigest(), 'samples': samples, 'current_display_and_static_upper_bound_characters': len(required), 'required_missing': missing, 'full_original_map_missing_not_necessarily_visible': mapping_missing, 'font_style_only_preview': True})
        fonts.append((label, readback))
    lookup = dict(fonts)
    canvas = Image.new('RGB', (1320, 920), '#1d2a36')
    draw = ImageDraw.Draw(canvas)
    title = ImageFont.truetype(str(LABEL_FONT), 32)
    label_font = ImageFont.truetype(str(LABEL_FONT), 23)
    small = ImageFont.truetype(str(LABEL_FONT), 19)
    draw.text((30, 20), '誓愿院篇｜十字原字库对照', font=title, fill='#f2f6fa')
    draw.text((30, 72), '相同十字：星空月夜心恋世界約束\u3000｜\u3000原生 BC4 小样写入后回读，2 倍展示', font=small, fill='#bbccda')
    rows = [('原版', '原游戏日文字库', '全角步长 47'), ('A', 'A · 思源宋体 常规', '49 px 栅格 / 步长 47'), ('B', 'B · 思源宋体 稍粗', '48 px 栅格 / 步长 47'), ('当前补丁', '现补丁 · 霞鹜文楷', '全角步长 51（供参考）')]
    for row, (key, label, detail) in enumerate(rows):
        top = 125 + row * 175
        draw.rounded_rectangle((20, top, 1300, top + 162), radius=10, fill='#263746')
        draw.text((35, top + 25), label, font=label_font, fill='#f5f7fa')
        draw.text((35, top + 65), detail, font=small, fill='#b3c6d6')
        native = line(lookup[key])
        enlarged = native.resize((native.width * 2, native.height * 2), Image.Resampling.NEAREST)
        canvas.paste(enlarged, (265, top + 18), enlarged)
        native.save(output / (key + '_native_pixels.png'))
    draw.text((30, 842), '保留原版字格、行距与全角步长；仅制作十字小样，尚未制作正式补丁。', font=small, fill='#cedbe5')
    draw.text((30, 876), '这是 CPU 字库回读对照，非游戏截图；游戏中的字号缩放和描边仍按原生调用核对。', font=small, fill='#a3b8c9')
    preview = output / '十字字库对比.png'
    canvas.save(preview)
    durable = REPORT / '十字字库对比_v1.png'
    durable.write_bytes(preview.read_bytes())
    record = {'preview_only': True, 'sample_text': CHARS, 'sample_characters': len(CHARS), 'original_font_sha256': hashlib.sha256(original.data).hexdigest(), 'original_cell': [original.tglp.cell_width, original.tglp.cell_height], 'original_finf': asdict(original.font.finf), 'original_tglp_baseline': original.tglp.baseline, 'all_english_font_faces_not_replaced': True, 'coverage_scope': 'conservative union of current selected-script display fields and current static-table candidates; scene/native-executable surfaces and future supplements require further coverage checks', 'candidates': records, 'preview_png': str(durable), 'preview_approved': False, 'patch_production_started': False, 'runtime_tested': False}
    save(REPORT / '字体预览与覆盖_v1.json', record)
    progress('十字字库预览已完成：原字库/思源宋体常规A/稍粗B/现文楷对照，候选均写入原生BC4小样再回读；当前3157字符保守集合无缺字。等待字体确认前不制作正式补丁。')
    state = json.loads((REPORT / '当前阶段.json').read_text('utf-8'))
    state.update({'phase': 'awaiting_font_preview_approval', 'font_preview': str(durable), 'font_preview_approved': False, 'patch_production_started': False})
    save(REPORT / '当前阶段.json', state)
    print(json.dumps({'preview': str(durable), 'candidates': [{'label': r['label'], 'weight': r['weight'], 'size': r['raster_size'], 'missing_needed': len(r['required_missing']), 'missing_full_original_map': len(r['full_original_map_missing_not_necessarily_visible'])} for r in records]}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
