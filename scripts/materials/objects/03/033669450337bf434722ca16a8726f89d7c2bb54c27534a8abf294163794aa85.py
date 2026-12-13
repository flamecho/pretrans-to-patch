"""Bake small, native BC4 font samples, reopen, and build approval images.

This is a sample-only operation. No LayeredFS, complete font, or patch package
is generated. Original game resources and donor SQLite remain unchanged.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_9da5457026 as _ptp_config
import hashlib
import json
import math
import shutil
import struct
from pathlib import Path
import numpy as np
import texture2ddecoder
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
from native_font import NativeFont, WORK
OUT = WORK / 'preview' / 'font_v1'
SHARED = Path(_ptp_config.value('input_b15cef4470'))
FONTS = SHARED / 'Koyoi_Kiryu_NS_candidates_20261207'
TEN = '月夜心思人物世界之花'
EXTRA = '立花夏美綺龍千影雪之丞！？…，。「」0123456789Agjy'
SAMPLE = ''.join(dict.fromkeys(TEN + EXTRA))
LABEL_FONT = _ptp_config.value('input_ed3ee68dd5')
RASTER_EM = 50
RASTER_BASELINE = 47
SUPERSAMPLE = 8

def sha(data):
    return hashlib.sha256(data).hexdigest()

def save_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def font_sources():
    """Compare downloaded shared fonts with this run's official Git tree."""
    tree = json.loads((WORK / 'intake/source_han_serif_tree.json').read_text(encoding='utf-8'))
    entries = {x['path']: x for x in tree['tree']}
    FONTS.mkdir(parents=True, exist_ok=True)
    records = []
    for name in ('LICENSE.txt', 'SourceHanSerifSC-Bold.otf', 'SourceHanSerifSC-SemiBold.otf'):
        source = SHARED / 'source-han-serif' / name
        target = FONTS / name
        data = source.read_bytes()
        blob = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\x00' + data).hexdigest()
        publisher = name if name == 'LICENSE.txt' else 'OTF/SimplifiedChinese/' + name
        assert entries[publisher]['sha'] == blob
        if target.exists():
            assert target.read_bytes() == data
        else:
            shutil.copy2(source, target)
        records.append({'file': str(target), 'bytes': len(data), 'sha256': sha(data), 'official_git_blob': blob, 'publisher_path': publisher, 'reuse_existing_verified_download': True})
    result = {'family': 'Source Han Serif SC / 思源宋体', 'version': '2.003', 'license': 'SIL Open Font License 1.1', 'research_date': '2026-12-07', 'source': 'https://github.com/adobe-fonts/source-han-serif/tree/release', 'official_release_tree': tree['sha'], 'records': records}
    save_json(FONTS / '来源核验.json', result)
    return result

def raster(font, char, width, height):
    s = SUPERSAMPLE
    padding = 16
    canvas = Image.new('L', ((width + padding * 2) * s, (height + padding * 2) * s))
    ImageDraw.Draw(canvas).text((padding * s, (padding + RASTER_BASELINE) * s), char, font=font, anchor='ls', fill=255)
    canvas = canvas.resize((width + padding * 2, height + padding * 2), Image.Resampling.LANCZOS)
    canvas = canvas.point(lambda v: 0 if v <= 2 else v)
    bbox = canvas.getbbox()
    assert bbox is not None, f'blank required sample: {char}'
    left, top, right, bottom = (bbox[0] - padding, bbox[1] - padding, bbox[2] - padding, bbox[3] - padding)
    assert top >= 0 and bottom <= height, (char, 'vertical clipping', (left, top, right, bottom))
    glyph_w = right - left
    assert glyph_w <= width and -128 <= left <= 127
    mask = Image.new('L', (width, height))
    mask.paste(canvas.crop((padding + left, padding, padding + right, padding + height)), (0, 0))
    return (mask, left, glyph_w)

def bc4_palette(hi, lo, mode):
    n = len(hi)
    palette = np.empty((n, 8), np.int32)
    palette[:, 0], palette[:, 1] = (hi, lo)
    if mode == 8:
        for i in range(1, 7):
            palette[:, i + 1] = ((7 - i) * hi + i * lo) // 7
    else:
        for i in range(1, 5):
            palette[:, i + 1] = ((5 - i) * hi + i * lo) // 5
        palette[:, 6], palette[:, 7] = (0, 255)
    return palette

