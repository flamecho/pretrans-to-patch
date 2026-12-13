from __future__ import annotations
import _ptp_source_config_c2377310ae as _ptp_config
import hashlib, json, sys
from pathlib import Path
sys.path.insert(0, _ptp_config.value('input_7525bd569a'))
import UnityPy
from PIL import Image, ImageDraw, ImageFont
ROOT = Path(_ptp_config.value('input_5f522e1d93'))
ASSET = ROOT / 'extract' / 'cache' / 'psarc' / 'Media' / 'resources.assets'
RESS = ROOT / 'extract' / 'cache' / 'psarc' / 'Media' / 'resources.assets.resS'
FONT_DIR = ROOT / 'candidates' / 'resource-han-rounded' / 'all_weights'
OUT_DIR = ROOT / 'preview'
SAMPLE = '東京山手恋愛，。？！'
WEIGHTS = ['Light', 'Regular', 'Medium', 'Bold']

def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()

def main() -> None:
    env = UnityPy.load(str(ASSET))
    font_object = next((obj for obj in env.objects if obj.type.name == 'Font'))
    original = font_object.read()
    alpha = font_object.assets_file.objects[original.m_Texture.path_id].read().image.getchannel('A')
    glyphs = {glyph.index: glyph for glyph in original.m_CharacterRects}
    if len(SAMPLE) != 10 or any((ord(char) not in glyphs for char in SAMPLE)):
        raise RuntimeError('The ten-character sample is not complete in the native font.')
    fonts = {weight: ImageFont.truetype(str(FONT_DIR / f'ResourceHanRoundedCN-{weight}.ttf'), 22) for weight in WEIGHTS}
    regular_label = ImageFont.truetype(str(FONT_DIR / 'ResourceHanRoundedCN-Regular.ttf'), 20)
    bold_label = ImageFont.truetype(str(FONT_DIR / 'ResourceHanRoundedCN-Bold.ttf'), 23)
    english = ImageFont.load_default(size=16)
    scale, cell = (4, 24)
    row_height, left, column_width = (150, 232, 106)
    width = left + column_width * len(SAMPLE) + 20
    height = 130 + row_height * (1 + len(WEIGHTS)) + 20
    canvas = Image.new('RGB', (width, height), (20, 23, 29))
    draw = ImageDraw.Draw(canvas)
    draw.text((20, 12), 'FAN DISC 字库实字对照预览（十字）', font=bold_label, fill=(244, 245, 247))
    draw.text((20, 49), f'原字体：{original.m_Name} / {original.m_FontSize:.0f}px / 本作 Font 对象 {font_object.path_id} / 24×24px 字格', font=regular_label, fill=(187, 195, 207))
    draw.text((20, 76), '候选：Resource Han Rounded CN；TTF 按 22px 栅格化，基线按原字库对齐；放大仅用于查看。', font=regular_label, fill=(187, 195, 207))
    row_labels = ['Original atlas', 'CN Light', 'CN Regular', 'CN Medium', 'CN Bold']
    label_colors = [(91, 196, 170), (130, 180, 255), (130, 180, 255), (130, 180, 255), (255, 196, 106)]
    y_start = 120
    for row, label in enumerate(row_labels):
        row_y = y_start + row * row_height
        draw.text((20, row_y + 45), label, font=english, fill=label_colors[row])
        for column, char in enumerate(SAMPLE):
            x = left + column * column_width
            if row == 0:
                draw.text((x + 8, row_y + 3), f'U+{ord(char):04X}', font=ImageFont.load_default(size=13), fill=(190, 195, 205))
                draw.text((x + 8, row_y + 21), char, font=regular_label, fill=(235, 235, 240))
            mask = Image.new('L', (cell, cell), 0)
            if row == 0:
                glyph = glyphs[ord(char)]
                uv = glyph.uv
                x0 = round(uv.x * alpha.width)
                x1 = round((uv.x + uv.width) * alpha.width)
                y0 = round((1 - uv.y) * alpha.height)
                y1 = round((1 - (uv.y + uv.height)) * alpha.height)
                crop = alpha.crop((x0, min(y0, y1), x1, max(y0, y1)))
                crop = crop.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                target_size = (max(1, round(abs(glyph.vert.width))), max(1, round(abs(glyph.vert.height))))
                if crop.size != target_size:
                    crop = crop.resize(target_size, Image.Resampling.BILINEAR)
                px = round((cell - original.m_FontSize) / 2 + glyph.vert.x)
                py = round(20 - glyph.vert.y)
                mask.paste(crop, (px, py))
            else:
                weight = WEIGHTS[row - 1]
                ImageDraw.Draw(mask).text((1, 20), char, font=fonts[weight], fill=255, anchor='ls')
            back = Image.new('RGB', (cell, cell), (52, 56, 64))
            white = Image.new('RGB', (cell, cell), (245, 246, 248))
            tile = Image.composite(white, back, mask).resize((cell * scale, cell * scale), Image.Resampling.NEAREST)
            tile_x, tile_y = (x, row_y + 52)
            canvas.paste(tile, (tile_x, tile_y))
            draw.rectangle((tile_x, tile_y, tile_x + cell * scale - 1, tile_y + cell * scale - 1), outline=(88, 94, 105), width=1)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    preview = OUT_DIR / 'FAN_DISC_10glyph_font_comparison.png'
    canvas.save(preview)
    manifest = {'title': 'TOKYO ヤマノテ BOYS for V FAN DISC', 'content_id': 'JP0185-PCSG01049_00-REGPSV0006N00001', 'preview_only': True, 'original_font': {'object_path_id': font_object.path_id, 'name': original.m_Name, 'names': original.m_FontNames, 'nominal_size_px': original.m_FontSize, 'line_spacing': original.m_LineSpacing, 'glyph_records': len(glyphs), 'texture_size': list(alpha.size), 'source_assets_sha256': sha256(ASSET), 'source_stream_sha256': sha256(RESS)}, 'candidate': {'repository': 'CyanoHao/Resource-Han-Rounded', 'release': 'v0.990', 'family': 'Resource Han Rounded CN', 'license': 'SIL OFL; upstream README and license are retained with this candidate', 'nominal_size_px': 22, 'weights_previewed': WEIGHTS, 'coverage_status': 'All ten preview glyphs are present. Full translated-text coverage is pending translation matching.'}, 'sample': [{'character': char, 'codepoint': f'U+{ord(char):04X}', 'native_glyph_index': ord(char)} for char in SAMPLE], 'preview_path': str(preview), 'preview_sha256': sha256(preview), 'runtime_tested': False, 'rendering_notes': 'Original masks were cropped from this title’s Unity Font Texture using this title’s CharacterInfo UV and vertex rectangles. Candidate glyphs are real TTF glyphs rasterized at 22 px in matched 24x24 advance cells; image enlargement uses nearest-neighbor. Static preview only; not proof of in-game rendering.'}
    (OUT_DIR / 'FAN_DISC_10glyph_font_comparison.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    print(preview)
    print('SHA256', manifest['preview_sha256'])
    print('Size', canvas.size)
if __name__ == '__main__':
    main()
