raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
import json
import build_native_font_preview_v2 as renderer
from PIL import Image, ImageDraw, ImageFont
renderer.OUT = renderer.ROOT / 'preview/native_v4'
renderer.FONT_PATHS = {'yozai_medium': renderer.ROOT / 'candidates/yozai-font/Yozai-Medium.ttf', 'chill_bold': Path(_ptp_config.value('input_5ab11014ba')), 'yuan_500': renderer.ROOT / 'candidates/975Yuan/LXGW975YuanSC-500W.ttf', 'chill_regular': Path(_ptp_config.value('input_58557f7726'))}
STROKES = {'yozai_medium': 0.625, 'chill_bold': 0.25, 'yuan_500': 0.375, 'chill_regular': 0.0}
renderer.LABELS = {'original': ('原版', 'Humming Std E'), 'yozai_medium': ('候选 A', '悠哉 Medium · 加粗'), 'chill_bold': ('候选 B', '寒蝉全圆 Bold · 加粗'), 'yuan_500': ('候选 C', '975 圆体 500W · 加粗')}

def raster_candidate(path, char):
    key = next((k for k, v in renderer.FONT_PATHS.items() if v == path))
    scale, stroke = (8, STROKES[key])
    padded = Image.new('L', (48 * scale, 48 * scale), 0)
    face = ImageFont.truetype(str(path), 22 * scale)
    ImageDraw.Draw(padded).text((12 * scale, 32 * scale), char, font=face, anchor='ls', fill=255, stroke_width=round(stroke * scale), stroke_fill=255)
    padded = padded.resize((48, 48), Image.Resampling.LANCZOS)
    bounds = padded.getbbox()
    assert bounds and bounds[0] >= 8 and (bounds[1] >= 8) and (bounds[2] <= 40) and (bounds[3] <= 40), (char, bounds)
    box = (bounds[0] - 1, bounds[1] - 1, bounds[2] + 1, bounds[3] + 1)
    bitmap = padded.crop(box)
    advance = 22.0 if ord(char) > 127 else face.getlength(char) / scale
    rect = {'index': ord(char), 'uv': {}, 'vert': {'x': float(box[0] - 12), 'y': float(32 - box[1]), 'width': float(bitmap.width), 'height': float(-bitmap.height)}, 'advance': advance, 'flipped': False}
    return (rect, bitmap)
if __name__ == '__main__':
    renderer.raster_candidate = raster_candidate
    renderer.main()
    manifest_path = renderer.OUT / 'preview_manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    for key, stroke in STROKES.items():
        manifest['families'][key].update({'oversampling': 8, 'synthetic_emboldening': stroke, 'stroke_mode': 'FreeType rounded fill expansion, before Alpha8 quantization', 'baked_outline': 0})
    manifest['effect_preview_scope'] = 'Static CPU text-layer offsets from mvUnityTextDeco.CreateText; not an assertion of camera scale or final GPU sampling. Top rows show native 22px glyph alpha enlarged without smoothing.'
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
