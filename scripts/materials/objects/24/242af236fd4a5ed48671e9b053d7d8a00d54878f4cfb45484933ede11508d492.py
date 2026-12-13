from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e929e94767 as _ptp_config
import json
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
AUDIT = Path(__file__).resolve().parent
WORK = AUDIT.parent
OUT = WORK / 'preview' / 'user_selected_font_preview_20261203_r2'
ASSETS = AUDIT / 'font_candidates' / 'user_selected_20261203'
SHARED = Path(_ptp_config.value('input_7cf91facd5'))
WENYUAN = AUDIT / 'font_candidates' / 'WenYuanFonts_v1.110' / 'ttf'
sys.path.insert(0, str(AUDIT))
import build_font_similarity_matrix as matrix
CHARS = '彩雪晴明和泉道式神字'
SIMPLIFIED_PROBE = '简体中文测试汉字满'
matrix.CHARS = CHARS
matrix.OUT = OUT
matrix.SAMPLES = OUT / 'samples'
matrix.READBACK = OUT / 'readback'
matrix.SOURCE_LABELS = _ptp_config.value('matrix_339e289631')
matrix.FACES = {'hei_300': ASSETS / 'LXGW975HeiSC-300W.ttf', 'hei_400': ASSETS / 'LXGW975HeiSC-400W.ttf', 'hei_500': ASSETS / 'LXGW975HeiSC-500W.ttf', 'hei_700': ASSETS / 'LXGW975HeiSC-700W.ttf', 'yuan_400': ASSETS / 'LXGW975YuanSC-400W.ttf', 'yuan_500': ASSETS / 'LXGW975YuanSC-500W.ttf', 'yuan_700': ASSETS / 'LXGW975YuanSC-700W.ttf', 'wenkai_light': SHARED / 'LXGWWenKai-Light.ttf', 'wenkai_regular': SHARED / 'LXGWWenKai-Regular.ttf', 'wenkai_medium': SHARED / 'LXGWWenKai-Medium.ttf', 'nano_mingwen': ASSETS / 'NanoMyongWenFangSong-v1.11.ttf', 'wenyuan_round_regular': WENYUAN / 'WenYuanRoundedSC-Regular.ttf'}
matrix.LICENSES = _ptp_config.value('matrix_3d454ebbae')

def profile(source: int, label: str, face: str, candidate: str) -> dict:
    return {'source': source, 'label': label, 'face': face, 'candidate': candidate, 'weight': None, 'bold': 0.125}
matrix.PROFILES = [profile(0, 'キアロ', 'hei_300', '霞鹜975黑 300W'), profile(0, 'キアロ', 'hei_400', '霞鹜975黑 400W'), profile(0, 'キアロ', 'hei_500', '霞鹜975黑 500W'), profile(1, 'クレー', 'wenkai_light', '霞鹜文楷 Light'), profile(1, 'クレー', 'wenkai_regular', '霞鹜文楷 Regular'), profile(1, 'クレー', 'wenkai_medium', '霞鹜文楷 Medium'), profile(2, 'スーラ', 'yuan_400', '霞鹜975圆体 400W'), profile(2, 'スーラ', 'yuan_500', '霞鹜975圆体 500W'), profile(2, 'スーラ', 'yuan_700', '霞鹜975圆体 700W'), profile(3, '筑紫', 'hei_400', '霞鹜975黑 400W'), profile(3, '筑紫', 'hei_500', '霞鹜975黑 500W'), profile(3, '筑紫', 'hei_700', '霞鹜975黑 700W'), profile(4, 'わかばやまと', 'hei_300', '霞鹜975黑 300W'), profile(4, 'わかばやまと', 'hei_400', '霞鹜975黑 400W'), profile(4, 'わかばやまと', 'hei_500', '霞鹜975黑 500W'), profile(5, 'ライラ', 'nano_mingwen', '纳米民文仿宋 Regular v1.11')]

def render_pair(canvas: Image.Image, y: int, first: Image.Image, second: Image.Image, label_font: ImageFont.FreeTypeFont) -> None:
    draw = ImageDraw.Draw(canvas)
    draw.text((281, y + 28), '0', font=label_font, fill='#f4c978')
    draw.text((940, y + 28), '1', font=label_font, fill='#f4c978')
    for x, strip in ((307, first), (966, second)):
        enlarged = strip.resize((strip.width * 3, strip.height * 3), Image.Resampling.NEAREST)
        canvas.paste(enlarged, (x, y + 4), enlarged)

