from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e929e94767 as _ptp_config
import json
import sys
from pathlib import Path
sys.path.insert(0, _ptp_config.value('input_4577b72487'))
from PIL import Image, ImageDraw, ImageFont
AUDIT = Path(__file__).resolve().parent
WORK = AUDIT.parent
SOURCE = WORK / 'plain' / 'font_psb'
SCRATCH = WORK / 'scratch_wenyuan_preview_20261204_r11'
OUT = WORK / 'preview' / 'wenyuan_20261204_r9'
SHARED = Path(_ptp_config.value('input_50bae51a38'))
CHARS = '彩雪晴明和泉道式神字'
sys.path.insert(0, str(AUDIT))
import build_user_selected_font_preview as selected_preview

def make_rows() -> list[tuple[str, Image.Image]]:
    matrix = selected_preview.matrix
    matrix.SAMPLE_SIZE = 24
    matrix.CHARS = CHARS
    rows = []
    for slot in (2, 5):
        for variant in (0, 1):
            resource = f'textfont{slot}_24_{variant}'
            report_path = SCRATCH / resource / 'resource_build_report.json'
            report = json.loads(report_path.read_text(encoding='utf-8'))
            if report.get('status') != 'PASS' or report.get('required_character_count') != 10:
                raise RuntimeError(f'PSP build/readback did not pass: {report_path}')
            original = selected_preview.glyph_line(SOURCE, resource)
            translated = selected_preview.glyph_line(SCRATCH / resource / 'readback', resource)
            if original.size != translated.size:
                raise RuntimeError(f'Comparison strips differ in size for {resource}: {original.size} vs {translated.size}')
            rows.extend([(f'{slot}号字库\u3000变体{variant}\u3000原版', original), (f'{slot}号字库\u3000变体{variant}\u3000文渊圆体', translated)])
    return rows

def make_sheet(rows: list[tuple[str, Image.Image]], scale: int) -> Image.Image:
    left = 300
    top = 52
    gap = 12 if scale == 1 else 16
    row_height = 48 if scale == 1 else rows[0][1].height * scale + 10
    width = left + rows[0][1].width * scale + 24
    height = top + len(rows) * row_height + 4 * gap + 20
    image = Image.new('RGB', (width, height), '#202a38')
    draw = ImageDraw.Draw(image)
    title_font = ImageFont.truetype(str(SHARED / 'LXGWWenKai-Regular.ttf'), 22 if scale == 1 else 25)
    row_font = ImageFont.truetype(str(SHARED / 'LXGWWenKai-Regular.ttf'), 16 if scale == 1 else 19)
    zoom_note = '原尺寸（24px字格）' if scale == 1 else f'原始PSP字库读回图，最近邻放大{scale}倍'
    draw.text((22, 12), f'文渊圆体与原版字库十字对照\u3000{zoom_note}', font=title_font, fill='#f3f5f8')
    y = top
    for label, strip in rows:
        draw.text((22, y + 3), label, font=row_font, fill='#e9ce9b')
        shown = strip.resize((strip.width * scale, strip.height * scale), Image.Resampling.NEAREST)
        image.paste(shown, (left, y), shown)
        y += row_height
        if label.endswith('文渊圆体'):
            y += gap
    return image

def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = make_rows()
    for scale, filename in ((1, '文渊圆体_2与5号字库_十字原尺寸对照.png'), (6, '文渊圆体_2与5号字库_十字放大像素对照.png')):
        image = make_sheet(rows, scale)
        image.save(OUT / filename)
        print(OUT / filename)
if __name__ == '__main__':
    main()
