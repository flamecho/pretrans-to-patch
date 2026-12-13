"""Write only small native-atlas font samples, reopen them, and render comparisons.

No script is compiled and no LayeredFS/IPS/release package is produced here.
"""
import _ptp_source_config_06afedc74d as _ptp_config
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import statistics
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont, ImageChops
from inspect_original_fonts import NativeGlyphMap, glyph_box, SAMPLE
WORK = Path(__file__).resolve().parent
FONTS = Path(_ptp_config.value('input_59e90e9900'))
OUT = WORK / 'previews/v3'
PUNCTUATION = 'あいう、。！？「」―'

def digest(data):
    return hashlib.sha256(data).hexdigest()

def font_name(tt, name_id):
    for record in tt['name'].names:
        if record.nameID == name_id:
            try:
                return record.toUnicode()
            except Exception:
                pass
    return None

def mask_for(font, char, cell, baseline):
    advance = font.getlength(char)
    origin = (cell - advance) / 2
    margin = cell
    image = Image.new('L', (cell * 3, cell * 3))
    ImageDraw.Draw(image).text((origin + margin, baseline + margin), char, font=font, fill=255, anchor='ls', stroke_width=0)
    bounds = image.getbbox()
    assert bounds and bounds[0] >= margin and (bounds[1] >= margin) and (bounds[2] <= margin + cell) and (bounds[3] <= margin + cell), (char, bounds, cell)
    return image.crop((margin, margin, margin + cell, margin + cell))

def fit(font_path, original_tiles, cell):
    original_boxes = [tile.getchannel('A').getbbox() for tile in original_tiles]
    best = None
    for size in range(round(cell * 0.86), round(cell * 1.1) + 1):
        font = ImageFont.truetype(str(font_path), size)
        boxes = [font.getbbox(char, anchor='ls') for char in SAMPLE]
        minimum_baseline = max((-box[1] for box in boxes))
        maximum_baseline = min((cell - box[3] for box in boxes))
        for baseline in range(minimum_baseline, maximum_baseline + 1):
            try:
                tiles = [mask_for(font, char, cell, baseline) for char in SAMPLE]
                for char in PUNCTUATION:
                    mask_for(font, char, cell, baseline)
            except AssertionError:
                continue
            score = 0.0
            for before, candidate in zip(original_boxes, tiles):
                box = candidate.getbbox()
                score += abs(box[3] - box[1] - (before[3] - before[1]))
                score += abs(box[2] - box[0] - (before[2] - before[0])) * 0.3
                score += abs(box[3] - before[3]) * 0.45
                score += abs(box[1] - before[1]) * 0.2
            key = (score, abs(size - cell), size, baseline)
            if best is None or key < best[0]:
                best = (key, size, baseline)
    assert best is not None
    return (best[1], best[2], best[0][0])

def row(tiles, cell):
    image = Image.new('RGBA', (cell * len(tiles), cell))
    for i, tile in enumerate(tiles):
        image.paste(tile, (i * cell, 0))
    return image

