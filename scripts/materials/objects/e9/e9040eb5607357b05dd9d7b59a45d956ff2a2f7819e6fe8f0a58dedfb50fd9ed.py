"""Create a bounded, native-PNG font proposal; never build a game patch.

The proposal replaces Han glyphs and consciously retains the title's original
non-Han forms. Two non-CP932 punctuation characters use documented native visual
aliases, without changing either character in the translated text.
"""
import _ptp_source_config_a1a52ea8d4 as _ptp_config
import hashlib
import json
from pathlib import Path
from fontTools.ttLib import TTFont
from PIL import Image, ImageChops, ImageDraw, ImageFont
from inspect_original_fonts import NativeGlyphMap, SAMPLE, glyph_box
WORK = Path(__file__).resolve().parent
FONTS = Path(_ptp_config.value('input_dec07244e6'))
OUT = WORK / 'previews' / 'v4'
PUNCTUATION = 'あいう、。！？「」―，ｙ'
ALIASES = {'·': '・', '—': '―'}

def digest(data):
    return hashlib.sha256(data).hexdigest()

def is_han(char):
    code = ord(char)
    return 13312 <= code <= 40959 or 63744 <= code <= 64255 or 131072 <= code <= 205743

def original_index(mapping, char):
    encoded = char.encode('cp932')
    index = mapping.glyph(int.from_bytes(encoded, 'big'))
    assert index is not None, repr(char)
    return index

def font_name(tt, name_id):
    records = [r for r in tt['name'].names if r.nameID == name_id]
    records.sort(key=lambda r: (r.langID != 2052, r.langID != 1033))
    for record in records:
        try:
            return record.toUnicode()
        except UnicodeError:
            continue
    return None

def unbounded_mask(font, char, cell):
    """Raster on a large canvas, preserving advance-based horizontal bearing."""
    image = Image.new('L', (cell * 3, cell * 3))
    x = cell + (cell - font.getlength(char)) / 2
    ImageDraw.Draw(image).text((x, cell), char, font=font, fill=255, anchor='ls', stroke_width=0)
    bbox = image.getbbox()
    assert bbox is not None, repr(char)
    assert bbox[0] > 0 and bbox[1] > 0
    assert bbox[2] < image.width and bbox[3] < image.height
    relative = tuple((value - cell for value in bbox))
    return (image, relative)

def raster(font, char, cell, baseline):
    image, bounds = unbounded_mask(font, char, cell)
    box = (bounds[0], bounds[1] + baseline, bounds[2], bounds[3] + baseline)
    assert 0 <= box[0] < box[2] <= cell, (char, box)
    assert 0 <= box[1] < box[3] <= cell, (char, box)
    tile = image.crop((cell, cell - baseline, cell * 2, cell * 2 - baseline))
    assert tile.getbbox() == box
    return tile

def fit_han(path, original_tiles, cell, required_han):
    """Score the ten reference glyphs only after full required-Han fit succeeds."""
    reference = [tile.getchannel('A').getbbox() for tile in original_tiles]
    best = None
    trials = []
    required_han = sorted(required_han | set(SAMPLE))
    for size in range(round(cell * 0.86), round(cell * 1.1) + 1):
        font = ImageFont.truetype(str(path), size)
        boxes = {c: unbounded_mask(font, c, cell)[1] for c in required_han}
        horizontal = [{'character': c, 'bounds': b} for c, b in boxes.items() if b[0] < 0 or b[2] > cell]
        low = max((-b[1] for b in boxes.values()))
        high = min((cell - b[3] for b in boxes.values()))
        trial = {'size': size, 'baseline_range': [low, high], 'horizontal_failures': horizontal, 'han_characters_checked': len(boxes)}
        trials.append(trial)
        if horizontal or low > high:
            continue
        for baseline in range(low, high + 1):
            score = 0.0
            for char, before in zip(SAMPLE, reference):
                b = boxes[char]
                after = (b[0], b[1] + baseline, b[2], b[3] + baseline)
                score += abs(after[3] - after[1] - (before[3] - before[1]))
                score += abs(after[2] - after[0] - (before[2] - before[0])) * 0.3
                score += abs(after[3] - before[3]) * 0.45
                score += abs(after[1] - before[1]) * 0.2
            key = (score, abs(size - cell), size, baseline)
            if best is None or key < best[0]:
                best = (key, size, baseline)
    assert best is not None
    return (best[1], best[2], best[0][0], trials)

def row(tiles, cell):
    image = Image.new('RGBA', (cell * len(tiles), cell))
    for index, tile in enumerate(tiles):
        image.paste(tile, (index * cell, 0))
    return image

