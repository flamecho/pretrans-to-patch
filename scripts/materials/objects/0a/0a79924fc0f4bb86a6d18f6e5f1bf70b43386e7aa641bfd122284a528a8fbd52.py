"""Offline native-font size comparison using the game's 16px and 24px atlases.

This script only reads the candidate font readbacks and a caller-supplied game
screen crop. It writes preview images and a manifest; it does not modify the
patch, ISO, production font data, or original extraction files.
"""
from __future__ import annotations
import _ptp_source_config_e929e94767 as _ptp_config
import importlib.util
import json
import math
import sys
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
FONT_ROOT = WORK / 'production_fonts_rasterized_20261205_r3'
OUTPUT = WORK / 'preview' / 'native_dialog_16_vs24_20261205_r2'
REFERENCE_SCREEN = Path(_ptp_config.value('input_07efedd7dc'))
RASTER_HELPER = AUDIT / 'preview_font16_hinted_render_20261205_r1.py'
SCREEN = (480, 272)
TEXT = '而且……今后肯定还会看到很多很多次。因为从今往后，我们要一起走过漫长的岁月啊'
SPEAKER = '道满'
CONTENT_WIDTH = 400
DISPLAY_SCALE = 2
DEPENDENCIES = Path(_ptp_config.value('input_02932453b8'))
sys.path.insert(0, str(DEPENDENCIES))
sys.path.insert(0, str(AUDIT))
from PIL import Image, ImageDraw, ImageFont, ImageFilter

