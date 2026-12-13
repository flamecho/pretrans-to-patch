"""Revise only the ten-character dialogue DDS sample; preserve all earlier outputs."""
from __future__ import annotations
import _ptp_source_config_b7539fcd08 as _ptp_config
import copy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import struct
import sys
WORK = Path(_ptp_config.value('input_9ce277517f'))
sys.path.insert(0, str(WORK))
import native_font_preview as native
from PIL import Image, ImageDraw, ImageFont
REPORT = native.REPORT
PREVIEWS = native.PREVIEWS
REVISION = 'r2-bold700'

def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')

def progress(message):
    line = f'\n- {now()}《数乱digit》：{message}\n'
    for path in (REPORT / '进度.md', Path(_ptp_config.value('input_f1e86163ee'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(line)

def compose(profile, source, previous, bold):
    heading = ImageFont.truetype(_ptp_config.value('input_e2ac8895e1'), 28)
    label = ImageFont.truetype(_ptp_config.value('input_e2ac8895e1'), 21)
    small = ImageFont.truetype(_ptp_config.value('input_e2ac8895e1'), 18)
    cell = profile['cell']
    canvas = Image.new('RGB', (1380, 900), (38, 42, 48))
    draw = ImageDraw.Draw(canvas)
    draw.text((28, 18), '数乱digit · 正文加粗版 · 原生字库十字对比', font=heading, fill='#fff2d1')
    draw.text((28, 62), f'相同十字：{native.SAMPLES}    按从上到下的顺序比较', font=label, fill='white')
    draw.text((28, 100), '原版 → 上一版思源宋体 Regular 400 → 新版思源宋体 Bold 700', font=label, fill='#b9d8f7')
    draw.text((28, 138), '字号、基线、字距、深色外描边保持；仅将正文改为字体自带的粗体字重。', font=label, fill='#d4d9df')
    draw.text((28, 183), '字库存储像素 1:1（各行均从实际 DDS 字库读取）', font=label, fill='white')
    rows = [(230, source, '原版字库'), (352, previous, '上一版 Regular 400'), (474, bold, '本次 Bold 700')]
    for y, glyphs, title in rows:
        draw.text((28, y + 28), title, font=label, fill='white')
        for i, character in enumerate(native.SAMPLES):
            tile = glyphs[character]
            canvas.paste(tile, (260 + i * cell, y), tile)
            draw.text((260 + i * cell + cell // 2, y + cell + 4), character, font=small, anchor='mt', fill='#9eaab7')
    draw.text((28, 601), '按映射表 36×36 逻辑字格缩小对比（不代表已验证的屏幕显示比例）', font=label, fill='white')
    logical = cell // 2
    for y, glyphs, title in [(648, source, '原版'), (705, previous, '上一版 Regular 400'), (762, bold, '本次 Bold 700')]:
        draw.text((28, y + 8), title, font=label, fill='white')
        for i, character in enumerate(native.SAMPLES):
            tile = glyphs[character].resize((logical, logical), Image.Resampling.BILINEAR)
            canvas.paste(tile, (260 + i * logical, y), tile)
    draw.text((28, 851), '隔离字库样本 CPU 预览；候选已写入 DDS 并重读，非实机截图。完整字库与新补丁尚未制作。', font=small, fill='#c1cad4')
    output = PREVIEWS / f'ten-glyph-dialogue-20261206-{REVISION}.png'
    canvas.save(output)
    strip = Image.new('RGB', (cell * 20 + 40, 630), (38, 42, 48))
    sd = ImageDraw.Draw(strip)
    for y, glyphs, title in [(40, source, '原版 DDS'), (245, previous, '上一版 Regular 400'), (450, bold, '本次 Bold 700 · DDS 回读')]:
        sd.text((20, y - 32), title, font=label, fill='white')
        for i, character in enumerate(native.SAMPLES):
            tile = glyphs[character].resize((cell * 2, cell * 2), Image.Resampling.NEAREST)
            strip.paste(tile, (20 + i * cell * 2, y), tile)
    enlarged = PREVIEWS / f'ten-glyph-dialogue-{REVISION}-2x.png'
    strip.save(enlarged)
    return (output, enlarged)

def main():
    progress(_ptp_config.value('text_data_a850fae8a3'))
    previous_manifest_path = REPORT / 'font-preview-manifest.json'
    original_manifest_bytes = previous_manifest_path.read_bytes()
    previous_manifest = json.loads(original_manifest_bytes)
    original_profile = next((p for p in previous_manifest['profiles'] if p['id'] == 'dialogue'))
    profile = {k: copy.deepcopy(original_profile[k]) for k in native.PROFILES[0]}
    profile.update(font='SourceHanSerifSC-Bold.otf', weight=700, face_zh='思源宋体 Bold 700')
    geometry = copy.deepcopy(original_profile['raster'])
    geometry['calibration'] = 'Fixed geometry from Regular400 preview; no recalibration or font-size reduction'
    assert (geometry['em'], geometry['x'], geometry['baseline']) == (47, 12.25, 53.5)
    assert profile['outline_radius'] == 3.5 and profile['embolden_radius'] == 0
    rows_path = WORK / f"original_{profile['map']}"
    map_bytes = rows_path.read_bytes()
    rows = native.read_rows(rows_path)
    original_path = WORK / f"original_{profile['atlas']}"
    raw = original_path.read_bytes()
    assert native.sha(raw) == original_profile['source_atlas_sha256']
    assert raw[:4] == b'DDS ' and raw[84:88] == b'DXT5'
    assert struct.unpack_from('<II', raw, 12) == (8192, 8192)
    old_preview_path = Path(original_profile['sample_atlas_path'])
    old_preview_bytes = old_preview_path.read_bytes()
    assert native.sha(old_preview_bytes) == original_profile['sample_atlas_sha256']
    source = native.decode_from_atlas(raw, profile, rows)
    previous = native.decode_from_atlas(old_preview_bytes, profile, rows)
    rendered = native.raster(native.SHARED / profile['font'], profile['cell'], geometry['em'], geometry['x'], geometry['baseline'], profile['outline_radius'], profile['outline_rgb'], profile['embolden_radius'])
    baked, tile_hashes = native.patch_atlas(raw, profile, rows, rendered)
    atlas_path = WORK / f"preview_{REVISION}_{profile['atlas']}"
    assert not atlas_path.exists(), 'Revision already exists: inspect the saved manifest instead of overwriting'
    atlas_path.write_bytes(baked)
    written = atlas_path.read_bytes()
    assert written == baked
    decoded = native.decode_from_atlas(written, profile, rows)
    samples = {}
    for character in native.SAMPLES:
        record = rows[native.key(character)]
        rect = native.rectangle(record)
        x0, y0, x1, y1 = rect
        blocks = bytearray()
        for y in range(y0 // 4, y1 // 4):
            offset = 128 + (y * (native.ATLAS_SIZE // 4) + x0 // 4) * 16
            blocks += written[offset:offset + (x1 - x0) * 4]
        assert native.sha(blocks) == tile_hashes[character]
        independent = native.decode_bc3_tile(blocks, profile['cell'], profile['cell'])
        max_difference = max((abs(a - b) for a, b in zip(independent.tobytes(), decoded[character].tobytes(), strict=True)))
        assert max_difference <= 3
        assert native.sha(previous[character].tobytes()) == original_profile['samples'][character]['candidate_rgba_sha256']
        regular_fill = sum(native.fill_mask(previous[character]).getdata()) / 255
        bold_fill = sum(native.fill_mask(decoded[character]).getdata()) / 255
        assert bold_fill > regular_fill, (character, regular_fill, bold_fill)
        ink_box = native.bbox(decoded[character].getchannel('A'), 8)
        assert ink_box and 0 < ink_box[0] < ink_box[2] < profile['cell'] and (0 < ink_box[1] < ink_box[3] < profile['cell'])
        samples[character] = {'native_map_record_hex': record.hex(), 'native_map_record_sha256': native.sha(record), 'native_uv_rectangle': rect, 'original_rgba_sha256': native.sha(source[character].tobytes()), 'candidate_rgba_sha256': native.sha(decoded[character].tobytes()), 'candidate_bc3_sha256': tile_hashes[character], 'previous_regular_rgba_sha256': native.sha(previous[character].tobytes()), 'candidate_ink_bbox': ink_box, 'independent_bc3_max_channel_difference': max_difference, 'previous_regular_white_fill_area': regular_fill, 'candidate_white_fill_area': bold_fill, 'white_fill_area_ratio': bold_fill / regular_fill}
    required = set((WORK / 'required_characters.txt').read_text('utf-8').rstrip('\n'))
    font_info = native.font_metadata(native.SHARED / profile['font'], required)
    assert font_info['weight'] == 700
    assert not set(font_info['missing_required']) - {'�'}
    if '�' in font_info['missing_required']:
        font_info['known_corrupt_baseline_codepoints'] = ['U+FFFD']
        font_info['note'] = 'Two corrupted baseline messages are pending source-based wording repair; no font fallback or text rewrite in preview.'
    image_path, enlarged_path = compose(profile, source, previous, decoded)
    revised_profile = {**profile, 'sample': native.SAMPLES, 'raster': geometry, 'revision': REVISION, 'source_atlas_sha256': native.sha(raw), 'sample_atlas_path': str(atlas_path), 'sample_atlas_sha256': native.sha(written), 'font_metadata': font_info, 'native_map_preserved': True, 'all_non_sample_bc3_bytes_preserved': True, 'preview': str(image_path), 'preview_2x': str(enlarged_path), 'samples': samples}
    revised_manifest = copy.deepcopy(previous_manifest)
    revised_manifest.update(revision=REVISION, recorded_at=now(), status='DIALOGUE_BOLD_NATIVE_DDS_PREVIEW_READY_AWAITING_USER_APPROVAL', supersedes_manifest=str(previous_manifest_path), supersedes_manifest_sha256=native.sha(original_manifest_bytes), user_request='正文加粗', approval_received=False)
    revised_manifest['profiles'] = [revised_profile if p['id'] == 'dialogue' else p for p in revised_manifest['profiles']]
    manifest_path = REPORT / f'font-preview-manifest-{REVISION}.json'
    assert not manifest_path.exists()
    native.save(manifest_path, revised_manifest)
    assert rows_path.read_bytes() == map_bytes
    assert native.sha(original_path.read_bytes()) == original_profile['source_atlas_sha256']
    assert native.sha(old_preview_path.read_bytes()) == original_profile['sample_atlas_sha256']
    assert previous_manifest_path.read_bytes() == original_manifest_bytes
    density_ratio = sum((s['candidate_white_fill_area'] for s in samples.values())) / sum((s['previous_regular_white_fill_area'] for s in samples.values()))
    progress(f'正文Bold700十字实际DDS样本已写入并重读，独立BC3逐字交叉校验通过；十字白色笔画面积合计为原Regular400预览的{density_ratio:.2f}倍，字号/基线/映射/描边未变，无样本裁切。新版预览{image_path}；其他三款方案与旧补丁保留，等待用户确认。')
    print(json.dumps({'status': revised_manifest['status'], 'manifest': str(manifest_path), 'preview': str(image_path), 'preview_2x': str(enlarged_path), 'font': profile['face_zh'], 'raster': geometry, 'white_fill_area_ratio': round(density_ratio, 3), 'new_patch_produced': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