def composite(canvas, image, x, y, scale=1):
    if scale != 1:
        image = image.resize((image.width * scale, image.height * scale), Image.Resampling.NEAREST)
    canvas.paste(image, (x, y), image.getchannel('A'))

def main():
    assert not OUT.exists(), 'Use a new immutable revision directory.'
    mapping = NativeGlyphMap((WORK / 'main.flat').read_bytes())
    with (WORK / 'aligned_rows.jsonl').open(encoding='utf-8') as stream:
        rows = [json.loads(line) for line in stream]
    required = {c for r in rows for c in r['translation'] if c.isprintable() and (not c.isspace())}
    han = {c for c in required if is_han(c)}
    native_symbols = required - han - ALIASES.keys()
    for char in native_symbols | set(PUNCTUATION) | set(ALIASES.values()):
        original_index(mapping, char)
    OUT.mkdir(parents=True)
    label_path = _ptp_config.value('input_69126fe7d8')
    title_font, label_font, small_font = [ImageFont.truetype(label_path, s) for s in (31, 22, 20)]
    proposal = {'approval_status': 'WAITING_USER', 'revision': 4, 'sample': SAMPLE, 'ten_characters': len(SAMPLE), 'punctuation_sample': PUNCTUATION, 'required_translation_characters': len(required), 'required_han_characters': len(han), 'required_native_non_han_characters': len(native_symbols), 'native_non_han_characters': ''.join(sorted(native_symbols)), 'replacement_policy': 'Han use selected Chinese family; non-Han retain verified original native glyphs. This complete policy requires user approval.', 'visual_aliases': ALIASES, 'visual_aliases_do_not_rewrite_translation': True, 'all_required_raster_preflight_scope': 'Current matched story corpus only; newly translated UI/name fields require another check before production.', 'runtime_tested': False, 'game_scripts_modified': False, 'patch_produced': False, 'faces': []}
    annex = Image.new('RGB', (1450, 680), '#172537')
    ad = ImageDraw.Draw(annex)
    ad.text((30, 15), '拟用方案：汉字换字体；假名、标点和拉丁字符保留原版', font=title_font, fill='white')
    ad.text((30, 63), '以下直接回读同一原生图集。逗号、全角 ｙ 等保持原版字形与位置，不逐字移动。', font=small_font, fill='#a5d8f3')
    for n, (name, cell, filename, family, style) in enumerate([('FONTMARU', 60, 'ChillRoundFRegular.otf', '寒蝉全圆体 Regular', '圆体／圆角无衬线'), ('FONTMIN', 48, 'SourceHanSerifSC-Bold.otf', '思源宋体简体 Bold', '明朝体／宋体')]):
        path = FONTS / filename
        with TTFont(path) as tt:
            cmap = tt.getBestCmap()
            missing = sorted((c for c in required if ord(c) not in cmap))
            assert not missing, (family, missing)
            metadata = {'family': font_name(tt, 1), 'style': font_name(tt, 2), 'version': font_name(tt, 5), 'weight': tt['OS/2'].usWeightClass}
        original = Image.open(WORK / f'{name}.bin').convert('RGBA')
        assert original.size == (cell * 112, cell * 64)
        originals = [original.crop(glyph_box(original_index(mapping, c), cell)) for c in SAMPLE]
        size, baseline, score, trials = fit_han(path, originals, cell, han)
        font = ImageFont.truetype(str(path), size)
        preflight = []
        for char in sorted(han | set(SAMPLE)):
            mask = raster(font, char, cell, baseline)
            preflight.append({'character': char, 'alpha_bbox': mask.getbbox(), 'alpha_sha256': digest(mask.tobytes())})
        atlas = original.copy()
        records = []
        for char in SAMPLE:
            index = original_index(mapping, char)
            mask = raster(font, char, cell, baseline)
            tile = Image.new('RGBA', (cell, cell), (255, 255, 255, 0))
            tile.putalpha(mask)
            atlas.paste(tile, glyph_box(index, cell))
            records.append({'character': char, 'index': index, 'rgba_sha256': digest(tile.tobytes()), 'alpha_bbox': mask.getbbox()})
        target = OUT / f'{name}_sample_only_native_atlas.png'
        atlas.save(target, format='PNG', compress_level=6)
        reopened = Image.open(target).convert('RGBA')
        assert reopened.size == original.size
        for record in records:
            tile = reopened.crop(glyph_box(record['index'], cell))
            assert digest(tile.tobytes()) == record['rgba_sha256']
        inverse = reopened.copy()
        for record in records:
            box = glyph_box(record['index'], cell)
            inverse.paste(original.crop(box), box)
        assert inverse.tobytes() == original.tobytes()
        for char in native_symbols | set(PUNCTUATION) | set(ALIASES.values()):
            box = glyph_box(original_index(mapping, char), cell)
            assert original.crop(box).tobytes() == reopened.crop(box).tobytes()
        proposed = [reopened.crop(glyph_box(r['index'], cell)) for r in records]
        canvas = Image.new('RGB', (1450, 720), '#172537')
        draw = ImageDraw.Draw(canvas)
        draw.text((30, 18), f'{name} 原版{style} → {family}', font=title_font, fill='white')
        draw.text((30, 65), f'相同十字：{SAMPLE}  |  保留原生 {cell}×{cell}px 字格，无额外加粗／烘焙描边', font=small_font, fill='#a5d8f3')
        draw.text((30, 122), '原版字库 · 1×', font=label_font, fill='#d0d9e5')
        draw.text((30, 205), '拟用中文 · 1×', font=label_font, fill='#91dfc4')
        before, after = (row(originals, cell), row(proposed, cell))
        composite(canvas, before, 255, 105)
        composite(canvas, after, 255, 188)
        draw.text((30, 280), '同一已写入PNG字库像素的 2× 最近邻放大；不改变字形纵横比例', font=small_font, fill='#9cabc0')
        draw.text((30, 365), '原版 · 2×', font=label_font, fill='#d0d9e5')
        draw.text((30, 510), '拟用 · 2×', font=label_font, fill='#91dfc4')
        composite(canvas, before, 170, 330, 2)
        composite(canvas, after, 170, 475, 2)
        draw.text((30, 625), f'汉字栅格 {size}px，共同基线 y={baseline}；现有译文 {len(han):,} 个汉字逐字墨迹边界检查通过。', font=small_font, fill='#a5d8f3')
        draw.text((30, 658), '假名／标点／拉丁字符采用原版字形，见附图。静态字库预览，非实机截图。', font=small_font, fill='#9cabc0')
        preview = OUT / f'{name}_原版与中文十字对比.png'
        canvas.save(preview)
        y = 125 + n * 225
        ad.text((30, y), name + ' 原版', font=label_font, fill='#c9d4e4')
        ad.text((30, y + 90), '拟用（保留）', font=label_font, fill='#91dfc4')
        punct = [original.crop(glyph_box(original_index(mapping, c), cell)) for c in PUNCTUATION]
        retained = [reopened.crop(glyph_box(original_index(mapping, c), cell)) for c in PUNCTUATION]
        composite(annex, row(punct, cell), 250, y - 10)
        composite(annex, row(retained, cell), 250, y + 80)
        native_aliases = []
        for text_char, native_char in ALIASES.items():
            index = original_index(mapping, native_char)
            tile = original.crop(glyph_box(index, cell))
            native_aliases.append({'translation_character': text_char, 'native_appearance_source': native_char, 'source_glyph_index': index, 'source_rgba_sha256': digest(tile.tobytes())})
        proposal['faces'].append({'native_face': name, 'cell': cell, 'original_atlas_size': original.size, 'replacement_family': family, 'font_path': str(path), 'font_sha256': digest(path.read_bytes()), 'font_metadata': metadata, 'raster_size': size, 'common_baseline_y': baseline, 'fit_score': score, 'synthetic_emboldening': 0, 'baked_outline': 0, 'native_runtime_outline_unchanged': True, 'sample_atlas': str(target), 'sample_atlas_sha256': digest(target.read_bytes()), 'native_records': records, 'ten_char_preview': str(preview), 'missing_required_characters': missing, 'retained_non_han_pixels_equal_original': True, 'visual_alias_sources': native_aliases, 'han_raster_preflight_count': len(preflight), 'han_raster_preflight': preflight, 'size_fit_trials': trials, 'glyph_advance_and_line_pitch': 'not modified; actual runtime scale, halfwidth path and widths pending consumer analysis before production'})
        print(name, family, 'size', size, 'baseline', baseline, 'Han preflight', len(preflight), flush=True)
    ad.text((30, 590), '译文中的 · 和 — 保持原字符；拟分别借用原版 ・ 和 ― 的字形外观。', font=label_font, fill='#a5d8f3')
    ad.text((30, 630), '这两项映射仅为待确认的字形方案；尚未写入完整字库或游戏文本。', font=small_font, fill='#9cabc0')
    annex.save(OUT / '两字体_标点与共同基线附核.png')
    (OUT / 'font_approval_plan.json').write_text(json.dumps(proposal, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': proposal['approval_status'], 'out': str(OUT), 'required': len(required), 'han': len(han), 'retained_non_han': len(native_symbols), 'visual_aliases': ALIASES, 'patch_produced': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
