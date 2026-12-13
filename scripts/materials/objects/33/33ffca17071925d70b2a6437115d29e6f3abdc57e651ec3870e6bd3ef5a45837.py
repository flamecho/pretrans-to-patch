"""Render final native glyphs at proven message coordinates; not a game screenshot."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_6ea5c80753 as _ptp_config
import json
from pathlib import Path
import re
import sys
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK / 'pydeps'))
from PIL import Image, ImageDraw, ImageFont
from build_resources import read_pack
from inspect_native import unpack_lzss
from native_font import read_gim, inspect_lfd
from intake import REPORT

def main():
    packed = (WORK / 'build/resources_v1/FONT.BIN').read_bytes()
    members = {r['name']: unpack_lzss(packed[r['offset']:r['offset'] + r['size']]) for r in read_pack(packed)}
    font = inspect_lfd(members['MIDDLE.HFD'])
    pages = [read_gim(members[f'MIDDLE_{i:02d}.GIM'])[0] for i in range(font['pages'])]
    mapping = json.loads((WORK / 'glyph_map.json').read_text('utf-8'))
    advances = json.loads((WORK / 'native_advances.json').read_text('utf-8'))
    rows = json.loads((WORK / 'translation_layout.json').read_text('utf-8'))['records']
    caption_face = ImageFont.truetype(str(Path(_ptp_config.value('input_f7fafbfc1b'))), 18)
    samples = []
    for mode, count in [('ADV', 3), ('COMMANDER', 3), ('NOVEL', 9)]:
        candidates = [r for r in rows if r['modes'] == [mode] and len(r['metrics']) == count and ('@S' not in r['target_wrapped'])]
        row = max(candidates, key=lambda r: sum((v['advance_worst_name'] for v in r['metrics'])))
        samples.append(row)
    canvas = Image.new('RGB', (1000, 1840), '#e9edf1')
    painter = ImageDraw.Draw(canvas)
    painter.text((20, 8), '最终资源回读排版示意（非游戏截图；字号和坐标按原生参数）', fill='#172134', font=caption_face)
    evidence = []
    for i, row in enumerate(samples):
        mode = row['modes'][0]
        x, y = {'ADV': (114, 206), 'COMMANDER': (147, 202), 'NOVEL': (69, 24)}[mode]
        panel = Image.new('RGBA', (480, 272), '#24324a')
        for number, metric in enumerate(row['metrics']):
            cursor = x
            text = metric['text'].replace('@Vs00', '麻黄').replace('@Vs01', '晶')
            for char in text:
                if char == ' ':
                    cursor += advances[char]
                    continue
                entry = mapping[char]
                page, left, middle, right, a, b, c, d = font['records'][entry['glyph_id']]
                glyph = pages[page].crop((a, b, c, d))
                panel.alpha_composite(glyph, (cursor + left, y + number * 20))
                cursor += advances[char]
        top = 46 + i * 590
        painter.text((20, top), f'{mode}\u3000原生字库 16px / 行距 20px', fill='#172134', font=caption_face)
        canvas.paste(panel.convert('RGB').resize((960, 544), Image.Resampling.NEAREST), (20, top + 28))
        evidence.append({'file': row['file'], 'pool_offset': row['pool_offset'], 'mode': mode, 'text': row['target_wrapped']})
    output = REPORT / '字体预览/最终资源排版回读_v1.png'
    canvas.save(output)
    (REPORT / '字体预览/最终资源排版回读_v1.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2), 'utf-8')
    print(output)
if __name__ == '__main__':
    main()
