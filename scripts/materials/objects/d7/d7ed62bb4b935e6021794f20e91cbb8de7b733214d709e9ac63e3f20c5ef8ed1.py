"""Compare native 16px and 24px game font resources in a PSP-sized mock screen.

This is a resource-render preview only; no game, patch, or production asset is
modified. Glyph quads, palette colors, advances, and baselines come from the
read-back font resources.
"""
from __future__ import annotations
import _ptp_source_config_e929e94767 as _ptp_config
import importlib.util
import json
import sys
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
OUTPUT = WORK / 'preview' / 'native_font16_vs24_20261205_r2'
RASTER_HELPER = AUDIT / 'preview_font16_hinted_render_20261205_r1.py'
SAMPLE = '—彩雪晴明泉，。！？'
SPEAKER = '【和泉】'
SCREEN = (480, 272)
DISPLAY_SCALE = 3
sys.path.insert(0, _ptp_config.value('input_8f3349d1af'))
sys.path.insert(0, str(AUDIT))
from PIL import Image, ImageDraw, ImageFont

def load_helper():
    spec = importlib.util.spec_from_file_location('native_font_size_helper', RASTER_HELPER)
    if spec is None or spec.loader is None:
        raise ImportError(RASTER_HELPER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def render_screen(helper, font_size: int):
    resource = f'textfont0_{font_size}_1'
    builder, font_matrix, tree, pages, profile, palette, face, face_path, build_report = helper.prepare_resource(resource)
    chars = set(SPEAKER + SAMPLE)
    glyphs = {}
    bitmaps = {}
    for char in chars:
        glyph, bitmap = font_matrix.extract_glyph(tree, pages, char)
        glyphs[char] = glyph
        bitmaps[char] = bitmap
    background = (91, 65, 29, 255)
    canvas = Image.new('RGBA', SCREEN, background)
    speaker_x = 40
    speaker_pen_y = 10
    body_x = 40
    body_pen_y = 40
    pen_x = speaker_x
    for char in SPEAKER:
        glyph = tree['code'][char]
        canvas.alpha_composite(bitmaps[char], (pen_x, speaker_pen_y - round(float(glyph['a']))))
        pen_x += round(float(glyph['width']))
    speaker_advance = pen_x - speaker_x
    pen_x = body_x
    for char in SAMPLE:
        glyph = tree['code'][char]
        canvas.alpha_composite(bitmaps[char], (pen_x, body_pen_y - round(float(glyph['a']))))
        pen_x += round(float(glyph['width']))
    body_advance = pen_x - body_x
    if pen_x > SCREEN[0]:
        raise ValueError(f'Sample exceeds PSP screen at {font_size}px: x={pen_x}')
    return (canvas.convert('RGB'), {'resource': resource, 'face': str(face_path), 'sample': SAMPLE, 'sample_character_count': len(SAMPLE), 'speaker': SPEAKER, 'speaker_advance_px': speaker_advance, 'sample_advance_px': body_advance, 'native_screen': list(SCREEN), 'baselines_px': {'speaker': speaker_pen_y, 'body': body_pen_y}, 'glyph_rectangles_and_palette_from_readback': True})

def main():
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    OUTPUT.mkdir(parents=True)
    helper = load_helper()
    label_path = Path(_ptp_config.value('input_653b46a4a9'))
    label = ImageFont.truetype(str(label_path), 20)
    title = ImageFont.truetype(str(label_path), 26)
    preview16, record16 = render_screen(helper, 16)
    preview24, record24 = render_screen(helper, 24)
    padding = 18
    head = 92
    crop_box = (20, 0, 300, 70)
    display_size = ((crop_box[2] - crop_box[0]) * DISPLAY_SCALE, (crop_box[3] - crop_box[1]) * DISPLAY_SCALE)
    width = padding + display_size[0] + padding + display_size[0] + padding
    height = head + display_size[1] + padding
    sheet = Image.new('RGB', (width, height), '#1d2732')
    draw = ImageDraw.Draw(sheet)
    draw.text((padding, 10), '雅恋 PSP · 同一十字样本的原生字号资源对照', font=title, fill='white')
    draw.text((padding, 47), '真实16/24px字形格与CI4色板；3倍最近邻显示。左侧16px，右侧24px。', font=label, fill='#d2dbe5')
    x16 = padding
    x24 = padding * 2 + display_size[0]
    draw.text((x16, 70), '当前正文档：16px', font=label, fill='#edf2f8')
    draw.text((x24, 70), '较大资源档：24px', font=label, fill='#ffcf83')
    crop16 = preview16.crop(crop_box).resize(display_size, Image.Resampling.NEAREST)
    crop24 = preview24.crop(crop_box).resize(display_size, Image.Resampling.NEAREST)
    sheet.paste(crop16, (x16, head))
    sheet.paste(crop24, (x24, head))
    screen_pair = Image.new('RGB', (SCREEN[0] * 2, SCREEN[1]), '#1d2732')
    screen_pair.paste(preview16, (0, 0))
    screen_pair.paste(preview24, (SCREEN[0], 0))
    pair_path = OUTPUT / '480x272_16px与24px字库原生屏幕像素.png'
    screen_pair.save(pair_path)
    sheet_path = OUTPUT / '16px与24px_十字样本离线预览.png'
    sheet.save(sheet_path)
    manifest = {'status': 'PREVIEW_ONLY', 'native_screen_px': list(SCREEN), 'resources': [record16, record24], 'display_method': 'Read-back atlas glyphs composited at native PSP screen pixel coordinates; no rescaling in 480x272 comparison.', 'font_resource_or_runtime_selection_modified': False, 'patch_or_iso_modified': False, 'runtime_tested': False, 'outputs': [str(sheet_path), str(pair_path)]}
    (OUTPUT / 'preview_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps({'status': manifest['status'], 'advances': [record16['sample_advance_px'], record24['sample_advance_px']], 'outputs': manifest['outputs'], 'runtime_tested': False}, ensure_ascii=True, indent=2))
if __name__ == '__main__':
    main()
