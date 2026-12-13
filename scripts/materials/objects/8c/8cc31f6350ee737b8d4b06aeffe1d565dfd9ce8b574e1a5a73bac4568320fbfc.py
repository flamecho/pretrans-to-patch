"""CPU compositing from the actual final packaged-font representation."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json
from PIL import Image, ImageDraw, ImageFont
from make_font_preview import LABEL_FONT, TEN, render_line
from native_font import NativeFont
from project_io import WORK, REPORT, progress, save_json, sha
from wrap_text import Metrics

def main():
    font = NativeFont((WORK / 'build/font/main.bffnt').read_bytes())
    metrics = Metrics(font)
    rows = {r['line']: r for s in (WORK / 'analysis/layout/wrapped_final.jsonl').open(encoding='utf-8') if (r := json.loads(s))}
    selected = [(4509, False), (7721, True), (12770, False), (48759, True)]
    canvas = Image.new('RGB', (1480, 1700), '#f4f1eb')
    draw = ImageDraw.Draw(canvas)
    heading = ImageFont.truetype(LABEL_FONT, 27)
    label = ImageFont.truetype(LABEL_FONT, 19)
    draw.text((30, 20), '正式字库与软换行回读｜CPU排版核验，非游戏截图', font=heading, fill='#272432')
    draw.text((30, 66), '已批准 A：思源宋体SC Bold700 · 50px栅格 · 1.5px浅边 · 共同基线47', font=label, fill='#55505d')
    canvas.paste(render_line(font, TEN, '#fffaf3', '#383340'), (36, 105))
    evidence = []
    y = 200
    for line, custom in selected:
        r = rows[line]
        text = r['wrapped_body']
        for macro, target in (('#NAME[1]', '春夏秋冬夜' if custom else '立花'), ('#NAME[2]', '春夏秋冬夜' if custom else '夏美')):
            text = text.replace(macro, target)
        draw.text((32, y), f"记录{line}｜{('五字自定义姓名' if custom else '默认姓名')}｜原生框1270×299、字距0、行距60", font=label, fill='#302d38')
        y += 36
        draw.rectangle((35, y, 1305, y + 299), fill='#383340', outline='#a99cac', width=1)
        for j, part in enumerate(text.split('\n')):
            pen = 40
            previous = None
            for c in part:
                if previous:
                    pen += metrics.kern.get((previous, c), 0)
                left, width, advance = font.metrics[font.cmap[c]]
                canvas.paste('#fffaf3', (round(pen + left), y + 10 + j * font.line_feed), font.glyph(c))
                pen += advance
                previous = c
        evidence.append({'line': line, 'text': text, 'five_character_name': custom, 'line_widths': [metrics.width(s) for s in text.split('\n')]})
        y += 330
    path = REPORT / '排版核验_正式字库.png'
    canvas.save(path)
    save_json(REPORT / '排版核验_正式字库.json', {'image': str(path), 'image_sha256': sha(path.read_bytes()), 'font_sha256': sha(font.data), 'runtime_tested': False, 'records': evidence})
    progress('正式字库CPU排版预览已归档：含完整句、短语修订和五字自定义姓名；图像仅用于静态字形/边界核验，未启动游戏。')
    print(path)
if __name__ == '__main__':
    main()