def load_helper():
    spec = importlib.util.spec_from_file_location('dialog_font_helper', RASTER_HELPER)
    if spec is None or spec.loader is None:
        raise ImportError(RASTER_HELPER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.FONT_ROOT = FONT_ROOT
    return module

def wrap_by_native_advance(tree: dict, text: str, size_px: int) -> list[str]:
    """Use the game's stored advances and a fixed 400px inner text width."""
    lines: list[str] = []
    current = ''
    width = 0.0
    for char in text:
        advance = float(tree['code'][char]['width'])
        if current and width + advance > CONTENT_WIDTH:
            lines.append(current)
            current = ''
            width = 0.0
        current += char
        width += advance
    if current:
        lines.append(current)
    return lines

def extract_run(helper, resource: str, chars: set[str]):
    _, font_matrix, tree, pages, profile, palette, face, face_path, report = helper.prepare_resource(resource)
    glyphs: dict[str, dict] = {}
    bitmaps: dict[str, Image.Image] = {}
    missing = sorted((char for char in chars if char not in tree['code']))
    if missing:
        raise ValueError(f'Missing glyphs in {resource}: {missing!r}')
    for char in chars:
        glyph, bitmap = font_matrix.extract_glyph(tree, pages, char)
        glyphs[char] = glyph
        bitmaps[char] = bitmap
    return (tree, glyphs, bitmaps, str(face_path), report)

def draw_run(canvas: Image.Image, tree: dict, bitmaps: dict[str, Image.Image], text: str, x: int, baseline: int) -> int:
    pen_x = x
    for char in text:
        glyph = tree['code'][char]
        canvas.alpha_composite(bitmaps[char], (pen_x, baseline - int(round(float(glyph['a'])))))
        pen_x += int(round(float(glyph['width'])))
    return pen_x - x

def make_background(size: tuple[int, int]) -> Image.Image:
    image = Image.new('RGBA', size)
    pixels = image.load()
    for y in range(size[1]):
        t = y / max(1, size[1] - 1)
        top = (22, 35, 57)
        bottom = (12, 20, 34)
        row = tuple((round(top[i] * (1 - t) + bottom[i] * t) for i in range(3))) + (255,)
        for x in range(size[0]):
            pixels[x, y] = row
    return image

def render_screen(helper, size_px: int, reference_panel: Image.Image):
    resource = f'textfont0_{size_px}_1'
    chars = set(TEXT + SPEAKER)
    tree, glyphs, bitmaps, face_path, report = extract_run(helper, resource, chars)
    lines = wrap_by_native_advance(tree, TEXT, size_px)
    if len(lines) > 4:
        raise ValueError(f'Preview text exceeds four rows at {size_px}px: {lines!r}')
    canvas = make_background(SCREEN)
    panel = reference_panel.resize((SCREEN[0], 176), Image.Resampling.LANCZOS)
    canvas.alpha_composite(panel, (0, SCREEN[1] - panel.height))
    overlay = Image.new('RGBA', SCREEN, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    box = (24, 112, 456, 260)
    draw.rounded_rectangle(box, radius=6, fill=(12, 30, 50, 255), outline=(114, 144, 167, 210), width=1)
    canvas = Image.alpha_composite(canvas, overlay)
    name_baseline = 146 if size_px == 16 else 150
    body_baseline = 178 if size_px == 16 else 180
    name_advance = draw_run(canvas, tree, bitmaps, SPEAKER, 40, name_baseline)
    advances = []
    for index, line in enumerate(lines):
        advance = draw_run(canvas, tree, bitmaps, line, 40, body_baseline + size_px * index)
        advances.append(advance)
    if any((advance > CONTENT_WIDTH for advance in advances)):
        raise ValueError(f'Native line exceeds the 400px body width at {size_px}px')
    return (canvas.convert('RGB'), {'resource': resource, 'font_candidate': report['profile']['candidate'], 'source_face': face_path, 'speaker': SPEAKER, 'speaker_advance_px': name_advance, 'body_text': TEXT, 'body_lines': lines, 'body_line_advances_px': advances, 'content_width_px': CONTENT_WIDTH, 'row_pitch_px': size_px, 'native_screen_px': list(SCREEN), 'missing_glyphs': []})

def main():
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    if not REFERENCE_SCREEN.is_file():
        raise FileNotFoundError(REFERENCE_SCREEN)
    OUTPUT.mkdir(parents=True)
    helper = load_helper()
    reference = Image.open(REFERENCE_SCREEN).convert('RGBA')
    previews = {}
    records = []
    for size_px in (16, 24):
        image, record = render_screen(helper, size_px, reference)
        previews[size_px] = image
        records.append(record)
        image.save(OUTPUT / f'480x272_{size_px}px_正文离线模拟.png')
    label_path = Path(_ptp_config.value('input_2680f1a1ff'))
    label = ImageFont.truetype(str(label_path), 22)
    title = ImageFont.truetype(str(label_path), 30)
    gap = 28
    margin = 24
    header = 94
    native_w, native_h = SCREEN
    display_w, display_h = (native_w * DISPLAY_SCALE, native_h * DISPLAY_SCALE)
    sheet = Image.new('RGB', (margin * 2 + display_w * 2 + gap, header + display_h + 24), '#1d2732')
    draw = ImageDraw.Draw(sheet)
    draw.text((margin, 10), '雅恋 PSP · 正文16px与24px实际字形离线排版对照', font=title, fill='white')
    draw.text((margin, 52), '同一段译文、同一原生480×272画布；字形和字距取自候选字库回读。', font=label, fill='#c9d5df')
    x16 = margin
    x24 = margin + display_w + gap
    draw.text((x16, 75), '16px · 当前字号档', font=label, fill='#edf2f8')
    draw.text((x24, 75), '24px · 切换字号后的模拟', font=label, fill='#ffcf83')
    sheet.paste(previews[16].resize((display_w, display_h), Image.Resampling.BILINEAR), (x16, header))
    sheet.paste(previews[24].resize((display_w, display_h), Image.Resampling.BILINEAR), (x24, header))
    sheet_path = OUTPUT / '16px与24px_正文长句_游戏画面尺寸离线预览.png'
    sheet.save(sheet_path)
    manifest = {'status': 'PREVIEW_ONLY', 'reference': str(REFERENCE_SCREEN), 'font_readback_root': str(FONT_ROOT), 'native_screen_px': list(SCREEN), 'preview_method': 'Candidate atlas glyphs composited at native pixel coordinates over a panel crop from the supplied in-game screenshot; body line breaks use recorded native advances and a 400px preview width.', 'font_resource_or_runtime_selection_modified': False, 'patch_or_iso_modified': False, 'original_extraction_modified': False, 'runtime_tested': False, 'records': records, 'outputs': [str(sheet_path), str(OUTPUT / '480x272_16px_正文离线模拟.png'), str(OUTPUT / '480x272_24px_正文离线模拟.png')]}
    (OUTPUT / 'preview_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps({'status': manifest['status'], 'line_counts': {str(row['resource']): len(row['body_lines']) for row in records}, 'outputs': manifest['outputs'], 'runtime_tested': False}, ensure_ascii=True, indent=2))
if __name__ == '__main__':
    main()