def encode_blocks(pixels):
    """Choose BC4 endpoint modes by decoded squared error, not nibble alpha."""
    v = pixels.astype(np.int32)
    high, low = (v.max(axis=1), v.min(axis=1))
    candidates = []
    for mode in (8, 6):
        if mode == 8:
            a, b = (high.copy(), low.copy())
            a = np.maximum(a, np.minimum(b + 1, 255))
            b = np.minimum(b, a - 1)
        else:
            interior_low = np.where(v == 0, 255, v).min(axis=1)
            interior_hi = np.where(v == 255, 0, v).max(axis=1)
            a, b = (np.minimum(interior_low, interior_hi), np.maximum(interior_low, interior_hi))
        palette = bc4_palette(a, b, mode)
        distances = (v[:, :, None] - palette[:, None, :]) ** 2
        codes = distances.argmin(axis=2).astype(np.uint64)
        error = np.take_along_axis(distances, codes[:, :, None].astype(np.int64), axis=2).sum(axis=(1, 2))
        bits = (codes << 3 * np.arange(16, dtype=np.uint64)).sum(axis=1)
        encoded = np.empty((len(v), 8), dtype=np.uint8)
        encoded[:, 0], encoded[:, 1] = (a, b)
        for i in range(6):
            encoded[:, i + 2] = (bits >> 8 * i & 255).astype(np.uint8)
        candidates.append((error, encoded))
    chosen = np.where((candidates[1][0] < candidates[0][0])[:, None], candidates[1][1], candidates[0][1])
    return chosen

