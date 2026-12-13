"""Vector-to-native UF5 rasterization, keeping native geometry and CLUTs."""
import _ptp_source_config_af7950bb33 as _ptp_config
from copy import deepcopy
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
WORK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORK / 'adapters'))
from jewelic_uf import read_font, write_font, decode_record, encode_indices, palette, image
from font_preview import bake as previous_bake
FONT = Path(_ptp_config.value('input_e1ce4571aa'))
SETTINGS = dict(size=16, baseline=14.75, x_offset=-0.25, supersample=16, embolden=0.125, coverage_gamma=0.94, unsharp=0.18, shadow=[1, 1], shadow_gamma=1.12)

@lru_cache(maxsize=8)
def face(size):
    return ImageFont.truetype(str(FONT), size)

def bake(character, width, height, colors, return_metrics=False):
    s = SETTINGS['supersample']
    pad = 6
    canvas = Image.new('L', ((width + 2 * pad) * s, (height + 2 * pad) * s))
    font = face(SETTINGS['size'] * s)
    x = pad + (width - font.getlength(character) / s) / 2 + SETTINGS['x_offset']
    if width == 9:
        x -= 0.5
    ImageDraw.Draw(canvas).text((x * s, (pad + SETTINGS['baseline']) * s), character, font=font, anchor='ls', fill=255, stroke_width=round((0 if width == 9 else SETTINGS['embolden']) * s), stroke_fill=255)
    coverage = canvas.resize((width + 2 * pad, height + 2 * pad), Image.Resampling.LANCZOS)
    a = np.asarray(coverage, dtype=np.float64) / 255
    blur = np.asarray(coverage.filter(ImageFilter.GaussianBlur(0.5)), dtype=np.float64) / 255
    a = np.clip(a + SETTINGS['unsharp'] * (a - blur), 0, 1)
    a = a ** SETTINGS['coverage_gamma']
    a[a < 1 / 255] = 0
    shadow = np.zeros_like(a)
    shadow[1:, 1:] = a[:-1, :-1] ** SETTINGS['shadow_gamma']
    white = a * colors[5][3] / 255
    dark = shadow * colors[2][3] / 255
    alpha = white + dark * (1 - white)
    rgb = white[..., None] * np.asarray(colors[5][:3])
    rgb += (dark * (1 - white))[..., None] * np.asarray(colors[2][:3])
    rgba = np.concatenate((rgb, alpha[..., None] * 255), axis=2)
    clut = np.asarray(colors[:8], dtype=np.float64).copy()
    clut[:, :3] *= clut[:, 3:4] / 255
    distance = np.sum((rgba[..., None, :] - clut[None, None, :, :]) ** 2, axis=3)
    indices = np.argmin(distance, axis=2).astype(np.uint8)
    indices[(white == 0) & (dark == 0)] = 7
    outside = indices.copy()
    outside[pad:pad + height, pad:pad + width] = 7
    clipped = int(np.count_nonzero(outside != 7))
    assert clipped == 0, (character, width, height, 'visible cell overflow', clipped)
    values = indices[pad:pad + height, pad:pad + width].copy()
    packed = encode_indices(values.tobytes())
    assert decode_record((width, height, 0, packed)) == values.tobytes()
    metrics = dict(codepoint=f'U+{ord(character):04X}', width=width, height=height, clipped_pixels=clipped, light_pixels=int(np.count_nonzero(np.isin(values, [4, 5, 6]))), solid_fill_pixels=int(np.count_nonzero(values == 5)), palette_histogram=np.bincount(values.ravel(), minlength=8).tolist(), pixel_sha256=hashlib.sha256(values.tobytes()).hexdigest())
    return (packed, metrics) if return_metrics else packed

def make_sample(original, chars, optimized):
    font = deepcopy(original)
    font.mapping = {}
    font.records = []
    metrics = []
    for char in sorted(chars, key=lambda c: int.from_bytes(c.encode('cp932'), 'big')):
        code = int.from_bytes(char.encode('cp932'), 'big')
        w, h = original.records[original.mapping[code]][:2]
        if w == 9:
            pixels = original.records[original.mapping[code]][3]
            metrics.append(dict(codepoint=f'U+{ord(char):04X}', policy='native_narrow_preserved', pixel_sha256=hashlib.sha256(decode_record(original.records[original.mapping[code]])).hexdigest()))
        elif optimized:
            pixels, row = bake(char, w, h, palette(original), True)
            metrics.append(row)
        else:
            pixels = previous_bake(char, FONT, w, h, palette(original), 16, 14.75, 0.25, -0.25)
        font.mapping[code] = len(font.records)
        font.records.append((w, h, 0, pixels))
    return (font, metrics)

def strip(font, text):
    glyphs = [image(font, c) for c in text]
    output = Image.new('RGBA', (sum((g.width for g in glyphs)), 18))
    x = 0
    for glyph in glyphs:
        output.alpha_composite(glyph, (x, 0))
        x += glyph.width
    return output

def main():
    out = WORK / 'previews/font_raster_v2'
    out.mkdir(exist_ok=True)
    original = read_font((WORK / 'original/members/system/380').read_bytes())
    lines = ['天地日月山川花草春秋', '夢醒鏡響戀鬱識謝永愛', '「」、『』。！？…―0123456789']
    chars = set(''.join(lines))
    old, _ = make_sample(original, chars, False)
    new, metrics = make_sample(original, chars, True)
    for name, font in (('before', old), ('optimized', new)):
        payload = write_font(font)
        (out / f'{name}.sample.uf').write_bytes(payload)
        assert write_font(read_font(payload)) == payload
    label = ImageFont.truetype(_ptp_config.value('input_ab99380301'), 20)
    panel = Image.new('RGB', (1220, 1170), '#3c4054')
    draw = ImageDraw.Draw(panel)
    draw.text((20, 14), 'Jewelic Nightmare PSP 字形重新栅格化；均由实际UF5小样解码，CPU预览', font=label, fill='white')
    y = 60
    for text in lines:
        for title, font in (('原版', original), ('已确认样式（优化前）', old), ('重新栅格化：细笔画增强、保留内部留白与抗锯齿', new)):
            draw.text((20, y), title, font=label, fill='white')
            row = strip(font, text)
            panel.paste(row, (620, y + 3), row)
            large = row.resize((row.width * 4, row.height * 4), Image.Resampling.NEAREST)
            panel.paste(large, (20, y + 32), large)
            y += 118
    draw.text((20, 1130), '数字沿用原版9像素窄字形；统一基线、字格及原色表。未运行游戏。', font=label, fill='white')
    panel.save(out / 'raster_comparison.png')
    manifest = dict(settings=SETTINGS, source_font=str(FONT), source_sha256=hashlib.sha256(FONT.read_bytes()).hexdigest(), approval='User approved font and requested improved rerasterization; no repeated approval required.', runtime_tested=False, metrics=metrics, optimized_sample_sha256=hashlib.sha256((out / 'optimized.sample.uf').read_bytes()).hexdigest())
    (out / 'raster_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(dict(glyphs=len(chars), preview=str(out / 'raster_comparison.png')), ensure_ascii=False))
if __name__ == '__main__':
    main()
