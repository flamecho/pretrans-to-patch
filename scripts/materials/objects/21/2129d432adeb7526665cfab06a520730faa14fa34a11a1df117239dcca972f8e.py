"""Sample-only anisotropic outline bake, based on the actual v0.1.4 font.

Only approval specimens are written; no release or active mod is changed.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import json
import shutil
import zipfile
from pathlib import Path
import numpy as np
import texture2ddecoder
from PIL import Image, ImageDraw, ImageFont
from build_full_font import block_pixels, keep_palette_encode
from make_font_preview import FONTS, LABEL_FONT, RASTER_BASELINE, RASTER_EM, SUPERSAMPLE, encode_blocks, independent_decode, render_line
from native_font import NativeFont
from patch_codecs import members, unpack
from project_io import REPORT, WORK, progress, save_json, sha, update_state
OUT = WORK / 'preview/font_v3_horizontal_weight_r2'
TEN = '三王言目春夏雪喜美月'
CONTEXT = '月夜心思人物世界之花'
EXTRA = '立花夏美中文姓名喜爱警察温柔影雪！？…，。「」0123456789Agjy'
SAMPLE = ''.join(dict.fromkeys(TEN + CONTEXT + EXTRA))
OUTLINE_RADIUS = 1.5
OUTLINE_LEVEL = 128
FINAL_ALPHA_CUTOFF = 4
OPTIONS = {'A': {'y_radius_samples': 3, 'label': 'A 轻度加粗', 'nominal_gain': 0.75}, 'B': {'y_radius_samples': 5, 'label': 'B 稍明显加粗', 'nominal_gain': 1.25}}

def expand_vertical(image, radius):
    source = np.asarray(image)
    padded = np.pad(source, ((radius, radius), (0, 0)))
    result = source.copy()
    for offset in range(2 * radius + 1):
        np.maximum(result, padded[offset:offset + source.shape[0]], out=result)
    return Image.fromarray(result)

def raster_horizontal(font, char, native, radius):
    """Expand fill and outline in supersampled y only, then quantize once."""
    s, pad = (SUPERSAMPLE, 16)
    size = ((native.cell_w + pad * 2) * s, (native.cell_h + pad * 2) * s)
    fill, expanded = (Image.new('L', size), Image.new('L', size))
    origin = (pad * s, (pad + RASTER_BASELINE) * s)
    ImageDraw.Draw(fill).text(origin, char, font=font, anchor='ls', fill=255)
    ImageDraw.Draw(expanded).text(origin, char, font=font, anchor='ls', fill=255, stroke_width=round(OUTLINE_RADIUS * s), stroke_fill=255)
    fill = expand_vertical(fill, radius)
    expanded = expand_vertical(expanded, radius)
    downsize = (native.cell_w + pad * 2, native.cell_h + pad * 2)
    fill = fill.resize(downsize, Image.Resampling.LANCZOS).point(lambda value: 0 if value <= 2 else value)
    expanded = expanded.resize(downsize, Image.Resampling.LANCZOS).point(lambda value: 0 if value <= 2 else value)
    f = np.asarray(fill, np.int32)
    e = np.maximum(np.asarray(expanded, np.int32), f)
    combined = np.minimum(255, f + ((e - f) * OUTLINE_LEVEL + 127) // 255).astype(np.uint8)
    combined[combined <= FINAL_ALPHA_CUTOFF] = 0
    image = Image.fromarray(combined)
    box = image.getbbox()
    assert box
    left, width, advance = native.metrics[native.cmap[char]]
    assert box[0] >= pad + left and box[2] <= pad + left + width, (char, 'metric width', box, (left, width, advance))
    assert box[1] >= pad and box[3] <= pad + native.cell_h, (char, 'vertical clipping', box)
    cropped = image.crop((pad + left, pad, pad + left + native.cell_w, pad + native.cell_h))
    assert cropped.getbbox() and cropped.getbbox()[2] <= width
    return (cropped, {'raster_sha256': sha(cropped.tobytes()), 'padded_bounds': list(box), 'metric_unchanged': [left, width, advance], 'vertical_radius_samples': radius, 'horizontal_radius_samples': 0, 'global_final_alpha_cutoff': FINAL_ALPHA_CUTOFF, 'opaque_coverage_pixels': int((f == 255).sum())})

def bake_sample(native, path, face, radius):
    masks, raw_audit = ({}, {})
    for c in SAMPLE:
        assert c in native.cmap, c
        if 13312 <= ord(c) <= 40959 or 63744 <= ord(c) <= 64255:
            masks[c], raw_audit[c] = raster_horizontal(face, c, native, radius)
    by_layer = {}
    for c in masks:
        index = native.cmap[c]
        layer, slot = divmod(index, native.cols * native.rows)
        if layer not in by_layer:
            by_layer[layer] = native.sheet(layer).copy()
        y, x = divmod(slot, native.cols)
        by_layer[layer].paste(masks[c], (1 + x * (native.cell_w + 1), 1 + y * (native.cell_h + 1)))
    data = bytearray(native.data)
    proofs = []
    for layer, image in sorted(by_layer.items()):
        before = block_pixels(native.sheet(layer))
        after = block_pixels(image)
        lock = np.ones((native.tex_h, native.tex_w), dtype=np.uint8)
        for c in masks:
            source_layer, slot = divmod(native.cmap[c], native.cols * native.rows)
            if source_layer == layer:
                y, x = divmod(slot, native.cols)
                x, y = (1 + x * (native.cell_w + 1), 1 + y * (native.cell_h + 1))
                lock[y:y + native.cell_h, x:x + native.cell_w] = 0
        protected = block_pixels(Image.fromarray(lock)).astype(bool)
        dirty = np.any(before != after, axis=1)
        free = dirty & ~protected.any(axis=1)
        boundary = dirty & protected.any(axis=1)
        encoded = np.frombuffer(native.linear_bc4(layer), np.uint8).reshape(-1, 8).copy()
        encoded[free] = encode_blocks(after[free])
        encoded[boundary] = keep_palette_encode(after[boundary], encoded[boundary], protected[boundary])
        decoded = independent_decode(encoded[dirty])
        assert np.array_equal(decoded[protected[dirty]], before[dirty][protected[dirty]])
        extension = np.frombuffer(texture2ddecoder.decode_bc4(encoded[dirty].tobytes(), 4 * int(dirty.sum()), 4), np.uint8)
        extension = extension.reshape(4, int(dirty.sum()), 4, 4)[:, :, :, 2].transpose(1, 0, 2).reshape(-1, 16)
        assert np.array_equal(decoded, extension)
        start = native.bntx_off + native.pixel_off + layer * native.layer_size
        for offset, block in zip(native.offsets.reshape(-1)[dirty], encoded[dirty]):
            data[start + int(offset):start + int(offset) + 8] = block.tobytes()
        proofs.append({'layer': layer, 'changed_blocks': int(dirty.sum()), 'protected_boundary_blocks': int(boundary.sum()), 'outside_target_cells_exact': True, 'two_independent_decoders_equal': True})
    with path.open('xb') as handle:
        handle.write(data)
    reopened = NativeFont(path.read_bytes())
    assert reopened.cmap == native.cmap and reopened.metrics == native.metrics
    target_indices = {native.cmap[c] for c in masks}
    compared = set()
    for c, i in native.cmap.items():
        if i in compared:
            continue
        compared.add(i)
        if i not in target_indices:
            assert native.glyph(c).tobytes() == reopened.glyph(c).tobytes(), (c, 'untargeted glyph changed')
    samples = {}
    for c in SAMPLE:
        pixels = reopened.glyph(c)
        assert pixels.getbbox() and pixels.getbbox()[2] <= reopened.metrics[reopened.cmap[c]][1], c
        samples[c] = {'decoded_sha256': sha(pixels.tobytes()), 'metric': list(reopened.metrics[reopened.cmap[c]]), 'changed': pixels.tobytes() != native.glyph(c).tobytes(), 'bbox': list(pixels.getbbox())}
        assert samples[c]['changed'] == (c in masks)
    return (reopened, {'path': str(path), 'sha256': sha(data), 'bytes': len(data), 'modified_sample_glyphs_only': len(masks), 'all_metrics_and_mappings_equal': True, 'untargeted_glyphs_exact': len(compared) - len(target_indices), 'raw_rasters': raw_audit, 'decoded_samples': samples, 'bc4': proofs, 'sample_only_not_installable_patch': True, 'runtime_tested': False})

def horizontal_profiles(font):
    image = np.asarray(font.glyph('三'), dtype=np.float64) / 255
    width = font.metrics[font.cmap['三']][1]
    start, end = (round(width * 0.3), round(width * 0.7))
    profile = image[:, start:end].mean(axis=1)
    spans = []
    begin = None
    for y, value in enumerate(list(profile) + [0]):
        if value > 0.06 and begin is None:
            begin = y
        elif value <= 0.06 and begin is not None:
            spans.append({'y_range': [begin, y], 'effective_coverage_thickness_px': round(float(profile[begin:y].sum()), 3)})
            begin = None
    assert len(spans) == 3
    return {'glyph': '三', 'decoded_center_x_range': [start, end], 'bands': spans, 'includes_native_grayscale_outline': True}

def make_boards(original, current, variants):
    heading = ImageFont.truetype(LABEL_FONT, 27)
    label = ImageFont.truetype(LABEL_FONT, 20)
    small = ImageFont.truetype(LABEL_FONT, 17)
    rows = [('原版日文字库', original), ('当前 v0.1.4', current)]
    rows += [(OPTIONS[key]['label'], variants[key]) for key in OPTIONS]
    board = Image.new('RGB', (1280, 1190), '#f4f1eb')
    draw = ImageDraw.Draw(board)
    draw.text((30, 22), '横画加粗对比｜同字形、同字号、同字距', font=heading, fill='#272432')
    draw.text((30, 66), '十字样本：' + TEN + '  ·  以下均从实际 BFFNT 样本字库回读', font=label, fill='#55505d')
    draw.text((30, 101), '保持思源宋体 Bold、50px 栅格、基线47、浅色描边；重点增加横画厚度。', font=small, fill='#55505d')
    y = 147
    for title, font in rows:
        draw.text((30, y + 14), title, font=label, fill='#302d38')
        line = render_line(font, TEN, '#fffaf3', '#383340')
        board.paste(line, (390, y))
        zoom = line.resize((line.width * 2, line.height * 2), Image.Resampling.NEAREST)
        draw.text((30, y + 122), '2倍放大', font=small, fill='#68616e')
        board.paste(zoom, (175, y + 80))
        y += 235
    draw.text((30, 1100), 'A：栅格前横画增厚约0.75px；B：约1.25px。竖画宽度不额外膨胀。', font=label, fill='#302d38')
    draw.text((30, 1140), 'CPU 字库预览，非游戏截图；只制作小样，正式字库及 Eden 安装尚未改动。', font=small, fill='#68616e')
    board.save(OUT / '横画加粗_十字对比.png')
    detail = Image.new('RGB', (1280, 785), '#f4f1eb')
    draw = ImageDraw.Draw(detail)
    draw.text((30, 20), '附加检查｜连续文字、姓名、英数字与标点', font=heading, fill='#272432')
    draw.text((30, 61), '中文横画加厚，英数字和标点保留；所有样本 advance、bearing、字格及基线保持。', font=small, fill='#55505d')
    for j, (title, font) in enumerate(rows[1:]):
        y = 108 + j * 215
        draw.text((30, y + 10), title, font=label, fill='#302d38')
        detail.paste(render_line(font, CONTEXT, '#fffaf3', '#383340'), (325, y))
        detail.paste(render_line(font, '立花夏美中文姓名', '#fffaf3', '#383340'), (325, y + 65))
        detail.paste(render_line(font, '！？…，。「」0123456789Agjy', '#fffaf3', '#383340'), (325, y + 130))
    draw.text((30, 758), '原生 BC4 编码后重开，标量/C扩展双解码一致；这是小样，不代表全量字库已制作。', font=small, fill='#68616e')
    detail.save(OUT / '横画加粗_姓名标点对比.png')

def main():
    assert len(TEN) == 10 and len(CONTEXT) == 10
    assert not OUT.exists(), 'Keep older previews; choose a new revision directory'
    OUT.mkdir(parents=True)
    release = json.loads((WORK / 'analysis/nameentry_v014/release_final.json').read_text(encoding='utf-8'))
    assert release['version'] == '0.1.4'
    assert sha(Path(release['path']).read_bytes()) == release['sha256']
    with zipfile.ZipFile(release['path']) as archive:
        manifest = json.loads(archive.read('发布清单.json'))
        name = 'atmosphere/contents/010068300E08E000/romfs/Archive/font.nxonnx32.jaJP.bea'
        packed = archive.read(name)
        expected = next((row for row in manifest['resources'] if row['path'] == name))
        assert sha(packed) == expected['sha256']
        font_bytes = unpack(packed, {m[0]: m for m in members(packed)}['font/main.bffnt'])
    current = NativeFont(font_bytes)
    assert sha(current.data) == manifest['font']['sha256'] == 'c393bd0ec75253150f928bfc763f900718273875fa8c0a01b9a307908abf385f'
    original = NativeFont((WORK / 'original/effective/members/font.nxonnx32.jaJP.bea/font/main.bffnt').read_bytes())
    assert all((c in original.cmap for c in TEN))
    face_path = FONTS / 'SourceHanSerifSC-Bold.otf'
    assert sha(face_path.read_bytes()) == manifest['font']['font_source_sha256']
    face = ImageFont.truetype(str(face_path), RASTER_EM * SUPERSAMPLE)
    variants, audits = ({}, {})
    for key, option in OPTIONS.items():
        progress(f"字库横画预览{key}开始：在8倍采样源轮廓上仅沿纵向扩展{option['y_radius_samples']}采样像素，保持原字体浅边；不改正式字库。")
        variants[key], audits[key] = bake_sample(current, OUT / f'candidate_{key}_sample_only.bffnt', face, option['y_radius_samples'])
        audits[key].update(option)
        audits[key]['horizontal_profiles'] = horizontal_profiles(variants[key])
    make_boards(original, current, variants)
    result = {'baseline_version': '0.1.4', 'baseline_release': release['path'], 'baseline_release_sha256': release['sha256'], 'baseline_font_sha256': sha(current.data), 'source_face': str(face_path), 'source_face_sha256': sha(face_path.read_bytes()), 'source_family': 'Source Han Serif SC Bold 700', 'raster_em': RASTER_EM, 'baseline': RASTER_BASELINE, 'supersample': SUPERSAMPLE, 'outline_radius': OUTLINE_RADIUS, 'outline_level': OUTLINE_LEVEL, 'global_final_alpha_cutoff': FINAL_ALPHA_CUTOFF, 'ten_characters': TEN, 'sample_characters': SAMPLE, 'current_horizontal_profiles': horizontal_profiles(current), 'candidates': audits, 'native_metrics_unchanged': True, 'untargeted_glyphs_unchanged': True, 'full_font_built': False, 'release_built': False, 'active_installation_changed': False, 'preview_approved': False, 'runtime_tested': False}
    save_json(OUT / '横画加粗_样本核验.json', result)
    durable = REPORT / '字体预览/v3_横画加粗'
    durable.mkdir(parents=True, exist_ok=False)
    copies = []
    for name in ('横画加粗_十字对比.png', '横画加粗_姓名标点对比.png', '横画加粗_样本核验.json'):
        shutil.copy2(OUT / name, durable / name)
        assert (OUT / name).read_bytes() == (durable / name).read_bytes()
        copies.append({'path': str(durable / name), 'sha256': sha((durable / name).read_bytes())})
    update_state(stage='font_horizontal_weight_preview_pending_approval', font_revision_preview={'revision': 'v3_horizontal_weight', 'baseline_version': '0.1.4', 'files': copies, 'approved': False, 'patch_produced': False}, pending=['User selection of horizontal-weight specimen', 'Approved full font bake and final release verification', 'Font appearance and name-entry runtime retest'])
    (REPORT / '横画加粗预览说明.md').write_text(_ptp_config.value('text_data_b11b0885f9'), encoding='utf-8')
    progress(_ptp_config.value('text_data_313fa78d58'))
    print(json.dumps({'previews': copies, 'modified_sample_glyphs': {key: row['modified_sample_glyphs_only'] for key, row in audits.items()}, 'profiles': {'current': result['current_horizontal_profiles'], **{key: row['horizontal_profiles'] for key, row in audits.items()}}, 'preview_approved': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
