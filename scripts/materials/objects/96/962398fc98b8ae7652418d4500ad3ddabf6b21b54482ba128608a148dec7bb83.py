"""Read-only PVF/OTF specimen rendering, never modifies installed fonts or the game."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ff35f8a523 as _ptp_config
import hashlib
import json
import sys
from pathlib import Path
W = Path(__file__).resolve().parent
sys.path.insert(0, str(W / 'pydeps'))
sys.stdout.reconfigure(encoding='utf-8')
import freetype
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
OUT = Path(_ptp_config.value('input_645d2ab2f7'))
OUT.mkdir(parents=True, exist_ok=True)
SAMPLE = '世界生命心音未来少年'
assert len(SAMPLE) == 10
FONTS = {'original': Path(_ptp_config.value('input_8756f10d93')), 'regular': Path(_ptp_config.value('input_1895f2fb18')), 'medium': Path(_ptp_config.value('input_001b18e85a'))}
UI = _ptp_config.value('input_4eb902aa71')

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def render(path, point_size, text=SAMPLE):
    face = freetype.Face(str(path))
    face.set_char_size(point_size * 64, point_size * 64, 128, 128)
    canvas = Image.new('L', (int(len(text) * (point_size * 128 / 72 + 8) + 24), 62))
    pen_26_6 = 8 * 64
    baseline = 43
    glyphs = []
    for c in text:
        idx = face.get_char_index(ord(c))
        assert idx, (str(path), c)
        face.load_glyph(idx, freetype.FT_LOAD_DEFAULT | freetype.FT_LOAD_NO_BITMAP)
        face.glyph.render(freetype.FT_RENDER_MODE_NORMAL)
        g = face.glyph
        bm = g.bitmap
        raw = bytes(bm.buffer)
        mask = Image.frombytes('L', (abs(bm.pitch), bm.rows), raw)
        mask = mask.crop((0, 0, bm.width, bm.rows))
        x = pen_26_6 // 64 + g.bitmap_left
        y = baseline - g.bitmap_top
        assert 0 <= y and y + bm.rows <= canvas.height
        canvas.paste(mask, (x, y))
        glyphs.append(dict(character=c, codepoint=f'U+{ord(c):04X}', glyph_index=idx, width=bm.width, height=bm.rows, left=g.bitmap_left, top=g.bitmap_top, advance_26_6=g.advance.x, raster_sha256=hashlib.sha256(mask.tobytes()).hexdigest()))
        pen_26_6 = int(pen_26_6 + g.advance.x + 1.8 * 64)
    return (canvas.crop((0, 0, pen_26_6 // 64 + 10, 62)), glyphs)

def colorize(mask, foreground, background):
    fg = Image.new('RGB', mask.size, foreground)
    bg = Image.new('RGB', mask.size, background)
    return Image.composite(fg, bg, mask)

def main():
    required_all = set((W / 'required_characters_preflight.txt').read_text('utf-8'))
    required = {c for c in required_all if c.isprintable()}
    report = dict(sample=SAMPLE, sample_count=len(SAMPLE), dpi=128, extra_advance_px=1.8, render_mode='FreeType grayscale normal, no bitmap', synthetic_bold_px=0, outline_px=0, runtime_tested=False, caveat='Actual local PVF outlines and candidate CFF outlines; CPU specimen, not a game/GPU screenshot. Sony PVF and host FreeType hinting can differ.', required_preflight_count=len(required), coverage_is_final=False, faces={}, specimens=[])
    for key, path in FONTS.items():
        f = TTFont(path)
        cm = f.getBestCmap()
        missing = ''.join(sorted((c for c in required if ord(c) not in cm)))
        report['faces'][key] = dict(path=str(path), sha256=digest(path), postscript=f['name'].getDebugName(6), weight=f['OS/2'].usWeightClass, cmap_count=len(cm), missing_count=len(missing), missing=missing)
        f.close()
    title_font = ImageFont.truetype(UI, 26)
    small_font = ImageFont.truetype(UI, 19)
    sheet = Image.new('RGB', (1180, 1170), '#f1f3f5')
    d = ImageDraw.Draw(sheet)
    d.text((32, 20), 'SRX Rev. / PSV  字体十字对比（静态 CPU 预览）', font=title_font, fill='#172b3a')
    d.text((32, 61), '原版实际 PVF 字形 → 中文候选字体；样字相同；保留原字号、字距与颜色', font=small_font, fill='#3e5363')
    d.text((32, 92), '十字：' + SAMPLE + '    /    放大区为原始栅格的 3 倍近邻放大', font=small_font, fill='#3e5363')
    y = 138
    labels = {'original': '原版：SCE Matisse JPN / M（jpn1.pvf）', 'regular': '拟用中文：思源宋体 Regular / 400', 'medium': '比较候选：思源宋体 Medium / 500'}
    for size, keys in [(16, ['original', 'regular']), (18, ['original', 'regular'])]:
        for key in keys:
            mask, glyphs = render(FONTS[key], size)
            stem = f'{key}_{size}pt'
            mask.save(OUT / f'{stem}_mask.png')
            report['specimens'].append(dict(face=key, point_size=size, effective_em_px=size * 128 / 72, mask_sha256=digest(OUT / f'{stem}_mask.png'), glyphs=glyphs))
            d.rounded_rectangle((22, y, 1158, y + 221), 10, fill='white')
            d.text((38, y + 9), f'{labels[key]}  |  {size} pt @ 128 dpi', font=small_font, fill='#172b3a')
            dark = colorize(mask, '#404040', '#ffffff')
            sheet.paste(dark, (42, y + 41))
            crop = dark.crop((0, 10, dark.width, 49))
            sheet.paste(crop.resize((crop.width * 3, crop.height * 3), Image.Resampling.NEAREST), (42, y + 99))
            y += 234
    d.text((32, y + 3), '预检：3,837 字符（含空格），中文候选缺字 0；最终补译完成后再次全量核验。', font=small_font, fill='#334f60')
    d.text((32, y + 35), '不增加加粗或描边；此图使用实际字体轮廓，未启动游戏，非实机截图。', font=small_font, fill='#334f60')
    sheet.save(OUT / '原版与思源宋体_十字对比.png')
    report['proposed_face'] = 'regular'
    report['approval_status'] = 'pending'
    report['weight_rationale'] = 'Regular has closer apparent stem density than Medium at original sizes; numerical weight labels are not visually equivalent across these families.'
    (OUT / '预览与覆盖报告.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), 'utf-8')
    print(json.dumps({'preview': str(OUT / '原版与思源宋体_十字对比.png'), 'required': len(required), 'coverage': {k: v['missing_count'] for k, v in report['faces'].items()}}, ensure_ascii=False))
if __name__ == '__main__':
    main()