def comparison_sheet(manifest: list[dict]) -> Path:
    row_height = 94
    group_gap = 16
    group_heights = [52 + row_height * (1 + sum((item['source_index'] == source_index for item in manifest))) for source_index in range(6)]
    width = 1630
    height = 150 + sum(group_heights) + group_gap * 5
    image = Image.new('RGB', (width, height), '#151c26')
    draw = ImageDraw.Draw(image)
    title_font = ImageFont.truetype(str(SHARED / 'LXGWWenKai-Regular.ttf'), 29)
    normal_font = ImageFont.truetype(str(SHARED / 'LXGWWenKai-Regular.ttf'), 19)
    row_font = ImageFont.truetype(str(SHARED / 'LXGWWenKai-Regular.ttf'), 17)
    small_font = ImageFont.truetype(str(SHARED / 'LXGWWenKai-Regular.ttf'), 15)
    draw.text((24, 16), '雅恋 PSP 原版字库与用户指定字体：十字实字对照', font=title_font, fill='#f4f5f7')
    draw.text((24, 58), f'同一组十字：{CHARS}\u3000\u3000按原版 16px 字格烘焙；每行并列显示字库变体 0 / 1', font=normal_font, fill='#c4d2e5')
    draw.text((24, 92), '候选已编译为 PSP CI4 字库并独立读回；字号、字面和字重按原字库校准。此图只作预览，尚未写入游戏。', font=small_font, fill='#9faec2')
    y = 136
    for source_index, source_label in enumerate(matrix.SOURCE_LABELS):
        entries = [item for item in manifest if item['source_index'] == source_index]
        group_height = group_heights[source_index]
        draw.rounded_rectangle((14, y, width - 14, y + group_height - 4), radius=9, fill='#202b3b')
        draw.text((27, y + 8), f'{source_index}. 原字体：{source_label}', font=normal_font, fill='#f0f2f4')
        row_y = y + 48
        original_0 = matrix.glyph_line(matrix.SOURCE, f'textfont{source_index}_{matrix.SAMPLE_SIZE}_0')
        original_1 = matrix.glyph_line(matrix.SOURCE, f'textfont{source_index}_{matrix.SAMPLE_SIZE}_1')
        draw.text((30, row_y + 33), '原版', font=row_font, fill='#aebed3')
        render_pair(image, row_y, original_0, original_1, small_font)
        row_y += row_height
        for entry in entries:
            sample_names = [sample['name'] for sample in entry['candidate_samples']]
            first = matrix.glyph_line(matrix.READBACK, sample_names[0])
            second = matrix.glyph_line(matrix.READBACK, sample_names[1])
            draw.text((30, row_y + 33), entry['candidate'], font=row_font, fill='#e2c9a0')
            render_pair(image, row_y, first, second, small_font)
            row_y += row_height
        y += group_height + group_gap
    output = OUT / '用户指定字体_原版与PSP字库实读回十字对比_16px.png'
    image.save(output)
    return output

def glyph_coverage_report() -> dict:
    required_sample = set(CHARS)
    simplified_probe = set(SIMPLIFIED_PROBE)
    entries = []
    for face, path in matrix.FACES.items():
        font = TTFont(path, lazy=True)
        codepoints = font.getBestCmap() or {}
        available = {chr(codepoint) for codepoint, glyph in codepoints.items() if glyph != '.notdef'}
        entries.append({'face': face, 'file': str(path), 'preview_sample_missing': sorted(required_sample - available), 'simplified_probe_missing': sorted(simplified_probe - available), 'cmap_codepoint_count': len(codepoints)})
        font.close()
    report = {'sample': CHARS, 'sample_character_count': len(CHARS), 'simplified_probe': SIMPLIFIED_PROBE, 'font_faces': entries, 'preview_sample_pass': all((not item['preview_sample_missing'] for item in entries)), 'scope_note': 'This is a ten-glyph preview preflight, not full translated-text coverage. The full Chinese translation corpus must be checked before a production font bake.'}
    path = AUDIT / 'user_selected_font_glyph_coverage_20261203.json'
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return report

def glyph_line(folder: Path, name: str) -> Image.Image:
    tree, pages = matrix.read_font(folder, name)
    line = Image.new('RGBA', (len(CHARS) * (matrix.SAMPLE_SIZE + 3) + 12, matrix.SAMPLE_SIZE + 12))
    pen_x = 6.0
    for char in CHARS:
        glyph, bitmap = matrix.extract_glyph(tree, pages, char)
        top = round(4 - float(glyph['a']))
        if top < 0 or top + bitmap.height > line.height:
            raise ValueError(f'Readback preview would clip {name}/{char}')
        line.alpha_composite(bitmap, (round(pen_x), top))
        pen_x += float(glyph['width']) + 3
    return line

def main() -> None:
    missing = [str(path) for path in matrix.FACES.values() if not path.is_file()]
    if missing:
        raise FileNotFoundError('字体文件缺失：\n' + '\n'.join(missing))
    coverage = glyph_coverage_report()
    print(f"Ten-glyph coverage: {('PASS' if coverage['preview_sample_pass'] else 'MISSING')}", flush=True)
    for face in coverage['font_faces']:
        if face['preview_sample_missing']:
            print(f"Missing from {face['face']}: " + ''.join(face['preview_sample_missing']), flush=True)
    if '--coverage-only' in sys.argv:
        return
    if not coverage['preview_sample_pass']:
        raise RuntimeError('A selected font is missing one or more preview glyphs.')
    matrix.glyph_line = glyph_line
    matrix.comparison_sheet = comparison_sheet
    matrix.main()
if __name__ == '__main__':
    main()
