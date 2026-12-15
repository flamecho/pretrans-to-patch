"""Bake only ten approved-comparison candidates; never write a patch archive."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import hashlib
import json
from pathlib import Path
import sys
WORK = Path(__file__).resolve().parent
ROOT = WORK.parent
REPORT = ROOT / '解析报告/[NS-JP]猛獣使いと王子様_补译字体排版_20261205'
FONTS = ROOT / 'resources/fonts/MoujuFlowerSnow_candidates_20261205'
SKILL = Path(_ptp_config.value('input_fd6ce9dd68'))
sys.path[:0] = [str(ROOT / '_tmp_digit_py/Lib/site-packages'), str(ROOT / 'tools'), str(SKILL)]
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
from bws_ffu_font import UF, read_uf, write_uf, utf8key
from _lib.indexed_uf import decode_glyph
from _lib.indexed_uf_raster import bake_glyph_round
SAMPLE = '花雪王子月夜国語心夢'
assert len(SAMPLE) == 10
SPECS = _ptp_config.value('specs_2877389e71')

def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def metrics(image):
    a = np.asarray(image)
    mask = (a[:, :, 0] > 160) & (a[:, :, 3] > 120)
    yy, xx = np.where(mask)
    return {'cell': list(image.size), 'solid_pixels': int(mask.sum()), 'fill_bounds': [int(xx.min()), int(yy.min()), int(xx.max()) + 1, int(yy.max()) + 1] if len(xx) else None, 'rgba_sha256': hashlib.sha256(image.tobytes()).hexdigest()}

def panel(name, spec, original, candidate, destination=None):
    ui_path = _ptp_config.value('input_d261d975d8')
    ui = ImageFont.truetype(ui_path, 25)
    small = ImageFont.truetype(ui_path, 20)
    title = ImageFont.truetype(ui_path, 32)
    maxw = max((decode_glyph(original, c).width for c in SAMPLE))
    maxh = max((decode_glyph(original, c).height for c in SAMPLE))
    step = maxw * 2 + 16
    width = max(1580, 250 + 10 * step + 35)
    row_gap = maxh + 28
    enlarged_start = 185 + row_gap * 2 + 45
    height = enlarged_start + 2 * (maxh * 2 + 40) + 45
    image = Image.new('RGB', (width, height), '#18212c')
    draw = ImageDraw.Draw(image)
    draw.text((30, 22), '猛獣使いと王子様 Flower & Snow｜' + name, font=title, fill='#f6f7fa')
    draw.text((30, 78), spec['description'], font=ui, fill='#bce4fd')
    draw.text((30, 120), '十列逐字对应；原版与候选均从实际 FFU 字形记录独立解码，使用原版调色板。', font=small, fill='#cad2dc')
    for index, c in enumerate(SAMPLE):
        x = 250 + index * step
        draw.text((x + 5, 154), f'{index + 1:02d}  {c}', font=small, fill='#a5bad3')
    rows = [('原版｜字库原尺寸', original, 185, 1), ('候选｜字库原尺寸', candidate, 185 + row_gap, 1), ('原版｜2倍放大', original, enlarged_start, 2), ('候选｜2倍放大', candidate, enlarged_start + maxh * 2 + 40, 2)]
    for label, blob, y, scale in rows:
        draw.text((28, y + 4), label, font=small, fill='#f2f4f8')
        for index, c in enumerate(SAMPLE):
            glyph = decode_glyph(blob, c)
            if scale != 1:
                glyph = glyph.resize((glyph.width * scale, glyph.height * scale), Image.Resampling.NEAREST)
            x = 250 + index * step
            layer = Image.new('RGBA', glyph.size, (0, 0, 0, 0))
            layer.alpha_composite(glyph)
            image.paste(layer, (x, y), layer)
    draw.text((30, height - 35), '静态 CPU 字库预览；存储像素不等于屏幕字号，未运行游戏。仅制作十字样本，尚未制作补丁。', font=small, fill='#b4c4d8')
    dest = destination or REPORT / f"十字对比_{name.removesuffix('.ffu')}_20261205.png"
    image.save(dest)
    return dest

def main():
    sample_dir = WORK / 'preview-ffu'
    sample_dir.mkdir(exist_ok=True)
    proof = {'sample': SAMPLE, 'mode': 'ten-glyph preview only', 'runtime_tested': False, 'fonts': {}}
    repertoire_file = REPORT / '字形预检候选集合.json'
    repertoire = set(json.loads(repertoire_file.read_text('utf-8'))['characters']) if repertoire_file.exists() else set(SAMPLE)
    for name, spec in SPECS.items():
        source_path = WORK / 'source/members/SYSTEM.cpk/window/font' / name
        original = source_path.read_bytes()
        face = read_uf(original)
        native = UF(face.header, face.prefix, face.footer, list(face.glyphs), dict(face.mapping))
        font_path = FONTS / spec['font']
        with TTFont(font_path) as tt:
            cmap = tt.getBestCmap()
            assert tt['OS/2'].usWeightClass == spec['weight']
            assert all((ord(c) in cmap for c in SAMPLE))
            missing = ''.join(sorted((c for c in repertoire if ord(c) not in cmap)))
        palette = [tuple(face.prefix[8 + i * 4:12 + i * 4]) for i in range(16)]
        for c in SAMPLE:
            index = native.mapping[utf8key(c)]
            width, height, _ = native.glyphs[index]
            pixels = bake_glyph_round(c, font_path, width, height, palette, raster_size=spec['raster_size'], baseline=spec['baseline'], embolden=spec['embolden'], outline=spec['outline'], centering='advance', supersample=4)
            native.glyphs[index] = (width, height, pixels)
        payload = write_uf(native)
        output = sample_dir / name
        with output.open('xb') as stream:
            stream.write(payload)
        check = read_uf(output.read_bytes())
        assert write_uf(check) == payload
        assert check.mapping == face.mapping and check.prefix == face.prefix and (check.footer == face.footer)
        replaced = {face.mapping[utf8key(c)] for c in SAMPLE}
        assert all((a == b for i, (a, b) in enumerate(zip(face.glyphs, check.glyphs, strict=True)) if i not in replaced))
        for c in SAMPLE:
            assert decode_glyph(original, c).size == decode_glyph(payload, c).size
        preview = panel(name, spec, original, payload)
        proof['fonts'][name] = {'spec': spec, 'original_sha256': fingerprint(source_path), 'sample_ffu': str(output), 'sample_ffu_sha256': fingerprint(output), 'font_file': str(font_path), 'font_file_sha256': fingerprint(font_path), 'preview': str(preview), 'cmap_preflight_count': len(repertoire), 'cmap_missing_from_preflight': missing, 'preflight_scope': 'superset of baseline typed string arguments; includes internal fields, not a visible-text completion claim', 'characters': {c: {'original': metrics(decode_glyph(original, c)), 'candidate': metrics(decode_glyph(payload, c)), 'native_record_sha256': hashlib.sha256(check.glyphs[check.mapping[utf8key(c)]][2]).hexdigest()} for c in SAMPLE}}
        print('PREVIEW', preview, 'SAMPLE COUNT', len(replaced), 'PREFLIGHT MISSING', len(missing), flush=True)
    with (REPORT / '十字预览字形核验.json').open('x', encoding='utf-8') as stream:
        json.dump(proof, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
if __name__ == '__main__':
    main()
