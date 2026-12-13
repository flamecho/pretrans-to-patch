raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_99339a0b05 as _ptp_config
from pathlib import Path
import sys
import json
import hashlib
import struct
sys.path[:0] = [str(Path(__file__).parent), _ptp_config.value('input_d81d9d1b80'), _ptp_config.value('input_a092b36d76'), _ptp_config.value('input_c7a5e74070')]
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from bws_ffu_font import read_uf, write_uf, utf8key
from _lib.indexed_uf import decode_glyph
from native_raster import bake_glyph
ROOT = Path(__file__).parent
FONTS = Path(_ptp_config.value('input_435f384343'))
SAMPLE = '天地世界光明永遠約束'
assert len(SAMPLE) == len(set(SAMPLE)) == 10
fit = json.loads((ROOT / 'candidate_fit.json').read_text(encoding='utf-8'))
chosen = [('advfont.ffu', 'GenRyuMin2JP-B.otf', '正文用字库', '源流明体 Bold'), ('sysfont.ffu', 'SourceHanSerifSC-SemiBold.otf', '系统用字库', '思源宋体 SemiBold')]
rows = []
evidence = []
out = ROOT / 'preview/approval_sample_v1'
out.mkdir(exist_ok=True)
for name, fontname, label, family in chosen:
    fitrow = next((r for r in fit if r['file'] == name))
    selected = next((r for r in fitrow['candidates'] if Path(r['font']).name == fontname))
    original_bytes = (ROOT / 'inputs' / name).read_bytes()
    current_bytes = (ROOT / 'inputs/current_fonts' / name).read_bytes()
    original = read_uf(original_bytes)
    current = read_uf(current_bytes)
    assert write_uf(original) == original_bytes
    assert write_uf(current) == current_bytes
    palette = [tuple(original_bytes[40 + 4 * i:44 + 4 * i]) for i in range(16)]
    assert current_bytes[40:104] == original_bytes[40:104]
    modified = read_uf(current_bytes)
    touched = set()
    for c in SAMPLE:
        orig_index = original.mapping[utf8key(c)]
        w, h, _ = original.glyphs[orig_index]
        index = modified.mapping[utf8key(c)]
        modified.glyphs[index] = (w, h, bake_glyph(c, selected['font'], w, h, palette, **selected['settings']))
        touched.add(index)
    candidate_bytes = write_uf(modified)
    destination = out / name
    destination.write_bytes(candidate_bytes)
    readback = read_uf(destination.read_bytes())
    assert write_uf(readback) == candidate_bytes
    assert readback.header[:16] == current.header[:16]
    assert readback.prefix == current.prefix and readback.footer == current.footer
    assert readback.mapping == current.mapping
    assert len(readback.glyphs) == len(current.glyphs)
    assert all((a == b for i, (a, b) in enumerate(zip(readback.glyphs, current.glyphs)) if i not in touched))
    assert len(touched) == 10
    original_images = [decode_glyph(original_bytes, c) for c in SAMPLE]
    new_images = [decode_glyph(destination.read_bytes(), c) for c in SAMPLE]
    assert all((a.size == b.size for a, b in zip(original_images, new_images)))
    assert all((im.getbbox() is not None for im in new_images))
    rows.append((label, family, selected['settings'], original_images, new_images))
    evidence.append(dict(file=name, label=label, family=family, font=selected['font'], font_sha256=hashlib.sha256(Path(selected['font']).read_bytes()).hexdigest(), sample=SAMPLE, replaced_glyphs=10, input_current_sha256=hashlib.sha256(current_bytes).hexdigest(), source_original_sha256=hashlib.sha256(original_bytes).hexdigest(), sample_ffu=str(destination), sample_sha256=hashlib.sha256(candidate_bytes).hexdigest(), settings=selected['settings'], storage_dimensions=[im.size for im in new_images], original_roundtrip_exact=True, current_roundtrip_exact=True, candidate_roundtrip_exact=True, current_lookup_nominal_header_prefix_footer_unchanged=True, untouched_glyphs_unchanged=True, native_cell_dimensions_restored_for_ten_samples=True, independent_decoder=True))
title = ImageFont.truetype(str(FONTS / 'LXGWWenKai-Medium.ttf'), 30)
text = ImageFont.truetype(str(FONTS / 'LXGWWenKai-Regular.ttf'), 20)
small = ImageFont.truetype(str(FONTS / 'LXGWWenKai-Regular.ttf'), 17)
canvas = Image.new('RGB', (1180, 1130), '#edf0f4')
d = ImageDraw.Draw(canvas)
d.text((26, 18), '《ピリオドキューブ》PSV · 原版与新字体十字对照', font=title, fill='#172332')
d.text((28, 65), '样字：天地世界光明永遠約束  ·  同字比较，保留日文原字形文字以便辨认差别', font=text, fill='#435269')
d.text((28, 96), '每行都由实际 FFU 字库重新读取；灰色为预览背景。图中不是游戏截图。', font=small, fill='#435269')
y = 136
for label, family, settings, originals, replacements in rows:
    d.rounded_rectangle((20, y, 1160, y + 414), radius=12, fill='white')
    d.text((36, y + 12), label + '  →  ' + family, font=text, fill='#172332')
    d.text((36, y + 43), '按原版字形尺寸和共同基线校准；保留原生显示字号、原色表、填充与描边。', font=small, fill='#435269')
    for i, images in enumerate((originals, replacements)):
        ry = y + 75 + i * 61
        d.text((38, ry + 13), '原版 1×' if i == 0 else '新字体 1×', font=small, fill='#435269')
        d.rectangle((150, ry, 1138, ry + 54), fill='#555555')
        x = 160
        for image in images:
            canvas.paste(image, (x, ry + 2), image)
            x += image.width + 4
    for i, images in enumerate((originals, replacements)):
        ry = y + 207 + i * 101
        d.text((38, ry + 23), '原版 2×' if i == 0 else '新字体 2×', font=small, fill='#435269')
        d.rectangle((150, ry, 1138, ry + 101), fill='#555555')
        x = 160
        for image in images:
            enlarged = image.resize((image.width * 2, image.height * 2), Image.Resampling.NEAREST)
            canvas.paste(enlarged, (x, ry), enlarged)
            x += enlarged.width + 7
    y += 432
d.rounded_rectangle((20, 1000, 1160, 1108), radius=12, fill='white')
d.text((36, 1010), '正文原生显示尺寸的静态采样  ·  35号 / 原位图高50 / 步长24.5px', font=small, fill='#435269')
label, family, settings, originals, replacements = rows[0]
for group, x0 in ((originals, 180), (replacements, 720)):
    d.rectangle((x0 - 8, 1043, x0 + 292, 1096), fill='#555555')
    for i, image in enumerate(group):
        resized = image.resize((round(image.width * 0.7), round(image.height * 0.7)), Image.Resampling.BILINEAR)
        canvas.paste(resized, (round(x0 + i * 24.5), 1052), resized)
d.text((38, 1052), '原版', font=small, fill='#435269')
d.text((590, 1052), '新字体', font=small, fill='#435269')
destination = ROOT / 'preview/PeriodCube_字体十字对比_v1.png'
canvas.save(destination)
report = dict(sample=SAMPLE, selection=evidence, preview=str(destination), preview_sha256=hashlib.sha256(destination.read_bytes()).hexdigest(), full_fonts_built=False, patch_modified=False, runtime_tested=False, user_approval_pending=True)
(ROOT / 'preview_approval_evidence.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(destination)
print(json.dumps(report, ensure_ascii=False), flush=True)