def composite(canvas, image, x, y, scale=1):
    if scale != 1:
        image = image.resize((image.width * scale, image.height * scale), Image.Resampling.NEAREST)
    canvas.paste(image, (x, y), image.getchannel('A'))

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    mapping = NativeGlyphMap((WORK / 'main.flat').read_bytes())
    aligned = [json.loads(line) for line in (WORK / 'aligned_rows.jsonl').open(encoding='utf-8')]
    required = {char for item in aligned for char in item['translation'] if char.isprintable() and (not char.isspace())}
    assert len(SAMPLE) == 10
    label_path = _ptp_config.value('input_c036903bc6')
    labels = [ImageFont.truetype(label_path, size) for size in (31, 22, 20)]
    result = {'approval_status': 'WAITING_USER', 'sample': SAMPLE, 'ten_characters': 10, 'punctuation_sample': PUNCTUATION, 'required_translation_characters': len(required), 'runtime_tested': False, 'game_scripts_modified': False, 'patch_produced': False, 'faces': []}
    punctuation_canvas = Image.new('RGB', (1450, 550), '#172537')
    pd = ImageDraw.Draw(punctuation_canvas)
    pd.text((30, 15), '标点与共同基线附核（原生字格，不逐字居中）', font=labels[0], fill='#ffffff')
    for index, (name, cell, filename, family, title) in enumerate([('FONTMARU', 60, 'ChillRoundFRegular.otf', '寒蝉全圆体 Regular', '圆体／圆角无衬线'), ('FONTMIN', 48, 'SourceHanSerifSC-Bold.otf', '思源宋体简体 Bold', '明朝体／宋体')]):
        path = FONTS / filename
        with TTFont(path) as tt:
            cmap = tt.getBestCmap()
            missing = sorted(required - {chr(c) for c in cmap})
            assert not missing, (family, missing[:20])
            name_record = {'family': font_name(tt, 1), 'style': font_name(tt, 2), 'version': font_name(tt, 5), 'weight': tt['OS/2'].usWeightClass}
        original = Image.open(WORK / f'{name}.bin').convert('RGBA')
        original_tiles = [original.crop(glyph_box(mapping.glyph(int.from_bytes(char.encode('cp932'), 'big')), cell)) for char in SAMPLE]
        size, baseline, fit_score = fit(path, original_tiles, cell)
        font = ImageFont.truetype(str(path), size)
        atlas = original.copy()
        native_records, changed_indices = ([], [])
        preview_chars = SAMPLE + PUNCTUATION
        for char in preview_chars:
            glyph_id = mapping.glyph(int.from_bytes(char.encode('cp932'), 'big'))
            mask = mask_for(font, char, cell, baseline)
            tile = Image.new('RGBA', (cell, cell), (255, 255, 255, 0))
            tile.putalpha(mask)
            atlas.paste(tile, glyph_box(glyph_id, cell))
            native_records.append({'character': char, 'index': glyph_id, 'rgba_sha256': digest(tile.tobytes()), 'alpha_bbox': mask.getbbox()})
            changed_indices.append(glyph_id)
        target = OUT / f'{name}_sample_only_native_atlas.png'
        assert not target.exists()
        atlas.save(target, format='PNG', compress_level=6)
        reopened = Image.open(target).convert('RGBA')
        assert reopened.size == original.size
        for record in native_records:
            tile = reopened.crop(glyph_box(record['index'], cell))
            assert digest(tile.tobytes()) == record['rgba_sha256']
        reversed_atlas = reopened.copy()
        for glyph_id in changed_indices:
            box = glyph_box(glyph_id, cell)
            reversed_atlas.paste(original.crop(box), box)
        assert reversed_atlas.tobytes() == original.tobytes()
        proposed = [reopened.crop(glyph_box(record['index'], cell)) for record in native_records[:10]]
        canvas = Image.new('RGB', (1450, 675), '#172537')
        draw = ImageDraw.Draw(canvas)
        draw.text((30, 18), f'{name} 原版{title} → {family}', font=labels[0], fill='#ffffff')
        weight_label = 'Regular 常规' if name == 'FONTMARU' else 'Bold 粗体'
        draw.text((30, 65), f'同样十字：{SAMPLE}   |   字格 {cell}×{cell}px 保留   |   {weight_label}，无额外加粗／烘焙描边', font=labels[2], fill='#a5d8f3')
        draw.text((30, 122), '原版字库 · 1×', font=labels[1], fill='#d0d9e5')
        draw.text((30, 205), '拟用中文 · 1×', font=labels[1], fill='#91dfc4')
        original_row, candidate_row = (row(original_tiles, cell), row(proposed, cell))
        composite(canvas, original_row, 255, 105)
        composite(canvas, candidate_row, 255, 188)
        draw.text((30, 280), '以下为同一字库像素的 2× 最近邻放大，未改变笔画或纵横比例', font=labels[2], fill='#9cabc0')
        draw.text((30, 365), '原版 · 2×', font=labels[1], fill='#d0d9e5')
        draw.text((30, 510), '拟用 · 2×', font=labels[1], fill='#91dfc4')
        composite(canvas, original_row, 170, 330, 2)
        composite(canvas, candidate_row, 170, 475, 2)
        draw.text((30, 630), f'静态原生PNG字库预览，非实机截图。栅格字号 {size}px；共同基线 y={baseline}；原字形索引与字格不变。', font=labels[2], fill='#9cabc0')
        preview = OUT / f'{name}_原版与中文十字对比.png'
        canvas.save(preview)
        py = 80 + index * 225
        pd.text((30, py), name + ' 原版', font=labels[1], fill='#c9d4e4')
        pd.text((30, py + 95), '拟用中文', font=labels[1], fill='#91dfc4')
        before_punct = [original.crop(glyph_box(mapping.glyph(int.from_bytes(c.encode('cp932'), 'big')), cell)) for c in PUNCTUATION]
        after_punct = [reopened.crop(glyph_box(record['index'], cell)) for record in native_records[10:]]
        composite(punctuation_canvas, row(before_punct, cell), 250, py - 10)
        composite(punctuation_canvas, row(after_punct, cell), 250, py + 85)
        result['faces'].append({'native_face': name, 'cell': cell, 'original_atlas_size': original.size, 'replacement_family': family, 'font_path': str(path), 'font_sha256': digest(path.read_bytes()), 'font_metadata': name_record, 'raster_size': size, 'common_baseline_y': baseline, 'fit_score': fit_score, 'synthetic_emboldening': 0, 'baked_outline': 0, 'native_runtime_outline_unchanged': True, 'sample_atlas': str(target), 'sample_atlas_sha256': digest(target.read_bytes()), 'native_records': native_records, 'ten_char_preview': str(preview), 'missing_required_characters': missing, 'glyph_advance_and_line_pitch': 'not modified; exact runtime width/scale to be traced before wrap production'})
    punctuation_canvas.save(OUT / '两字体_标点与共同基线附核.png')
    (OUT / 'font_approval_plan.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': result['approval_status'], 'required_characters': len(required), 'faces': [{k: f[k] for k in ['native_face', 'replacement_family', 'raster_size', 'common_baseline_y', 'missing_required_characters', 'ten_char_preview']} for f in result['faces']]}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
