"""Style-matched text-only GIM samples; retain original texture/state pixels."""
import _ptp_source_config_461353dc2a as _ptp_config
from pathlib import Path
import hashlib
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage, sparse
from scipy.sparse.linalg import spsolve
from revision_support import BASE, WORK, REPORT, save, progress
from gim_native import GIM
OUT = WORK / 'image_samples_v1'
SHARED = Path(_ptp_config.value('input_982936408a'))
BACKGROUNDS = {}
DURABLE = REPORT / '修订预览_20261208'

def name_background(family):
    if family not in BACKGROUNDS:
        sources = sorted((WORK / 'decoded_images/subimage/name').glob(family + '_*.png'))
        stack = np.stack([np.asarray(Image.open(p).convert('RGBA')) for p in sources])
        select = np.argmin(stack[..., 3], axis=0)
        yy, xx = np.indices(select.shape)
        BACKGROUNDS[family] = stack[select, yy, xx]
    return BACKGROUNDS[family]

def heal(image, mask):
    """Interpolate only the old ink/halo; all unmasked RGBA pixels are frozen."""
    original = np.asarray(image.convert('RGBA')).copy()
    result = original.astype(np.float64)
    ys, xs = np.where(mask)
    numbering = np.full(mask.shape, -1, dtype=np.int32)
    numbering[mask] = np.arange(len(ys))
    data, rows, cols = ([], [], [])
    rhs = np.zeros((len(ys), 4), dtype=np.float64)
    for i, (y, x) in enumerate(zip(ys, xs)):
        neighbors = [(ny, nx) for ny, nx in [(y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)] if 0 <= ny < mask.shape[0] and 0 <= nx < mask.shape[1]]
        data.append(len(neighbors))
        rows.append(i)
        cols.append(i)
        for ny, nx in neighbors:
            if mask[ny, nx]:
                data.append(-1)
                rows.append(i)
                cols.append(numbering[ny, nx])
            else:
                rhs[i] += original[ny, nx]
    if len(ys):
        matrix = sparse.csc_matrix((data, (rows, cols)), shape=(len(ys), len(ys)))
        result[mask] = spsolve(matrix, rhs)
    result = np.rint(np.clip(result, 0, 255)).astype(np.uint8)
    assert np.array_equal(result[~mask], original[~mask])
    return Image.fromarray(result)

def ink_mask(image, box, family):
    a = np.asarray(image)
    x0, y0, x1, y1 = box
    restricted = np.zeros(a.shape[:2], dtype=bool)
    restricted[y0:y1, x0:x1] = True
    if family == 'name_o':
        core = (a[..., 3] > 224) & (a[..., 1] < 170) & (a[..., 2] > a[..., 1] * 0.75)
    elif family == 'name_p':
        core = (a[..., 3] > 230) & (a[..., 0] > a[..., 1] * 0.93)
    else:
        core = (a[..., 0] < 190) & (a[..., 1] < 100) & (a[..., 2] < 130)
    core &= restricted
    mask = ndimage.binary_dilation(core, iterations=2) & restricted
    return mask

def draw_label(image, text, box, font_path, size, fill, stroke, stroke_width=1, fill_expand=0, raster_scale=4):
    scale = raster_scale
    assert scale in (4, 8, 16) and 0 <= fill_expand <= 1
    canvas = Image.new('RGBA', (image.width * scale, image.height * scale))
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.truetype(str(font_path), size * scale)
    x0, y0, x1, y1 = [v * scale for v in box]
    while draw.textlength(text, font=font) + 2 * fill_expand * scale > x1 - x0 - 4 * scale:
        size -= 0.25
        assert size >= 8
        font = ImageFont.truetype(str(font_path), round(size * scale))
    bounds = draw.textbbox((0, 0), text, font=font, stroke_width=round(stroke_width * scale))
    width, height = (bounds[2] - bounds[0], bounds[3] - bounds[1])
    xy = ((x0 + x1 - width) / 2 - bounds[0], (y0 + y1 - height) / 2 - bounds[1])
    if fill_expand:
        fill_mask = Image.new('L', canvas.size)
        ImageDraw.Draw(fill_mask).text(xy, text, font=font, fill=255, stroke_width=round(fill_expand * scale), stroke_fill=255)
        outline_mask = Image.new('L', canvas.size)
        ImageDraw.Draw(outline_mask).text(xy, text, font=font, fill=255, stroke_width=round((fill_expand + stroke_width) * scale), stroke_fill=255)
        canvas.paste(stroke, (0, 0), outline_mask)
        canvas.paste(fill, (0, 0), fill_mask)
    else:
        draw.text(xy, text, font=font, fill=fill, stroke_width=round(stroke_width * scale), stroke_fill=stroke)
    overlay = canvas.resize(image.size, Image.Resampling.BOX)
    result = Image.alpha_composite(image.convert('RGBA'), overlay)
    return (result, np.asarray(overlay)[..., 3] > 0)

