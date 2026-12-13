"""Fresh outline-source supersampled FFU review samples; never creates a ZIP."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2acd589aad as _ptp_config
from context import *
from prepare_original_fonts import FONT_PATH
from font_format import decode
from native_core import NativeCore
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import bws_ffu_font as uf
import numpy as np
from scipy.ndimage import maximum_filter
DESTINATION = TASK / 'rerasterized_preview_r5'
PREVIOUS = TASK / 'outline_bolder_preview_r2'
SAMPLE = '少女王子物語夢愛希望'
PUNCTUATION = '，。！？「」…—01'
REVIEW_CHARACTERS = ''.join(dict.fromkeys(SAMPLE + PUNCTUATION))
SCALE = 8
SETTINGS = {'advfont.ffu': {'raster_size': 72, 'baseline': 65, 'fill_radius': 1, 'outline_radius': 3, 'digit_min_cell_width': 42}, 'font_Normal.ffu': {'raster_size': 64, 'baseline': 65, 'fill_radius': 1, 'outline_radius': 3}, 'sysfont.ffu': {'raster_size': 28, 'baseline': 27, 'fill_radius': 0, 'outline_radius': 0}}

def fingerprint(glyph):
    return sha(struct.pack('<2I', glyph['width'], glyph['height']) + glyph['bytes'])

def square_expand(mask, radius):
    return Image.fromarray(maximum_filter(np.asarray(mask), size=2 * radius + 1, mode='constant', cval=0))

def quantize(fill, edge, palette, transparent):
    a = np.asarray(fill, dtype=np.float32) / 255
    b = np.asarray(edge, dtype=np.float32) / 255
    opacity = np.maximum(a, b)
    target = np.stack((a, opacity), axis=-1)
    colors = np.asarray(palette, dtype=np.float32) / 255
    native = np.stack((colors[:, 0] * colors[:, 3], colors[:, 3]), axis=-1)
    costs = ((target[:, :, None, :] - native[None, None, :, :]) ** 2).sum(axis=-1)
    result = np.argmin(costs, axis=2).astype(np.uint8)
    result[opacity == 0] = transparent
    return result

def rasterize(char, name, original, settings):
    """Render source outlines at 8x, then downsample masks and quantize once."""
    current = original['glyphs'][original['mapping'][utf8key(char)]]
    width, height = (current['width'], current['height'])
    if name == 'advfont.ffu' and char in '0123456789':
        width = max(width, settings['digit_min_cell_width'])
    if name == 'font_Normal.ffu' and height == 75:
        height = 76
    padding = 12
    font = ImageFont.truetype(str(FONT_PATH), settings['raster_size'] * SCALE)
    full_width, full_height = (width + 2 * padding, height + 2 * padding)
    raw = Image.new('L', (full_width * SCALE, full_height * SCALE))
    advance = font.getlength(char) / SCALE
    if name == 'sysfont.ffu':
        left, _, right, _ = font.getbbox(char, anchor='ls')
        origin = max(0, -left / SCALE)
        natural = max(1, origin + advance, origin + right / SCALE)
        x = origin
        horizontal_factor = width / natural
    else:
        content_width = width - 6 if name == 'advfont.ffu' and width == 86 else width
        x = (content_width - advance) / 2
        horizontal_factor = 1
    ImageDraw.Draw(raw).text(((padding + x) * SCALE, (padding + settings['baseline']) * SCALE), char, font=font, anchor='ls', fill=255)
    if abs(horizontal_factor - 1) > 1e-06:
        anchor = padding * SCALE
        raw = raw.transform(raw.size, Image.Transform.AFFINE, (1 / horizontal_factor, 0, anchor * (1 - 1 / horizontal_factor), 0, 1, 0), resample=Image.Resampling.BICUBIC)
    fill = raw
    if settings['fill_radius']:
        fill = square_expand(fill, settings['fill_radius'] * SCALE)
    edge = fill
    if settings['outline_radius']:
        edge = square_expand(fill, settings['outline_radius'] * SCALE)
    fill_small = fill.resize((full_width, full_height), Image.Resampling.LANCZOS)
    edge_small = edge.resize((full_width, full_height), Image.Resampling.LANCZOS)
    indices_full = quantize(fill_small, edge_small, original['palette'], original['transparent_index'])
    alphas = np.asarray(original['palette'], dtype=np.uint8)[:, 3]
    visible = alphas[indices_full] > 0
    outside = visible.copy()
    outside[padding:padding + height, padding:padding + width] = False
    if outside.any():
        ys, xs = np.where(visible)
        bounds = [int(xs.min() - padding), int(ys.min() - padding), int(xs.max() + 1 - padding), int(ys.max() + 1 - padding)]
        raise AssertionError(('quantized source contour exceeds cell', name, char, bounds, [width, height]))
    indices = indices_full[padding:padding + height, padding:padding + width]
    stride = (width + 7) // 8 * 8
    storage = np.full((height, stride), original['transparent_index'], dtype=np.uint8)
    storage[:, :width] = indices
    packed = (storage[:, ::2] << 4 | storage[:, 1::2]).tobytes()
    alpha = alphas[indices]
    ys, xs = np.where(alpha > 0)
    assert len(xs)
    return ((width, height, packed), {'char': char, 'width': width, 'height': height, 'base_cell_dimensions': [current['width'], current['height']], 'source_outline_sha256': sha(FONT_PATH.read_bytes()), 'high_resolution_raw_mask_sha256': sha(raw.tobytes()), 'downsampled_fill_mask_sha256': sha(fill_small.tobytes()), 'downsampled_outline_mask_sha256': sha(edge_small.tobytes()), 'quantized_full_contour_inside_cell': True, 'ink_bounds': [int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)], 'horizontal_factor': horizontal_factor, 'palette_entries_used': sorted((int(value) for value in np.unique(indices)))})

def optical_mass(bitmap):
    colors = np.asarray(bitmap, dtype=np.float32) / 255
    alpha = colors[:, :, 3]
    white = alpha * colors[:, :, 0]
    return {'white_mass': float(white.sum()), 'dark_mass': float((alpha - white).sum())}

def continuous_preview(font, placement, factor):
    canvas = Image.new('RGBA', (round(placement['bounds'][2] * factor), round(35 * factor)), '#727987')
    for node in placement['glyphs']:
        bitmap, _ = decode(font, node['char'])
        target_width = round((node['right'] - node['left']) * factor)
        bitmap = bitmap.resize((target_width, round(35 * factor)), Image.Resampling.LANCZOS)
        canvas.alpha_composite(bitmap, (round(node['left'] * factor), round((node['y'] - 17.5) * factor)))
    return canvas.convert('RGB')

def main():
    assert not DESTINATION.exists()
    DESTINATION.mkdir()
    probe = np.zeros((51, 55), dtype=np.uint8)
    probe[18:33, 18:37] = np.random.default_rng(267).integers(0, 256, (15, 19), dtype=np.uint8)
    for radius in (1, 3, 8):
        mask = Image.fromarray(probe)
        assert np.array_equal(np.asarray(square_expand(mask, radius)), np.asarray(mask.filter(ImageFilter.MaxFilter(radius * 2 + 1))))
    source_manifest = json.loads((TASK / 'uniform_font_candidate_manifest.json').read_text('utf-8'))
    previous_manifest = json.loads((PREVIOUS / 'manifest.json').read_text('utf-8'))
    source_expected = {row['file']: row for row in source_manifest['fonts']}
    previous_expected = {row['font']: row for row in previous_manifest['fonts']}
    with TTFont(FONT_PATH) as font:
        cmap = font.getBestCmap()
    required = json.loads((TASK / 'required_characters.json').read_text('utf-8'))
    assert all((ord(char) in cmap for char in set(required) | set(REVIEW_CHARACTERS)))
    old_fonts, new_fonts, proof_rows = ({}, {}, [])
    record(_ptp_config.value('text_data_353c3d511d'))
    for name, settings in SETTINGS.items():
        raw = (TASK / 'uniform_font_candidate' / name).read_bytes()
        assert sha(raw) == source_expected[name]['candidate_sha256']
        assert sha(FONT_PATH.read_bytes()) == source_expected[name]['source_outline_sha256']
        original = read_font(raw)
        previous_raw = (PREVIOUS / name).read_bytes()
        assert sha(previous_raw) == previous_expected[name]['candidate_sha256']
        previous = read_font(previous_raw)
        glyphs = [(row['width'], row['height'], row['bytes']) for row in original['glyphs']]
        modified, samples = (set(), [])
        for char in REVIEW_CHARACTERS:
            key = utf8key(char)
            assert key in original['mapping'], (name, char, 'preview needs existing record')
            index = original['mapping'][key]
            glyphs[index], detail = rasterize(char, name, original, settings)
            modified.add(index)
            samples.append(detail)
        packed = uf.write_uf(uf.UF(raw[:32], original['prefix'], original['footer'], glyphs, dict(original['mapping'])))
        (DESTINATION / name).write_bytes(packed)
        actual = read_font((DESTINATION / name).read_bytes())
        assert actual['mapping'] == original['mapping']
        assert actual['prefix'] == original['prefix'] and actual['footer'] == original['footer']
        assert len(actual['glyphs']) == len(original['glyphs'])
        for index, expected in enumerate(glyphs):
            row = actual['glyphs'][index]
            assert expected == (row['width'], row['height'], row['bytes'])
            if index not in modified:
                assert row['bytes'] == original['glyphs'][index]['bytes']
        comparisons = []
        for char in SAMPLE:
            before, old_record = decode(previous, char)
            after, new_record = decode(actual, char)
            assert before.size == after.size, (name, char, 'approved storage metrics changed')
            old_mass, new_mass = (optical_mass(before), optical_mass(after))
            comparisons.append({'char': char, 'old_record_sha256': fingerprint(old_record), 'new_record_sha256': fingerprint(new_record), 'old_optical_mass': old_mass, 'new_optical_mass': new_mass, 'white_mass_ratio': new_mass['white_mass'] / old_mass['white_mass'], 'dark_mass_ratio': new_mass['dark_mass'] / old_mass['dark_mass'] if old_mass['dark_mass'] else None})
        proof_rows.append({'font': name, 'source_outline': str(FONT_PATH), 'source_outline_sha256': sha(FONT_PATH.read_bytes()), 'base_sha256': sha(raw), 'previous_approved_outline_preview_sha256': sha(previous_raw), 'candidate_sha256': sha(packed), 'supersample': SCALE, 'settings': settings, 'filter': 'Lanczos', 'finished_bitmap_blur': False, 'sample_only': True, 'changed_characters': REVIEW_CHARACTERS, 'palette_mapping_footer_and_nonreview_records_preserved': True, 'source_masks': samples, 'optical_comparison': comparisons, 'mean_white_mass_ratio': sum((row['white_mass_ratio'] for row in comparisons)) / len(comparisons), 'mean_dark_mass_ratio': sum((row['dark_mass_ratio'] for row in comparisons)) / len(comparisons) if name != 'sysfont.ffu' else None})
        old_fonts[name], new_fonts[name] = (previous, actual)
        record(f'{name}已从源轮廓8倍重绘{len(REVIEW_CHARACTERS)}个样字，并读回原生调色板；完整轮廓无裁边，当前只生成预览样本。')
    new_raw_fonts = {Path(name).stem: (DESTINATION / name).read_bytes() for name in SETTINGS}
    core = NativeCore(new_raw_fonts)
    address = core.arena + 1310720
    for index, name in enumerate(('sysfont.ffu', 'advfont.ffu', 'font_Normal.ffu')):
        for char in REVIEW_CHARACTERS:
            core.cpu.mem_write(address, bytes(8))
            result = core.invoke(1227408, [core.font_states[index], utf8key(char), address, address + 4])
            dimensions = list(struct.unpack('<2I', core.cpu.mem_read(address, 8)))
            row = new_fonts[name]['glyphs'][new_fonts[name]['mapping'][utf8key(char)]]
            assert result == 1 and dimensions == [row['width'], row['height']]
    new_placement = core.render(SAMPLE, index=1, size=35, spacing=-10, line_spacing=0)
    previous_core = NativeCore({Path(name).stem: (PREVIOUS / name).read_bytes() for name in SETTINGS})
    old_placement = previous_core.render(SAMPLE, index=1, size=35, spacing=-10, line_spacing=0)
    assert new_placement == old_placement, 'body placement changed during source rerasterization'
    canvas = Image.new('RGB', (1380, 1120), '#edf0f4')
    draw = ImageDraw.Draw(canvas)
    title = ImageFont.truetype(_ptp_config.value('input_2735655cfc'), 28)
    label = ImageFont.truetype(_ptp_config.value('input_2735655cfc'), 22)
    draw.text((20, 14), '重新栅格化对比 · 霞鹜文楷 · 实际字库十字样本', font=title, fill='#1a2535')
    draw.text((20, 56), '下行从源字体以 8 倍精度重新绘制，填充与描边分层，缩回目标尺寸后按原生调色板量化。', font=label, fill='#364258')
    draw.text((20, 88), '上行：已确认的描边粗细\u3000下行：重新栅格化候选\u3000｜\u3000实际字格与原生读回，非游戏截图', font=label, fill='#364258')
    y = 138
    for name, factor in (('advfont.ffu', 1.25), ('font_Normal.ffu', 1.25), ('sysfont.ffu', 3)):
        draw.text((20, y), {'advfont.ffu': '正文', 'font_Normal.ffu': 'normal', 'sysfont.ffu': 'sys'}[name] + ' / ' + name, font=title, fill='#1a2535')
        y += 42
        for caption, actual in (('上一版', old_fonts[name]), ('重新栅格化', new_fonts[name])):
            draw.text((12, y + 38), caption, font=label, fill='#1a2535')
            for column, char in enumerate(SAMPLE):
                bitmap, _ = decode(actual, char)
                bitmap = bitmap.resize((round(bitmap.width * factor), round(bitmap.height * factor)), Image.Resampling.NEAREST)
                cell = Image.new('RGBA', (108, 110), '#727987')
                assert bitmap.width <= 108 and bitmap.height <= 110
                cell.alpha_composite(bitmap, ((108 - bitmap.width) // 2, (110 - bitmap.height) // 2))
                canvas.paste(cell.convert('RGB'), (150 + 118 * column, y))
            y += 118
        y += 24
    canvas = canvas.crop((0, 0, canvas.width, y))
    main_preview = DESTINATION / '8倍重新栅格化_实际字库十字对照_r5.png'
    canvas.save(main_preview)
    detail = Image.new('RGB', (1380, 1180), '#edf0f4')
    draw = ImageDraw.Draw(detail)
    draw.text((20, 12), '正文连续排字与标点检查 · 原生 CPU 坐标读回', font=title, fill='#1a2535')
    draw.text((20, 54), '正文使用已追踪的 35 号、间距 -10；两版排字坐标完全一致。CPU 合成，非游戏截图。', font=label, fill='#364258')
    y = 98
    for caption, font, placement in (('上一版：原尺寸 / 4倍放大', old_fonts['advfont.ffu'], old_placement), ('重新栅格化：原尺寸 / 4倍放大', new_fonts['advfont.ffu'], new_placement)):
        draw.text((20, y), caption, font=label, fill='#1a2535')
        y += 36
        detail.paste(continuous_preview(font, placement, 1), (20, y))
        y += 47
        detail.paste(continuous_preview(font, placement, 4), (20, y))
        y += 157
    draw.text((20, y), '新候选标点与数字：按实际字库存储像素排列，不代表界面排字间距', font=label, fill='#1a2535')
    y += 42
    for name in SETTINGS:
        draw.text((20, y + 12), {'advfont.ffu': '正文', 'font_Normal.ffu': 'normal', 'sysfont.ffu': 'sys'}[name], font=label, fill='#1a2535')
        pen = 150
        maximum = 0
        for char in PUNCTUATION:
            bitmap, _ = decode(new_fonts[name], char)
            background = Image.new('RGBA', bitmap.size, '#727987')
            background.alpha_composite(bitmap)
            detail.paste(background.convert('RGB'), (pen, y))
            pen += bitmap.width + 8
            maximum = max(maximum, bitmap.height)
        y += maximum + 20
    detail = detail.crop((0, 0, detail.width, y))
    detail_preview = DESTINATION / '8倍重新栅格化_连续正文与标点_r5.png'
    detail.save(detail_preview)
    previews = []
    for path in (main_preview, detail_preview):
        durable = REPORT_DIR / path.name
        assert not durable.exists()
        durable.write_bytes(path.read_bytes())
        previews.append({'path': str(durable), 'sha256': sha(path.read_bytes())})
    manifest = {'status': 'fresh-source-raster-preview-awaiting-review', 'sample_only': True, 'full_fonts_generated': False, 'patch_produced': False, 'source_family': '霞鹜文楷', 'source_outline': str(FONT_PATH), 'source_outline_sha256': sha(FONT_PATH.read_bytes()), 'sample': SAMPLE, 'punctuation_sample': PUNCTUATION, 'actual_text_source_cmap_coverage': len(required), 'supersample': SCALE, 'fonts': proof_rows, 'previews': previews, 'native_sample_lookup_verified': True, 'body_native_placement_unchanged': True, 'body_native_placement': new_placement, 'runtime_tested': False, 'game_os_gpu_executed': False}
    dump('manifest.json', manifest, DESTINATION)
    dump('8倍重新栅格化十字候选记录_r5.json', manifest, REPORT_DIR)
    record(_ptp_config.value('text_data_0de8bf23d5'))
    print(json.dumps({'status': manifest['status'], 'previews': previews, 'fonts': [{'font': row['font'], 'mean_white_mass_ratio': row['mean_white_mass_ratio'], 'mean_dark_mass_ratio': row['mean_dark_mass_ratio']} for row in proof_rows], 'sample_only': True, 'patch_produced': False, 'runtime_tested': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
