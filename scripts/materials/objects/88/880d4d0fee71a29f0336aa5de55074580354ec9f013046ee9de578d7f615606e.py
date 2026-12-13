"""A-family revision: add native grayscale outline, retain prior previews.

Only small font samples are written. No full font or installable patch is built.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_55908fe685 as _ptp_config
import datetime
import json
import shutil
import unicodedata
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from native_font import NativeFont, WORK
from make_font_preview import FONTS, LABEL_FONT, RASTER_BASELINE, RASTER_EM, SAMPLE, SUPERSAMPLE, TEN, native_sample, render_line, save_json, sha
OUT = WORK / 'preview/font_v2_A_outline'
REPORT = Path(_ptp_config.value('input_8715de7e46'))
OUTLINE_RADIUS = 1.5
OUTLINE_LEVEL = 128
RETAIN_PUNCTUATION = {c for c in SAMPLE if unicodedata.category(c)[0] in 'PS'}
MASK_AUDIT = {}

def outlined_raster(font, char, width, height):
    s, pad = (SUPERSAMPLE, 16)
    size = ((width + pad * 2) * s, (height + pad * 2) * s)
    fill, expanded = (Image.new('L', size), Image.new('L', size))
    origin = (pad * s, (pad + RASTER_BASELINE) * s)
    ImageDraw.Draw(fill).text(origin, char, font=font, anchor='ls', fill=255)
    ImageDraw.Draw(expanded).text(origin, char, font=font, anchor='ls', fill=255, stroke_width=round(OUTLINE_RADIUS * s), stroke_fill=255)
    downsize = (width + pad * 2, height + pad * 2)
    fill = fill.resize(downsize, Image.Resampling.LANCZOS).point(lambda v: 0 if v <= 2 else v)
    expanded = expanded.resize(downsize, Image.Resampling.LANCZOS).point(lambda v: 0 if v <= 2 else v)
    f = np.asarray(fill, dtype=np.int32)
    e = np.maximum(np.asarray(expanded, dtype=np.int32), f)
    ring = e - f
    combined = np.minimum(255, f + (ring * OUTLINE_LEVEL + 127) // 255).astype(np.uint8)
    image = Image.fromarray(combined)
    bounds = image.getbbox()
    assert bounds is not None
    left, top, right, bottom = (bounds[0] - pad, bounds[1] - pad, bounds[2] - pad, bounds[3] - pad)
    assert top >= 0 and bottom <= height, (char, 'outline vertical clipping', (left, top, right, bottom))
    glyph_width = right - left
    assert glyph_width <= width and -128 <= left <= 127, (char, 'outline horizontal clipping', glyph_width)
    assert np.array_equal(combined[f == 255], f[f == 255].astype(np.uint8))
    assert np.any((f == 0) & (combined > 0)), (char, 'missing outer ring')
    mask = Image.new('L', (width, height))
    mask.paste(image.crop((pad + left, pad, pad + right, pad + height)), (0, 0))
    MASK_AUDIT[char] = {'fill_sha256': sha(fill.tobytes()), 'expanded_sha256': sha(expanded.tobytes()), 'combined_sha256': sha(image.tobytes()), 'unpacked_bounds': [left, top, right, bottom], 'opaque_body_unchanged': True, 'outer_only_pixels': int(((f == 0) & (combined > 0)).sum())}
    return (mask, left, glyph_width)

def board(original, plain, outlined):
    image = Image.new('RGB', (1220, 1040), '#f4f1eb')
    draw = ImageDraw.Draw(image)
    head = ImageFont.truetype(LABEL_FONT, 27)
    label = ImageFont.truetype(LABEL_FONT, 19)
    small = ImageFont.truetype(LABEL_FONT, 17)
    draw.text((30, 20), 'A 方案修订｜加上接近原版的浅灰细描边', font=head, fill='#272432')
    draw.text((30, 65), '同一组十字：月夜心思人物世界之花  ·  三行均从实际 BFFNT 字库回读', font=label, fill='#55505d')
    draw.text((30, 97), '保留思源宋体 Bold 700、字号、共同基线及字距；仅在字形外侧添加半强度灰阶描边。', font=small, fill='#55505d')
    rows = [('原版｜游戏粗明朝体', original), ('上版 A｜未加外描边', plain), ('本次 A｜浅灰细描边', outlined)]
    y = 147
    for title, font in rows:
        draw.text((32, y + 5), title, font=label, fill='#302d38')
        sample = render_line(font, TEN, '#fffaf3', '#383340')
        image.paste(sample, (375, y))
        large = sample.resize((sample.width * 2, sample.height * 2), Image.Resampling.NEAREST)
        image.paste(large, (175, y + 88))
        draw.text((32, y + 133), '两倍放大', font=small, fill='#68616e')
        y += 255
    draw.text((30, 929), '本次描边：字库原始像素约 1.5px；英数字及标点保留原版字形和已有描边。', font=label, fill='#302d38')
    draw.text((30, 968), '字形由原生 BC4 样本独立解码后合成，深色背景用于对比；这是 CPU 预览，未进行游戏实测。', font=small, fill='#68616e')
    image.save(OUT / 'A_浅色描边_十字对比.png')
    detail = Image.new('RGB', (1220, 530), '#f4f1eb')
    d = ImageDraw.Draw(detail)
    d.text((25, 20), 'A 描边修订｜姓名、标点与数字检查', font=head, fill='#272432')
    for j, (title, font) in enumerate(rows):
        y = 80 + j * 140
        d.text((25, y), title, font=label, fill='#302d38')
        detail.paste(render_line(font, '立花夏美綺龍千影雪之丞', '#fffaf3', '#383340'), (405, y - 10))
        detail.paste(render_line(font, '！？…，。「」0123456789Agjy', '#fffaf3', '#383340'), (405, y + 50))
    detail.save(OUT / 'A_浅色描边_姓名标点检查.png')

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    previous_audit = json.loads((WORK / 'preview/font_v1/字体预览核验.json').read_text(encoding='utf-8'))
    original_path = WORK / 'original/effective/members/font.nxonnx32.jaJP.bea/font/main.bffnt'
    original = NativeFont(original_path.read_bytes())
    assert sha(original.data) == '0913f0ac02087c8e0a7d8483ba6a393a9292ad0d9092e9e6608d94677c7f0e72'
    plain = NativeFont((WORK / 'preview/font_v1/candidate_A_sample_only.bffnt').read_bytes())
    assert sha(plain.data) == previous_audit['samples']['A']['sha256']
    font_path = FONTS / 'SourceHanSerifSC-Bold.otf'
    expected_source = next((r for r in previous_audit['font_sources']['records'] if r['file'].endswith('SourceHanSerifSC-Bold.otf')))
    assert sha(font_path.read_bytes()) == expected_source['sha256']
    outlined, audit = native_sample(original, OUT / 'candidate_A_outline_sample_only.bffnt', font_path, rasterizer=outlined_raster, retain_native=RETAIN_PUNCTUATION)
    retained = [c for c in SAMPLE if c.isascii() or c in RETAIN_PUNCTUATION]
    for c in retained:
        i = outlined.cmap[c]
        assert outlined.glyph(c).tobytes() == original.glyph(c).tobytes(), (c, 'retained glyph changed')
        assert outlined.metrics[i] == original.metrics[i]
    for c in SAMPLE:
        i = outlined.cmap[c]
        box = outlined.glyph(c).getbbox()
        assert box and box[2] <= outlined.metrics[i][1], (c, 'quad width clipping')
        assert outlined.metrics[i][2] == original.metrics[i][2]
    assert (original.width, original.height, original.ascent, original.baseline, original.cell_w, original.cell_h) == (outlined.width, outlined.height, outlined.ascent, outlined.baseline, outlined.cell_w, outlined.cell_h)
    board(original, plain, outlined)
    timestamp = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec='seconds')
    audit.update({'font_candidate': 'A', 'family_and_weight_approved_by_user': True, 'user_request': 'A 原字体有浅色描边 加一下', 'revision': 'font_v2_A_outline', 'extra_outline': {'radius_native_pixels': OUTLINE_RADIUS, 'gray_level': OUTLINE_LEVEL, 'method': 'FreeType rounded outer stroke, separate fill/expanded masks, single-channel native coverage'}, 'raw_mask_audit': MASK_AUDIT, 'original_native_punctuation_retained_exact': sorted(RETAIN_PUNCTUATION), 'all_retained_sample_glyphs_and_metrics_equal': True, 'retained_sample_count': len(retained), 'all_samples_fit_native_cell_and_quad': True, 'source_font_sha256': sha(font_path.read_bytes()), 'previous_A_sample_sha256': sha(plain.data), 'timestamp': timestamp, 'runtime_tested': False, 'outline_appearance_approved': False, 'patch_produced': False})
    save_json(OUT / 'A_浅色描边_核验.json', audit)
    copied = []
    target_root = REPORT / '字体预览' / 'v2_A浅色描边'
    target_root.mkdir(parents=True, exist_ok=True)
    for name in ('A_浅色描边_十字对比.png', 'A_浅色描边_姓名标点检查.png', 'A_浅色描边_核验.json'):
        target = target_root / name
        shutil.copy2(OUT / name, target)
        assert (OUT / name).read_bytes() == target.read_bytes()
        copied.append({'path': str(target), 'sha256': sha(target.read_bytes())})
    for path in (WORK / 'intake/project.json', REPORT / '项目状态.json'):
        state = json.loads(path.read_text(encoding='utf-8'))
        state.setdefault('preview_history', []).append({'revision': 'v1', 'files': state.get('preview_files', [])})
        state.update({'last_update': timestamp, 'stage': 'A_selected_outline_preview_ready', 'font_candidate_selected': 'A', 'font_family_weight_approved': True, 'outline_requested_by_user': True, 'outline_radius_native_pixels': OUTLINE_RADIUS, 'outline_gray_level': OUTLINE_LEVEL, 'outline_appearance_approved': False, 'font_preview_approved': False, 'preview_files': copied, 'patch_produced': False, 'runtime_tested': False})
        if state.get('pending'):
            state['pending'][0] = 'A selected by user; revised requested outline preview ready for visual confirmation'
        save_json(path, state)
    note = f"# A方案浅色描边修订\n\n- 时间：{timestamp}{_ptp_config.value('text_data_cc4dd54c4e')}{OUTLINE_RADIUS}px，灰阶{OUTLINE_LEVEL}{_ptp_config.value('text_data_0f589549e6')}{len(retained)}{_ptp_config.value('text_data_f7ae2a73cb')}"
    (REPORT / 'A方案浅色描边修订.md').write_text(note, encoding='utf-8')
    with Path(_ptp_config.value('input_7c4fc59c8e')).open('a', encoding='utf-8') as f:
        f.write(f"\n- {timestamp}{_ptp_config.value('text_data_0b9da51102')}{len(retained)}种原英数字/标点样本像素与度量逐项相等。原版/旧A/新A十字对比及核验已归档，未制作正式补丁，runtime_tested:false。\n")
    print(json.dumps({'preview': str(OUT / 'A_浅色描边_十字对比.png'), 'retained_samples': len(retained), 'outlined_samples': len(MASK_AUDIT), 'sample_sha256': audit['sha256'], 'copies': copied, 'patch_produced': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
