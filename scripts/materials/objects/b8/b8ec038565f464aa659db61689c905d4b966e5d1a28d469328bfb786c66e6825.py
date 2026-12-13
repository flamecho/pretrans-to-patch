"""Ten-glyph comparisons using actual embedded outline-font data.

Static FreeType previews at native component sizes, never game screenshots.
No final font baking, resource replacement or release packaging is performed.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_895dfa7731 as _ptp_config
from pathlib import Path
import hashlib
import json
import io
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
WORK = Path(__file__).resolve().parent
FONTS = Path(_ptp_config.value('input_74141b883c'))
OUT = WORK / 'font_previews'
SAMPLE = '少女王子物語夢愛希望'
SIMPLIFIED = '少女王子物语梦爱希望'
assert len(SAMPLE) == len(SIMPLIFIED) == 10
BG = '#fbf8f2'
INK = '#323232'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def face(path, size):
    return ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.BASIC)

def label(draw, xy, text, size=22, fill='#2b3948'):
    draw.text(xy, text, font=face(FONTS / 'SourceHanSansSC-Regular.otf', size), fill=fill)

def strip(path, size=32, text=SAMPLE, grid=False):
    font = face(path, size)
    image = Image.new('RGB', (size * 10 + 24, size + 24), BG)
    draw = ImageDraw.Draw(image)
    baseline = size + 4
    if grid:
        for x in range(11):
            draw.line((12 + x * size, 4, 12 + x * size, size + 16), fill='#e0e4e8')
        draw.line((12, baseline, 12 + 10 * size, baseline), fill='#c9d3dd')
    draw.text((12, baseline), text, font=font, fill=INK, anchor='ls', stroke_width=0)
    return image

def main():
    OUT.mkdir(exist_ok=True)
    report = json.loads((WORK / 'font_inventory.json').read_text(encoding='utf-8'))
    originals = {}
    for record in report['faces'].values():
        name = record['names']['6'][0]
        originals[name.rsplit('-', 1)[1]] = Path(record['file'])
    pairs = [('L', 'Light'), ('M', 'Regular'), ('B', 'Bold'), ('EB', 'Heavy')]
    records = []
    for key, weight in pairs:
        original = originals[key]
        target = FONTS / f'SourceHanSansSC-{weight}.otf'
        for path in (original, target):
            cmap = TTFont(path).getBestCmap()
            assert all((ord(char) in cmap for char in SAMPLE)), path
        native_a, native_b = (strip(original), strip(target))
        picture = Image.new('RGB', (1320, 660), '#edf1f4')
        draw = ImageDraw.Draw(picture)
        label(draw, (30, 20), f'原 NewRodin {key}  →  思源黑体 SC {weight}', 30)
        label(draw, (30, 65), '相同十字 / 同 32 字号 / 共用基线 / 无额外加粗与描边', 22)
        label(draw, (30, 116), f'原版 · 游戏内嵌 NewRodin {key}', 22)
        picture.paste(native_a, (500, 102))
        label(draw, (30, 184), f'候选 · 思源黑体 {weight}', 22)
        picture.paste(native_b, (500, 170))
        label(draw, (30, 251), '原版放大 3×', 22)
        picture.paste(native_a.resize((native_a.width * 3, native_a.height * 3), Image.Resampling.NEAREST), (245, 252))
        label(draw, (30, 430), '候选放大 3×', 22)
        picture.paste(native_b.resize((native_b.width * 3, native_b.height * 3), Image.Resampling.NEAREST), (245, 431))
        label(draw, (30, 615), '由实际嵌入字体字形静态栅格化；中性底色，非游戏截图。', 19)
        picture.save(OUT / f'{key}_{weight}_十字对比.png')
        records.append({'original_weight': key, 'candidate_weight': weight, 'sample': SAMPLE, 'original_font': str(original), 'candidate_font': str(target), 'original_font_sha256': sha(original.read_bytes()), 'candidate_font_sha256': sha(target.read_bytes()), 'font_size': 32, 'stroke_width': 0, 'synthetic_bold': False, 'baseline': 36, 'native_strip_sha256': sha(native_b.tobytes()), 'active_serialized_consumers': key == 'M', 'native_consumer_binding_not_claimed_for_other_weights': key != 'M'})
    main_view = Image.new('RGB', (1340, 1070), '#edf1f4')
    draw = ImageDraw.Draw(main_view)
    label(draw, (28, 20), '正文十字 · 原字号 32 · 字形与粗细比较', 30)
    label(draw, (28, 65), '统一十字：少女王子物語夢愛希望    原字库与候选均保留自然字宽及基线', 21)
    for i, (path, description) in enumerate(((originals['M'], '原版 NewRodin M'), (FONTS / 'SourceHanSansSC-Regular.otf', '候选 A：思源黑体 Regular'), (FONTS / 'SourceHanSansSC-Medium.otf', '候选 B：思源黑体 Medium'))):
        y = 115 + i * 275
        label(draw, (30, y), description, 25)
        native = strip(path)
        main_view.paste(native, (540, y - 10))
        main_view.paste(native.resize((native.width * 3, native.height * 3), Image.Resampling.NEAREST), (250, y + 50))
    label(draw, (30, 950), '简体字形示例（Medium；不与上方异字直接比较粗细）：', 21)
    main_view.paste(strip(FONTS / 'SourceHanSansSC-Medium.otf', text=SIMPLIFIED), (650, 935))
    label(draw, (30, 1020), '原字体来自游戏嵌入数据；按原正文大小制作静态预览，并非 Unity / 实机截图。', 20)
    main_view.save(OUT / '正文M_Regular与Medium_十字对比.png')
    summary = Image.new('RGB', (1440, 1750), '#edf1f4')
    draw = ImageDraw.Draw(summary)
    label(draw, (30, 20), '四种原字重与中文候选对应 · 每行同样十个字', 30)
    label(draw, (30, 65), '同 32 字号、放大 3×；主界面目前明确引用 M，其余三种在资源内嵌入，暂未指定用途。', 20)
    for i, (key, weight) in enumerate(pairs):
        y = 115 + i * 390
        label(draw, (30, y), f'NewRodin {key}  →  思源黑体 SC {weight}', 24)
        for j, (path, desc) in enumerate(((originals[key], '原版'), (FONTS / f'SourceHanSansSC-{weight}.otf', '候选'))):
            label(draw, (30, y + 55 + j * 180), desc, 21)
            image = strip(path)
            summary.paste(image.resize((image.width * 3, image.height * 3), Image.Resampling.NEAREST), (230, y + 40 + j * 180))
    label(draw, (30, 1705), '静态字形比较；不同界面最终沿用各自原字号，不将所有组件统一为 32。', 20)
    summary.save(OUT / '四字重_对应总览.png')
    result = {'sample': SAMPLE, 'candidate_simplified_sample': SIMPLIFIED, 'renderer': 'Pillow/FreeType BASIC, original embedded OTF and exact candidate source bytes', 'not_game_screenshot': True, 'runtime_tested': False, 'approval_pending': True, 'pairs': records, 'main_regular_alternative_sha256': sha((FONTS / 'SourceHanSansSC-Regular.otf').read_bytes())}
    (OUT / '预览记录.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'preview_dir': str(OUT), 'sample': SAMPLE, 'comparisons': len(pairs), 'pending_user_approval': True}, ensure_ascii=False))
if __name__ == '__main__':
    main()