def build_one(relative, labels, family):
    source = WORK / 'original_images' / relative
    native = GIM(source)
    original = native.image
    mask = np.zeros(native.indices.shape, dtype=bool)
    if family.startswith('name_'):
        background = name_background(family)
        values = np.asarray(original)
        allowed = np.zeros(native.indices.shape, dtype=bool)
        for label in labels:
            x0, y0, x1, y1 = label['box']
            allowed[y0:y1, x0:x1] = True
        difference = np.max(np.abs(values.astype(np.int16) - background.astype(np.int16)), axis=2)
        mask = ndimage.binary_dilation((difference > 24) & allowed, iterations=1) & allowed
        replacement = values.copy()
        replacement[mask] = background[mask]
        revised = Image.fromarray(replacement)
    else:
        for label in labels:
            mask |= ink_mask(original, label['box'], family)
        revised = heal(original, mask)
    for label in labels:
        revised, added = draw_label(revised, label['text'], label['box'], SHARED / label.get('font', 'source-han-sans/SourceHanSansSC-Medium.otf'), label['size'], label['fill'], label['stroke'], label.get('stroke_width', 1), label.get('fill_expand', 0), label.get('raster_scale', 4))
        mask |= added
    payload = native.quantize_changed(revised, mask)
    target = OUT / 'gim' / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    decoded = GIM(target)
    assert decoded.image.size == original.size
    assert decoded.palette.tobytes() == native.palette.tobytes()
    assert np.array_equal(decoded.indices[~mask], native.indices[~mask])
    assert payload[:native.pixel_start] == native.data[:native.pixel_start]
    assert payload[native.pixel_start + native.pixel_size:] == native.data[native.pixel_start + native.pixel_size:]
    png = OUT / 'png' / relative.with_suffix('.png')
    png.parent.mkdir(parents=True, exist_ok=True)
    decoded.image.save(png)
    mask_path = OUT / 'masks' / relative.with_suffix('.png')
    mask_path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(mask.astype(np.uint8) * 255).save(mask_path)
    return {'source': str(relative), 'revised_gim': str(target), 'preview': str(png), 'sha256': hashlib.sha256(payload).hexdigest(), 'labels': labels, 'source_dimensions': [native.width, native.height], 'palette_preserved': True, 'outside_text_mask_original_indices_preserved': True, 'mask_pixels': int(mask.sum())}

def main(font_override=None, fill_expand=0, raster_scale=4, family_style_overrides=None):
    OUT.mkdir(exist_ok=True)
    cases = [('subimage/name/name_o_ace.gim', 'name_o', [dict(text='艾斯', box=[14, 8, 111, 29], size=14, fill='#55252e', stroke='#fffefb', font='source-han-serif/SourceHanSerifSC-Bold.otf', stroke_width=0.8)]), ('subimage/name/name_p_ace.gim', 'name_p', [dict(text='艾斯', box=[14, 7, 111, 28], size=14, fill='#635369', stroke='#e6ffff', stroke_width=0.9)]), ('subimage/name/name_o_nightmare.gim', 'name_o', [dict(text='奈特梅亚', box=[14, 8, 111, 29], size=14, fill='#55252e', stroke='#fffefb', font='source-han-serif/SourceHanSerifSC-Bold.otf', stroke_width=0.8)]), ('subimage/name/name_p_eng ei_head.gim'.replace('eng ei', 'engei'), 'name_p', [dict(text='园艺社社长', box=[13, 7, 112, 28], size=13, fill='#635369', stroke='#e6ffff', stroke_width=0.9)]), ('image/sysimage/title_btn_0.gim', 'button', [dict(text='开始游戏', box=[16, 4, 83, 25], size=12, fill='#570d13', stroke='#fff0dc', stroke_width=0.8), dict(text='开始游戏', box=[16, 33, 83, 54], size=12, fill='#570d13', stroke='#ffd45b', stroke_width=0.8)]), ('image/sysimage/option_btn_0.gim', 'button', [dict(text='保存', box=[24, 6, 108, 30], size=15, fill='#570d13', stroke='#fff0dc', stroke_width=1), dict(text='保存', box=[24, 44, 108, 68], size=15, fill='#570d13', stroke='#ffd45b', stroke_width=1)])]
    for _, family, labels in cases:
        for label in labels:
            if font_override:
                label['font'] = font_override
            if fill_expand:
                label['fill_expand'] = fill_expand
            if raster_scale != 4:
                label['raster_scale'] = raster_scale
            if family_style_overrides and family in family_style_overrides:
                label.update(family_style_overrides[family])
    evidence = [build_one(Path(path), labels, family) for path, family, labels in cases]
    sheet = Image.new('RGB', (1380, 1180), '#59646c')
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype(_ptp_config.value('input_1b244fae44'), 22)
    small = ImageFont.truetype(_ptp_config.value('input_1b244fae44'), 16)
    draw.text((24, 14), '原图风格重绘小样 · 左：原版\u3000右：中文\u3000（实际GIM写入后回读，像素放大）', font=font, fill='white')
    for i, row in enumerate(evidence):
        y = 66 + i * 178
        draw.text((24, y), Path(row['source']).name, font=small, fill='white')
        source = GIM(WORK / 'original_images' / row['source']).image
        revised = Image.open(row['preview']).convert('RGBA')
        scale = 3 if source.height < 45 else 2
        for im, x in [(source, 80), (revised, 740)]:
            im = im.resize((im.width * scale, im.height * scale), Image.Resampling.NEAREST)
            sheet.paste(im, (x, y + 28), im)
    sheet.save(OUT / '名札与按钮_原图风格重绘对比.png')
    save(OUT / 'manifest.json', {'sample_only': True, 'runtime_tested': False, 'user_approved': False, 'uniform_font': font_override, 'fill_expansion_radius_native_px': fill_expand, 'family_style_overrides': family_style_overrides, 'raster_scale': raster_scale, 'images': evidence})
    import shutil
    durable = DURABLE
    durable.mkdir(exist_ok=True)
    shutil.copyfile(OUT / '名札与按钮_原图风格重绘对比.png', durable / '名札与按钮_原图风格重绘对比.png')
    progress('原图风格重绘样张已写入并回读GIM：两种名札及标题/保存按钮的普通、选中状态；尺寸、调色板和文字蒙版外所有原始索引像素保持一致。正在目视核对底纹、字色与描边。')
if __name__ == '__main__':
    main()
