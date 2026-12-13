raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b1c821ee4a as _ptp_config
from pathlib import Path
import json, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, _ptp_config.value('input_aaee6c54b8'))
from distortedcode_font import configure, glyph_index, glyph_box
root = Path(_ptp_config.value('input_e1edd23374'))
configure(root / 'source')
raw = (root / 'source' / 'FONTMARU.bin').read_bytes()
id_len, cmap_type, img_type = (raw[0], raw[1], raw[2])
cmap_first, cmap_len, cmap_depth = struct.unpack_from('<HHB', raw, 3)
x, y, w, h, pixel_depth, descriptor = struct.unpack_from('<HHHHBB', raw, 8)
palette_start = 18 + id_len
palette = np.frombuffer(raw[palette_start:palette_start + cmap_len * (cmap_depth // 8)], dtype=np.uint8).reshape(cmap_len, cmap_depth // 8)
image_start = palette_start + cmap_len * (cmap_depth // 8)
idx = np.frombuffer(raw[image_start:], dtype=np.uint8).reshape(h, w)
if not descriptor & 32:
    idx = np.flipud(idx)
chars = '私愛心夢誰闇彼過何時'
scale = 4
cell = 50
pad = 28
gutter = 16
row_h = cell * scale + 60
canvas = Image.new('RGB', (pad * 2 + len(chars) * (cell * scale + gutter), pad * 2 + row_h), (245, 243, 238))
draw = ImageDraw.Draw(canvas)
label = ImageFont.truetype(_ptp_config.value('input_74d62c1559'), 24)
meta = []
for j, ch in enumerate(chars):
    code = int.from_bytes(ch.encode('cp932'), 'big')
    gi = glyph_index(code)
    x0, y0, x1, y1 = glyph_box(gi)
    alpha = idx[y0:y1, x0:x1]
    rgba = np.zeros((cell, cell, 4), dtype=np.uint8)
    rgba[:, :, :3] = (32, 34, 39)
    rgba[:, :, 3] = alpha
    glyph = Image.fromarray(rgba, 'RGBA').resize((cell * scale, cell * scale), Image.Resampling.NEAREST)
    xx = pad + j * (cell * scale + gutter)
    canvas.alpha_composite(glyph, (xx, pad)) if canvas.mode == 'RGBA' else canvas.paste(glyph, (xx, pad), glyph)
    draw.text((xx + cell * scale // 2, pad + cell * scale + 22), ch, font=label, fill=(30, 32, 36), anchor='mm')
    ys, xs = np.where(alpha >= 128)
    bbox = [int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)]
    meta.append({'char': ch, 'cp932': f'{code:04X}', 'index': gi, 'ink_bbox_alpha128': bbox})
out = root / 'font_preview' / 'original_font_samples_native_pixels.png'
canvas.save(out)
(root / 'font_preview' / 'original_font_samples.json').write_text(json.dumps({'tga_header': {'width': w, 'height': h, 'cmap_entries': cmap_len, 'cmap_depth': cmap_depth, 'pixel_depth': pixel_depth, 'descriptor': descriptor}, 'palette_first_entries': palette[:12].tolist(), 'chars': meta}, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'image': str(out), 'header': {'width': w, 'height': h, 'entries': cmap_len, 'palette_depth': cmap_depth, 'pixel_depth': pixel_depth, 'descriptor': descriptor}, 'samples': meta}, ensure_ascii=False))
