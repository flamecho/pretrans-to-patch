from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from fontTools.ttLib import TTFont
ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
VARIABLE = HERE / 'SourceHanSansSC-VF.ttf'
BASE_FONT = ROOT / 'FONT0.IMG'
GLYPH_MAP = ROOT / 'build_release_nonbody_v12_20261202' / 'glyph_map.json'
CHARS = '世界時間主名前私心愛'
W = 22
H = 21
SCALE = 8
CELL_BYTES = 231
ALPHA = np.array([0, 4, 7, 10, 13, 12, 14, 15, 16, 6, 8, 10, 11, 12, 14, 16])
FILL = np.array([0] * 9 + list(range(10, 17)))

def unpack(data: bytes) -> np.ndarray:
    raw = np.frombuffer(data, dtype=np.uint8)
    pixels = np.empty(raw.size * 2, dtype=np.uint8)
    pixels[0::2], pixels[1::2] = (raw & 15, raw >> 4)
    return pixels.reshape(H, W)

def bounds(mask: np.ndarray) -> list[int]:
    ys, xs = np.where(mask)
    if not len(xs):
        return [0, 0, 0, 0]
    return [int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)]

def raster(font: ImageFont.FreeTypeFont, char: str, baseline: float, outline_radius: float) -> bytes:
    fill_img = Image.new('L', (W * SCALE, H * SCALE), 0)
    draw = ImageDraw.Draw(fill_img)
    draw.text(((W * SCALE - font.getlength(char)) / 2, baseline * SCALE), char, font=font, fill=255, anchor='ls', stroke_width=2, stroke_fill=255)
    fill_img = fill_img.filter(ImageFilter.MaxFilter(3))
    kernel = round(outline_radius * 2 * SCALE) + 1
    outline_img = fill_img if kernel <= 1 else fill_img.filter(ImageFilter.MaxFilter(kernel))
    fill = np.asarray(fill_img.resize((W, H), Image.Resampling.LANCZOS)) / 255
    edge = np.asarray(outline_img.resize((W, H), Image.Resampling.LANCZOS)) / 255
    alpha = ALPHA.astype(np.float32) / 16
    levels = FILL.astype(np.float32) / 16
    coverage = np.maximum(fill, edge)
    error = (coverage[:, :, None] - alpha) ** 2 + (fill[:, :, None] - levels * alpha) ** 2 * 2
    pixels = np.argmin(error, axis=2).astype(np.uint8).reshape(-1)
    return (pixels[::2] | pixels[1::2] << 4).tobytes()

def glyph_metrics(payload: bytes) -> dict:
    pixels = unpack(payload)
    return {'outer_bounds': bounds(pixels != 0), 'fill_bounds': bounds(pixels >= 9), 'outer_area': int(np.count_nonzero(pixels)), 'fill_area': int(np.count_nonzero(pixels >= 9))}

def main() -> None:
    mapping = json.loads(GLYPH_MAP.read_text(encoding='utf-8'))
    font_data = BASE_FONT.read_bytes()
    targets = {}
    for char in CHARS:
        index = mapping[char][2]
        targets[char] = glyph_metrics(font_data[index * CELL_BYTES:(index + 1) * CELL_BYTES])
    scores = []
    for size in (18, 19, 20):
        for weight in (250, 300, 350, 400):
            face = ImageFont.truetype(str(VARIABLE), size * SCALE)
            face.set_variation_by_axes([weight])
            for baseline in np.arange(19.0, 21.01, 0.5):
                for outline_radius in (0.0, 0.25, 0.5, 0.75, 1.0):
                    details = []
                    cost = 0.0
                    for char in CHARS:
                        candidate = glyph_metrics(raster(face, char, float(baseline), outline_radius))
                        target = targets[char]
                        bound_error = 0.0
                        for key in ('outer_bounds', 'fill_bounds'):
                            bound_error += sum((abs(a - b) for a, b in zip(candidate[key], target[key]))) / 4
                        area_error = abs(math.log((candidate['fill_area'] + 1) / (target['fill_area'] + 1))) * 3
                        cost += bound_error + area_error
                        details.append({'character': char, **candidate, 'target': target})
                    scores.append({'size_px': size, 'weight_axis': weight, 'baseline': float(baseline), 'outline_radius_px': outline_radius, 'mean_pixel_match_score': cost / len(CHARS), 'glyphs': details})
    scores.sort(key=lambda item: item['mean_pixel_match_score'])
    result = {'reference': 'original FONT0.IMG, 10 native glyphs', 'characters': CHARS, 'score_definition': 'Mean absolute pixel-bounds error for outer/fill ink plus 3x symmetric log error for fill-pixel area.', 'best_candidates': scores[:12]}
    path = HERE / 'sourcehan_native_size_match.json'
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps([{'size_px': x['size_px'], 'weight_axis': x['weight_axis'], 'baseline': x['baseline'], 'outline_radius_px': x['outline_radius_px'], 'score': round(x['mean_pixel_match_score'], 3)} for x in scores[:12]], ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
