import _ptp_source_config_b1c821ee4a as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
root = Path(_ptp_config.value('input_92dce7f4f5'))
sys.path.insert(0, str(root / '.deps' / 'python'))
sys.path.insert(0, _ptp_config.value('input_d6c265fb76'))
from fontTools.ttLib import TTFont
from distortedcode_font import configure, glyph_box, glyph_index
from shini_font_layout import baseline_glyph, typography
FONT_DIR = Path(_ptp_config.value('input_a05fe88c84'))
FONT_PATHS = {'Regular 400': FONT_DIR / 'ChillRoundFRegular.otf', 'Bold 700': FONT_DIR / 'ChillRoundFBold.otf'}
PAIRS = [('私', '我'), ('愛', '爱'), ('心', '心'), ('夢', '梦'), ('誰', '谁'), ('闇', '暗'), ('彼', '他'), ('過', '过'), ('何', '何'), ('時', '时')]

def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()

def main() -> None:
    configure(root / 'source')
    raw = (root / 'source' / 'FONTMARU.bin').read_bytes()
    assert raw[:3] == bytes((0, 1, 1))
    cmap_first, cmap_len, cmap_depth = struct.unpack_from('<HHB', raw, 3)
    x_origin, y_origin, width, height, pixel_depth, descriptor = struct.unpack_from('<HHHHBB', raw, 8)
    assert (width, height, cmap_len, cmap_depth, pixel_depth) == (5600, 3200, 256, 32, 8)
    palette = np.frombuffer(raw[18:1042], dtype=np.uint8).reshape(256, 4)
    assert all((palette[i].tolist() == [255, 255, 255, i] for i in range(256)))
    atlas = np.frombuffer(raw[1042:], dtype=np.uint8).reshape(height, width)
    if not descriptor & 32:
        atlas = np.flipud(atlas)
    cells = []
    for jp, zh in PAIRS:
        code = int.from_bytes(jp.encode('cp932'), 'big')
        index = glyph_index(code)
        assert index is not None, (jp, code)
        x0, y0, x1, y1 = glyph_box(index)
        assert (x1 - x0, y1 - y0) == (50, 50)
        cells.append((jp, zh, code, index, atlas[y0:y1, x0:x1].copy()))
    fonts = {}
    font_meta = {}
    for label, path in FONT_PATHS.items():
        assert path.is_file(), path
        ttf = TTFont(path)
        cmap = ttf.getBestCmap()
        missing = sorted({zh for _, zh in PAIRS if ord(zh) not in cmap})
        assert not missing, (label, missing)
        weight = ttf['OS/2'].usWeightClass
        assert weight == (400 if label.startswith('Regular') else 700), (label, weight)
        fonts[label] = ImageFont.truetype(str(path), 48)
        font_meta[label] = {'path': str(path), 'sha256': sha256(path), 'weight_class': weight, 'raster_size_px': 48, 'cell_px': 50, 'metrics': typography(str(path), 48), 'missing_sample_glyphs': missing}
    scale = 4
    cell = 50
    margin = 28
    label_col = 132
    col_w = cell * scale + 28
    row_h = cell * scale + 55
    title_h = 122
    width_px = margin * 2 + label_col + 3 * col_w
    height_px = margin * 2 + title_h + len(cells) * row_h + 70
    background = (248, 247, 244)
    ink = (30, 32, 36)
    canvas = Image.new('RGB', (width_px, height_px), background)
    draw = ImageDraw.Draw(canvas)
    ui_font = ImageFont.truetype(_ptp_config.value('input_226cb19482'), 19)
    small_font = ImageFont.truetype(_ptp_config.value('input_226cb19482'), 15)
    title_font = ImageFont.truetype(_ptp_config.value('input_226cb19482'), 25)
    draw.text((margin, margin), '原版字库 × 寒蝉全圆体（10 字对照）', font=title_font, fill=(28, 31, 36))
    draw.text((margin, margin + 38), '原版取自游戏 FONTMARU 的实际 50×50 字格；候选按 48px 栅格绘入同尺寸字格；下方以 4× 最近邻放大。', font=small_font, fill=(74, 77, 82))
    col_x = margin + label_col
    headers = ['游戏原版 FONTMARU', '寒蝉全圆体 Regular · 400', '寒蝉全圆体 Bold · 700']
    header_y = margin + 82
    for col, header in enumerate(headers):
        draw.text((col_x + cell * scale // 2, header_y), header, font=small_font, fill=(34, 37, 42), anchor='mm')
        col_x += col_w
    metadata = []
    for row, (jp, zh, code, index, source_cell) in enumerate(cells):
        y = header_y + 34 + row * row_h
        draw.text((margin, y + cell * scale // 2), f'{jp} → {zh}', font=ui_font, fill=(40, 44, 49), anchor='lm')
        original_tile = Image.new('RGB', (cell, cell), background)
        original_tile.paste(ink, (0, 0, cell, cell), Image.fromarray(source_cell, 'L'))
        original_up = original_tile.resize((cell * scale, cell * scale), Image.Resampling.NEAREST)
        x = margin + label_col
        canvas.paste(original_up, (x, y))
        draw.rectangle((x, y, x + cell * scale - 1, y + cell * scale - 1), outline=(205, 202, 194))
        row_meta = {'source': jp, 'replacement': zh, 'source_cp932': f'{code:04X}', 'source_glyph_index': index, 'source_ink_bbox_alpha128': list(Image.fromarray(source_cell, 'L').point(lambda p: 255 if p >= 128 else 0).getbbox() or ()), 'candidates': {}}
        x += col_w
        for label, font in fonts.items():
            tile, info = baseline_glyph(font, zh, cell=cell, sample_width=cell, details=True)
            target = Image.new('RGB', (cell, cell), background)
            target.paste(ink, (0, 0, cell, cell), tile)
            target_up = target.resize((cell * scale, cell * scale), Image.Resampling.NEAREST)
            canvas.paste(target_up, (x, y))
            draw.rectangle((x, y, x + cell * scale - 1, y + cell * scale - 1), outline=(205, 202, 194))
            row_meta['candidates'][label] = {'advance_px': info['advance'], 'ink_bbox': info['ink_box'], 'reference_ink': info['reference_ink'], 'baseline_px': info['baseline']}
            x += col_w
        metadata.append(row_meta)
        if row < len(cells) - 1:
            draw.line((margin, y + cell * scale + 14, width_px - margin, y + cell * scale + 14), fill=(229, 226, 219))
    foot_y = height_px - margin - 38
    draw.text((margin, foot_y), '箭头仅标示样张对应关系，不表示逐字词义；本图用于确认字形风格与字重。', font=small_font, fill=(80, 82, 85))
    out = root / 'font_preview' / 'font_comparison_chillround_10glyphs.png'
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)
    report = {'source_font': {'resource': 'FONTMARU.bin', 'sha256': sha256(root / 'source' / 'FONTMARU.bin'), 'atlas': [width, height], 'cell_px': 50, 'palette_first': palette[:4].tolist(), 'cmap_first': cmap_first}, 'font_archive': {'path': _ptp_config.value('input_415f8bcef0'), 'sha256': sha256(Path(_ptp_config.value('input_415f8bcef0'))), 'license': 'SIL Open Font License 1.1'}, 'fonts': font_meta, 'samples': metadata, 'preview': str(out), 'method': 'Actual original 50x50 FONTMARU cells; candidates rasterized at 48px on a shared baseline into 50x50 cells; 4x nearest-neighbor display enlargement.'}
    (root / 'font_preview' / 'font_comparison_chillround_10glyphs.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'preview': str(out), 'metadata': str(root / 'font_preview' / 'font_comparison_chillround_10glyphs.json')}, ensure_ascii=False))
if __name__ == '__main__':
    main()
