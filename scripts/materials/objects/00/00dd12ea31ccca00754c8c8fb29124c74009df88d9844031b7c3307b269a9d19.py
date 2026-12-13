from __future__ import annotations
import _ptp_source_config_71baaf8fed as _ptp_config
import hashlib
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from fontTools.ttLib import TTFont
ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
CELL_WIDTH = 22
CELL_HEIGHT = 21
GLYPH_BYTES = 231
SCALE = 8
CHARS = '世界時間主名前私心愛'
PALETTE_ALPHA = [0, 4, 7, 10, 13, 12, 14, 15, 16, 6, 8, 10, 11, 12, 14, 16]
PALETTE_FILL = [0] * 9 + list(range(10, 17))
SANS = HERE / 'SourceHanSansSC-VF.ttf'
WENKAI = Path(_ptp_config.value('input_d435246ab5'))

def glyph_index(character: str) -> int:
    lead, trail = character.encode('cp932')
    lead_index = lead - (129 if lead < 161 else 193)
    return lead_index * 188 + trail - 64 - (trail >= 128)

def palette() -> np.ndarray:
    result = np.zeros((16, 4), dtype=np.uint8)
    for index in range(16):
        result[index, :3] = PALETTE_FILL[index] * 255 // 16
        result[index, 3] = PALETTE_ALPHA[index] * 255 // 16
    return result

def unpack(payload: bytes) -> np.ndarray:
    raw = np.frombuffer(payload, dtype=np.uint8)
    result = np.empty(raw.size * 2, dtype=np.uint8)
    result[0::2] = raw & 15
    result[1::2] = raw >> 4
    return result.reshape(CELL_HEIGHT, CELL_WIDTH)

def encode(indices: np.ndarray) -> bytes:
    flat = indices.reshape(-1)
    result = (flat[::2] | flat[1::2] << 4).tobytes()
    assert len(result) == GLYPH_BYTES
    assert np.array_equal(unpack(result), indices)
    return result

def bake(character: str, font: ImageFont.FreeTypeFont, baseline: float=18.1) -> bytes:
    fill_image = Image.new('L', (CELL_WIDTH * SCALE, CELL_HEIGHT * SCALE), color=0)
    painter = ImageDraw.Draw(fill_image)
    advance = font.getlength(character)
    x = (CELL_WIDTH * SCALE - advance) / 2
    painter.text((x, baseline * SCALE), character, font=font, fill=255, anchor='ls', stroke_width=2, stroke_fill=255)
    fill_image = fill_image.filter(ImageFilter.MaxFilter(3))
    outer_image = fill_image.filter(ImageFilter.MaxFilter(17))
    fill = np.asarray(fill_image.resize((CELL_WIDTH, CELL_HEIGHT), Image.Resampling.LANCZOS)).astype(np.float32) / 255
    outer = np.asarray(outer_image.resize((CELL_WIDTH, CELL_HEIGHT), Image.Resampling.LANCZOS)).astype(np.float32) / 255
    alpha = np.asarray(PALETTE_ALPHA, dtype=np.float32) / 16
    fill_levels = np.asarray(PALETTE_FILL, dtype=np.float32) / 16
    target_alpha = np.maximum(fill, outer)
    cost = (target_alpha[:, :, None] - alpha) ** 2 + (fill[:, :, None] - fill_levels * alpha) ** 2 * 2
    return encode(np.argmin(cost, axis=2).astype(np.uint8))

def load_var(path: Path, weight: float) -> ImageFont.FreeTypeFont:
    result = ImageFont.truetype(str(path), 20 * SCALE)
    result.set_variation_by_axes([weight])
    return result

def tile(payload: bytes, background: str='#697177') -> Image.Image:
    image = Image.fromarray(palette()[unpack(payload)])
    base = Image.new('RGBA', image.size, background)
    base.alpha_composite(image)
    return base.convert('RGB')