def independent_decode(blocks):
    """Scalar readback independent of the vector encoder and C extension."""
    result = bytearray()
    for block in blocks:
        a, b = (int(block[0]), int(block[1]))
        if a > b:
            table = [a, b] + [((7 - j) * a + j * b) // 7 for j in range(1, 7)]
        else:
            table = [a, b] + [((5 - j) * a + j * b) // 5 for j in range(1, 5)] + [0, 255]
        bits = int.from_bytes(bytes(block[2:]), 'little')
        result.extend((table[bits >> 3 * i & 7] for i in range(16)))
    return np.frombuffer(result, np.uint8).reshape(-1, 16)

def native_sample(original, path, font_path, rasterizer=None, retain_native=None):
    font = ImageFont.truetype(str(font_path), RASTER_EM * SUPERSAMPLE)
    rasterizer = raster if rasterizer is None else rasterizer
    retain_native = set() if retain_native is None else set(retain_native)
    masks, metrics = ({}, {})
    for c in SAMPLE:
        assert c in original.cmap
        if c.isascii() or c in retain_native:
            masks[c] = original.glyph(c).copy()
            metrics[c] = original.metrics[original.cmap[c]]
        else:
            mask, left, glyph_w = rasterizer(font, c, original.cell_w, original.cell_h)
            masks[c] = mask
            metrics[c] = (left, glyph_w, original.metrics[original.cmap[c]][2])
    data = bytearray(original.data)
    f = original.blocks[0][1]
    cwdh = struct.unpack_from('<I', data, f + 24)[0] - 8
    while cwdh >= 0:
        first, last, nxt = struct.unpack_from('<HHI', data, cwdh + 8)
        for c, m in metrics.items():
            index = original.cmap[c]
            if first <= index <= last:
                struct.pack_into('<bBB', data, cwdh + 16 + (index - first) * 3, *m)
        cwdh = nxt - 8
    layers = {}
    for c, mask in masks.items():
        index = original.cmap[c]
        layer, slot = divmod(index, original.cols * original.rows)
        if layer not in layers:
            layers[layer] = original.sheet(layer).copy()
        y, x = divmod(slot, original.cols)
        layers[layer].paste(mask, (1 + x * (original.cell_w + 1), 1 + y * (original.cell_h + 1)))
    proofs = []
    for layer, image in sorted(layers.items()):
        logical = np.asarray(image)
        storage = logical[::-1].copy()
        blocks = storage.reshape(original.tex_h // 4, 4, original.tex_w // 4, 4).transpose(0, 2, 1, 3).reshape(-1, 16)
        original_storage = np.asarray(original.sheet(layer))[::-1].copy()
        old_blocks = original_storage.reshape(original.tex_h // 4, 4, original.tex_w // 4, 4).transpose(0, 2, 1, 3).reshape(-1, 16)
        dirty = np.any(blocks != old_blocks, axis=1)
        if not dirty.any():
            proofs.append({'layer': layer, 'changed_blocks': 0, 'original_layer_retained_exact': True})
            continue
        encoded = encode_blocks(blocks[dirty])
        scalar = independent_decode(encoded)
        extension = np.frombuffer(texture2ddecoder.decode_bc4(encoded.tobytes(), 4 * len(encoded), 4), np.uint8)
        extension = extension.reshape(4, len(encoded), 4, 4)[:, :, :, 2].transpose(1, 0, 2).reshape(-1, 16)
        assert np.array_equal(scalar, extension)
        offsets = original.offsets.reshape(-1)[dirty]
        native = original.bntx_off + original.pixel_off + layer * original.layer_size
        for off, packed in zip(offsets, encoded):
            data[native + int(off):native + int(off) + 8] = packed.tobytes()
        proofs.append({'layer': layer, 'changed_blocks': int(dirty.sum()), 'mean_absolute_bc4_error': float(np.abs(blocks[dirty] - scalar.astype(np.int32)).mean()), 'independent_scalar_vs_extension_equal': True})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    reopened = NativeFont(path.read_bytes())
    assert reopened.cmap == original.cmap
    approved = {}
    for c in SAMPLE:
        index = reopened.cmap[c]
        assert reopened.metrics[index] == metrics[c]
        assert reopened.glyph(c).getbbox()
        approved[c] = {'index': index, 'native_metric': list(metrics[c]), 'raster_mask_sha256': sha(masks[c].tobytes()), 'readback_mask_sha256': sha(reopened.glyph(c).tobytes()), 'readback_bbox': reopened.glyph(c).getbbox()}
    return (reopened, {'file': str(path), 'sha256': sha(data), 'sample_chars': SAMPLE, 'raster_em': RASTER_EM, 'raster_baseline': RASTER_BASELINE, 'supersample': SUPERSAMPLE, 'synthetic_bold': False, 'extra_outline': 0, 'retained_native_ascii': [c for c in SAMPLE if c.isascii()], 'retained_native_additional': sorted(retain_native), 'retained_ascii_design': 'Retail serif Latin/digits retain their exact glyphs, baseline and advances', 'original_cjk_advance_preserved': True, 'glyphs': approved, 'bc4': proofs})

def render_line(font, text, color, background, scale=1):
    positions = []
    pen, minimum, maximum = (0, 0, 0)
    for c in text:
        index = font.cmap[c]
        left, width, advance = font.metrics[index]
        positions.append((pen + left, c))
        minimum = min(minimum, pen + left)
        maximum = max(maximum, pen + left + width, pen + advance)
        pen += advance
    image = Image.new('RGB', (maximum - minimum + 12, font.cell_h + 12), background)
    for x, c in positions:
        mask = font.glyph(c)
        image.paste(color, (x - minimum + 6, 6), mask)
    if scale != 1:
        image = image.resize((round(image.width * scale), round(image.height * scale)), Image.Resampling.LANCZOS)
    return image

def make_board(original, candidates):
    image = Image.new('RGB', (1220, 1050), '#f4f1eb')
    draw = ImageDraw.Draw(image)
    head = ImageFont.truetype(LABEL_FONT, 27)
    label = ImageFont.truetype(LABEL_FONT, 19)
    small = ImageFont.truetype(LABEL_FONT, 17)
    draw.text((32, 22), '今宵、妖しい口づけを｜原版与中文候选字库对比', font=head, fill='#272432')
    draw.text((32, 66), '同一组十字：月夜心思人物世界之花  ·  原版与候选均从原生 BFFNT 字库回读', font=label, fill='#55505d')
    draw.text((32, 96), '字格 56×60，原版字宽与控件字号保留；下方分别展示字库原始像素及两倍放大。', font=small, fill='#55505d')
    rows = [('原版｜粗明朝体（游戏日文字库）', original), ('A 推荐｜思源宋体 Bold 700', candidates['A']), ('B 备选｜思源宋体 SemiBold 600', candidates['B'])]
    y = 145
    for title, font in rows:
        draw.text((34, y), title, font=label, fill='#302d38')
        line = render_line(font, TEN, '#fffaf3', '#383340')
        image.paste(line, (375, y - 5))
        line2 = render_line(font, TEN, '#fffaf3', '#383340')
        line2 = line2.resize((line2.width * 2, line2.height * 2), Image.Resampling.NEAREST)
        image.paste(line2, (180, y + 83))
        draw.text((34, y + 126), '两倍放大', font=small, fill='#68616e')
        y += 255
    draw.text((32, 918), '建议 A：接近原版粗明朝体；B 稍轻。中文替换，英数字保留原字形；不额外加粗或描边。', font=label, fill='#302d38')
    draw.text((32, 953), '这是字库像素的 CPU 对比预览，背景仅为便于观察；未启动游戏，不是实机截图。', font=small, fill='#68616e')
    draw.text((32, 984), '正文、名札、选项、菜单按原有各自字号使用同一字库；正式制作须等待本次确认。', font=small, fill='#68616e')
    image.save(OUT / '十字字体对比.png')
    detail = Image.new('RGB', (1210, 535), '#f4f1eb')
    d = ImageDraw.Draw(detail)
    d.text((25, 20), '附加检查｜姓名、标点与数字（原生样本字库回读）', font=head, fill='#272432')
    for j, (title, font) in enumerate(rows):
        y = 80 + j * 140
        d.text((25, y), title, font=label, fill='#302d38')
        line = render_line(font, '立花夏美綺龍千影雪之丞', '#fffaf3', '#383340')
        detail.paste(line, (410, y - 10))
        line = render_line(font, '！？…，。「」0123456789Agjy', '#fffaf3', '#383340')
        detail.paste(line, (410, y + 51))
    detail.save(OUT / '姓名标点数字检查.png')

def main():
    assert len(TEN) == 10
    OUT.mkdir(parents=True, exist_ok=True)
    sources = font_sources()
    original = NativeFont((WORK / 'original/effective/members/font.nxonnx32.jaJP.bea/font/main.bffnt').read_bytes())
    correction = {'donor_id': 17326, 'source': '妖１「全て任せることで、自ら考える事を投げ出していました」', 'before': '妖１「把所有事都交给他，放弃了自�己思考」', 'after': '妖１「把所有事都交给他，放弃了自己思考」', 'affected_extracted_lines': [19777, 19960], 'reviewer': 'current model', 'reason': '译库自己一词中混入U+FFFD替代字符，依据日文自ら考える校正'}
    save_json(WORK / 'analysis/text_corrections_preflight.json', [correction])
    required = set()
    applied = 0
    for line in (WORK / 'analysis/display_inventory/donor_candidate_matches.jsonl').open(encoding='utf-8'):
        row = json.loads(line)
        target = row['target']
        if row['donor_id'] == correction['donor_id']:
            assert row['source'] == correction['source'] and target == correction['before']
            target = correction['after']
            applied += 1
        assert '�' not in target
        required.update((c for c in target if not c.isspace()))
    assert applied == 2
    faces, audits, coverage = ({}, {}, [])
    for label, weight in (('A', 'Bold'), ('B', 'SemiBold')):
        path = FONTS / f'SourceHanSerifSC-{weight}.otf'
        font = TTFont(path)
        cmap = font.getBestCmap()
        missing = [c for c in sorted(required) if ord(c) not in cmap or cmap[ord(c)] == '.notdef']
        original_missing = [c for c in original.cmap if ord(c) not in cmap]
        assert not missing and (not original_missing)
        coverage.append({'candidate': label, 'weight': font['OS/2'].usWeightClass, 'current_candidate_chars': len(required), 'missing': missing, 'original_7111_mappings_missing': original_missing, 'final_text_frozen': False, 'ui_supplementary_review_pending': True})
        faces[label], audits[label] = native_sample(original, OUT / f'candidate_{label}_sample_only.bffnt', path)
    make_board(original, faces)
    save_json(OUT / '字体预览核验.json', {'ten_char_sample': TEN, 'font_sources': sources, 'coverage': coverage, 'samples': audits, 'original': original.summary(), 'rendering': 'native BFFNT BC4 samples reopened; CPU alpha composite; not runtime screenshot', 'font_preview_approved': False, 'patch_produced': False, 'runtime_tested': False})
    print(json.dumps({'preview': str(OUT / '十字字体对比.png'), 'coverage': coverage, 'sample_only': True, 'patch_produced': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
