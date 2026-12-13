"""Fresh 8x outline rasterization, guarded contour fit, native palette output."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2acd589aad as _ptp_config
from context import *
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
from scipy.ndimage import maximum_filter
from functools import lru_cache
import numpy as np
import bws_ffu_font as uf
SCALE = 8
SAMPLE = '少女王子物語夢愛希望'
EXTRA = '，。！？「」…—01'
SETTINGS = {'advfont.ffu': dict(size=72, baseline=63.5, fill_radius=1, outline_radius=3), 'font_Normal.ffu': dict(size=64, baseline=60.5, fill_radius=1, outline_radius=3), 'sysfont.ffu': dict(size=28, baseline=27, fill_radius=0, outline_radius=0)}

@lru_cache(None)
def renderer(size):
    return ImageFont.truetype(str(FONT_PATH), size * SCALE)

def quantize(fill, edge, font):
    a = np.asarray(fill, dtype=np.float32) / 255
    b = np.asarray(edge, dtype=np.float32) / 255
    opacity = np.maximum(a, b)
    colors = np.asarray(font['palette'], dtype=np.float32) / 255
    native = np.stack((colors[:, 0] * colors[:, 3], colors[:, 3]), axis=-1)
    target = np.stack((a, opacity), axis=-1)
    result = np.argmin(((target[:, :, None] - native[None, None]) ** 2).sum(axis=-1), axis=2).astype(np.uint8)
    result[opacity == 0] = font['transparent_index']
    return result

def render_once(char, name, font, sx=1.0, sy=1.0, dx=0.0):
    setting = SETTINGS[name]
    row = font['glyphs'][font['mapping'][utf8key(char)]]
    width, height = (row['width'], row['height'])
    if name == 'advfont.ffu' and char in '0123456789':
        width = max(width, 42)
    if name == 'font_Normal.ffu' and height == 75:
        height = 76
    padding = 32
    full_width, full_height = (width + padding * 2, height + padding * 2)
    source = renderer(setting['size'])
    advance = source.getlength(char) / SCALE
    if name == 'sysfont.ffu':
        left, _, right, _ = source.getbbox(char, anchor='ls')
        origin = max(0, -left / SCALE)
        natural = max(1, origin + advance, origin + right / SCALE)
        x = origin
        sx *= width / natural
        anchor_x = padding
    else:
        content_width = width - 6 if name == 'advfont.ffu' and width == 86 else width
        x = (content_width - advance) / 2
        anchor_x = padding + content_width / 2
    baseline = padding + setting['baseline']
    mask = Image.new('L', (full_width * SCALE, full_height * SCALE))
    ImageDraw.Draw(mask).text(((padding + x) * SCALE, baseline * SCALE), char, font=source, anchor='ls', fill=255)
    if sx != 1 or sy != 1 or dx:
        mask = mask.transform(mask.size, Image.Transform.AFFINE, (1 / sx, 0, ((1 - 1 / sx) * anchor_x - dx / sx) * SCALE, 0, 1 / sy, (1 - 1 / sy) * baseline * SCALE), resample=Image.Resampling.BICUBIC)
    fill = np.asarray(mask)
    if setting['fill_radius']:
        fill = maximum_filter(fill, size=setting['fill_radius'] * SCALE * 2 + 1, mode='constant', cval=0)
    edge = fill
    if setting['outline_radius']:
        edge = maximum_filter(fill, size=setting['outline_radius'] * SCALE * 2 + 1, mode='constant', cval=0)
    fill_small = Image.fromarray(fill).resize((full_width, full_height), Image.Resampling.LANCZOS)
    edge_small = Image.fromarray(edge).resize((full_width, full_height), Image.Resampling.LANCZOS)
    indices = quantize(fill_small, edge_small, font)
    alpha_table = np.asarray(font['palette'], dtype=np.uint8)[:, 3]
    visible = alpha_table[indices] > 0
    ys, xs = np.where(visible)
    assert len(xs), (name, char, 'blank source raster')
    bounds = [int(xs.min()) - padding, int(ys.min()) - padding, int(xs.max()) + 1 - padding, int(ys.max()) + 1 - padding]
    assert bounds[0] > -padding and bounds[1] > -padding, (name, char, bounds, 'source drawing margin')
    assert bounds[2] < width + padding and bounds[3] < height + padding, (name, char, bounds, 'source drawing margin')
    return (indices[padding:padding + height, padding:padding + width], bounds, (width, height))

def raster(char, name, font):
    sx, sy, dx = (1.0, 1.0, 0.0)
    attempts = []
    for trial in range(100):
        pixels, bounds, (width, height) = render_once(char, name, font, sx, sy, dx)
        attempts.append(dict(sx=sx, sy=sy, dx=dx, bounds=bounds))
        left, top, right, bottom = bounds
        if left >= 0 and top >= 0 and (right <= width) and (bottom <= height):
            break
        if left < 0 or right > width:
            if right - left <= width:
                dx += -left if left < 0 else width - right
            else:
                sx -= 0.01
                dx = 0.0
        if top < 0 or bottom > height:
            sy -= 0.005
        assert sx >= 0.45 and sy >= 0.94, (name, char, 'unexpected significant fit', attempts)
    else:
        raise AssertionError((name, char, attempts))
    stride = (width + 7) // 8 * 8
    storage = np.full((height, stride), font['transparent_index'], dtype=np.uint8)
    storage[:, :width] = pixels
    packed = (storage[:, ::2] << 4 | storage[:, 1::2]).tobytes()
    assert (width, height) != (0, 0)
    info = dict(char=char, width=width, height=height, ink_bounds=bounds, sx=sx, sy=sy, dx=dx, shared_baseline=SETTINGS[name]['baseline'], full_quantized_contour_inside_cell=True, attempts=len(attempts), record_sha256=sha(struct.pack('<2I', width, height) + packed))
    return ((width, height, packed), info)

def main():
    destination = TASK / 'fonts_final'
    assert not destination.exists() or not any(destination.iterdir())
    destination.mkdir(exist_ok=True)
    assert sha(FONT_PATH.read_bytes()) == FONT_SHA
    required = sorted(set(json.loads((FONT_WORK / 'required_characters.json').read_text('utf-8'))) | set(SAMPLE + EXTRA))
    save('required_characters.json', required)
    with TTFont(FONT_PATH) as source:
        assert all((ord(char) in source.getBestCmap() for char in required))
    record(_ptp_config.value('text_data_a36afc5644'))
    proofs = []
    for name, setting in SETTINGS.items():
        raw = (FONT_WORK / 'uniform_font_candidate' / name).read_bytes()
        font = read_font(raw)
        glyphs = [(g['width'], g['height'], g['bytes']) for g in font['glyphs']]
        rows = []
        for i, char in enumerate(required):
            if char.isspace():
                continue
            value, info = raster(char, name, font)
            glyphs[font['mapping'][utf8key(char)]] = value
            rows.append(info)
            if len(rows) % 500 == 0:
                record(f'{name}源字体8倍重绘{len(rows)}/{len(required) - 2}字，当前全部完整轮廓通过裁边检查。')
        packed = uf.write_uf(uf.UF(raw[:32], font['prefix'], font['footer'], glyphs, dict(font['mapping'])))
        (destination / name).write_bytes(packed)
        actual = read_font(packed)
        assert actual['mapping'] == font['mapping'] and actual['prefix'] == font['prefix'] and (actual['footer'] == font['footer'])
        for g, value in zip(actual['glyphs'], glyphs, strict=True):
            assert (g['width'], g['height'], g['bytes']) == value
        proofs.append(dict(file=name, output_sha256=sha(packed), input_sha256=sha(raw), source_outline=str(FONT_PATH), source_outline_sha256=FONT_SHA, settings=setting, supersample=SCALE, source_records=rows, fit_exceptions=[row for row in rows if row['attempts'] > 1], required=len(required), nonblank_generated=len(rows), shared_baseline=True, unused_mapping_palette_footer_preserved=True))
        save('font_bake_partial.json', proofs)
        record(f'{name}全量重新栅格化完成并回读，{len(rows)}个非空白用字来自同一源字体。')
    value = dict(status='baked-awaiting-independent-verification', fonts=proofs, sample=SAMPLE, punctuation_sample=EXTRA, required_characters=len(required), runtime_tested=False)
    save('font_bake_manifest.json', value)
    dump('全量重新栅格化生成记录.json', value, REPORT_DIR)
if __name__ == '__main__':
    main()