def main() -> None:
    original = (ROOT / 'FONT0.IMG').read_bytes()
    assert len(original) == 8836 * GLYPH_BYTES
    labels = ImageFont.truetype(_ptp_config.value('input_a556981b71'), 13)
    heading = ImageFont.truetype(_ptp_config.value('input_a556981b71'), 18)
    candidates: list[tuple[str, ImageFont.FreeTypeFont]] = []
    candidates.append(('当前：霞鹜文楷 Light', ImageFont.truetype(str(WENKAI), 20 * SCALE)))
    with TTFont(SANS) as font_data:
        assert len(font_data.getBestCmap()) >= 40000
        axes = {axis.axisTag: axis for axis in font_data['fvar'].axes}
        assert set(axes) == {'wght'}
        low = axes['wght'].minValue
        high = axes['wght'].maxValue
    for weight in (low, 400, 500, 600):
        assert low <= weight <= high
        candidates.append((f'思源黑体 SC {int(weight)}', load_var(SANS, weight)))
    row_height = 108
    left_label = 166
    column_width = 78
    sheet = Image.new('RGB', (left_label + len(CHARS) * column_width + 20, 58 + len(candidates) * row_height), '#e9e8e4')
    draw = ImageDraw.Draw(sheet)
    draw.text((18, 12), 'クロノスタシア：原字形与开源中文字体字形对照', font=heading, fill='#20242a')
    draw.text((18, 36), '同一 22×21 游戏字格、相同字号/加粗/描边/调色板；每行字形从实际烘焙字节解码。', font=labels, fill='#30343b')
    for row_index, (name, font) in enumerate(candidates):
        top = 58 + row_index * row_height
        draw.text((18, top + 38), name, font=labels, fill='#30343b')
        for column, character in enumerate(CHARS):
            x = left_label + column * column_width
            draw.text((x + 26, top), character, font=labels, fill='#30343b')
            if row_index == 0:
                index = glyph_index(character)
                payload = original[index * GLYPH_BYTES:(index + 1) * GLYPH_BYTES]
            else:
                payload = bake(character, font)
            image = tile(payload)
            sheet.paste(image, (x + 20, top + 18))
            sheet.paste(image.resize((CELL_WIDTH * 3, CELL_HEIGHT * 3), Image.Resampling.NEAREST), (x, top + 44))
    output = HERE / '原字形与开源字体_十字对照.png'
    sheet.save(output)
    direct = Image.new('RGB', (1000, 350), '#e9e8e4')
    direct_draw = ImageDraw.Draw(direct)
    direct_draw.text((18, 10), '游戏原版 FONT0.IMG 与思源黑体 SC 250 十字对照', font=heading, fill='#20242a')
    direct_draw.text((18, 34), '上排直接读取原版游戏字库；下排为候选字体烘焙后读回的实际字格。', font=labels, fill='#30343b')
    chosen = load_var(SANS, 250)
    for row_index, name in enumerate(('原版游戏字库 FONT0.IMG', '思源黑体 SC 250，基线下移至 20 px')):
        top = 62 + row_index * 145
        direct_draw.text((18, top + 29), name, font=labels, fill='#30343b')
        for column, character in enumerate(CHARS):
            x = 188 + column * 78
            direct_draw.text((x + 22, top), character, font=labels, fill='#30343b')
            if row_index == 0:
                index = glyph_index(character)
                payload = original[index * GLYPH_BYTES:(index + 1) * GLYPH_BYTES]
            else:
                payload = bake(character, chosen, baseline=20.0)
            image = tile(payload)
            direct.paste(image, (x + 15, top + 17))
            direct.paste(image.resize((CELL_WIDTH * 3, CELL_HEIGHT * 3), Image.Resampling.NEAREST), (x, top + 41))
    direct_output = HERE / '游戏原字库_vs_思源黑体250_调整后十字对照.png'
    direct.save(direct_output)
    report = {'source_font_image_sha256': hashlib.sha256(original).hexdigest(), 'cell': [CELL_WIDTH, CELL_HEIGHT], 'characters': CHARS, 'candidate_files': {str(path.name): hashlib.sha256(path.read_bytes()).hexdigest() for path in (SANS,)}, 'weights_tested': [250, 400, 500, 600], 'bake_parameters': {'size': 20, 'baseline': 18.1, 'synthetic_bold_radius': 0.375, 'outline_radius': 1.0, 'palette_alpha': PALETTE_ALPHA, 'palette_fill': PALETTE_FILL}, 'preview': str(output), 'direct_original_vs_sourcehan_400': str(direct_output)}
    (HERE / 'preview_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
