"""Render final ZIP font bytes for visual QA; never start the game."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
import json
import zipfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from font_codec import render_line
LABEL_FONT = _ptp_config.value('input_00aaddf4a0')
from native_font import NativeFont
from patch_codecs import members, unpack
TEN = '三王言目春夏雪喜美月'
from project_io import REPORT, WORK, progress, save_json, sha
from wrap_text import Metrics
ROOT = WORK / 'analysis'

def main():
    release = json.loads((ROOT / 'release_candidate.json').read_text(encoding='utf-8'))
    assert sha(Path(release['path']).read_bytes()) == release['sha256']
    with zipfile.ZipFile(release['path']) as archive:
        data = archive.read('atmosphere/contents/0100C2000E08C000/romfs/Archive/font.nxonnx32.jaJP.bea')
    font = NativeFont(unpack(data, {member[0]: member for member in members(data)}['font/main.bffnt']))
    assert sha(font.data) == release['font_sha256']
    approval = json.loads(Path(_ptp_config.value('input_5f37adfdba')).read_text(encoding='utf-8'))
    approved = NativeFont(Path(approval['approved_sample_font']).read_bytes())
    current = NativeFont((WORK / 'original/effective/members/font.nxonnx32.jaJP.bea/font/main.bffnt').read_bytes())
    for c in approval['approved_sample_characters']:
        assert font.glyph(c).tobytes() == approved.glyph(c).tobytes()
        assert font.metrics[font.cmap[c]] == approved.metrics[approved.cmap[c]]
    heading = ImageFont.truetype(LABEL_FONT, 27)
    label = ImageFont.truetype(LABEL_FONT, 20)
    small = ImageFont.truetype(LABEL_FONT, 17)
    board = Image.new('RGB', (1280, 980), '#f4f1eb')
    draw = ImageDraw.Draw(board)
    draw.text((30, 20), '雅・京牙・沙门篇｜正式B字库回读', font=heading, fill='#272432')
    draw.text((30, 66), '思源宋体 Bold700 · 横画约增厚1.25px · 字号/基线/字距保持', font=label, fill='#55505d')
    for j, (title, value) in enumerate((('游戏原版', current), ('已确认 B 小样', approved), ('本篇正式 ZIP', font))):
        y = 127 + j * 255
        draw.text((30, y + 10), title, font=label, fill='#302d38')
        line = render_line(value, TEN, '#fffaf3', '#383340')
        board.paste(line, (390, y))
        board.paste(line.resize((line.width * 2, line.height * 2), Image.Resampling.NEAREST), (175, y + 85))
        draw.text((30, y + 133), '2倍放大', font=small, fill='#68616e')
    draw.text((30, 918), '51个B样本像素/度量一致；沿用8288个B字形，新增106字。', font=label, fill='#302d38')
    draw.text((30, 953), '从正式压缩包提取BFFNT后解码的CPU预览，非游戏截图；runtime_tested:false。', font=small, fill='#68616e')
    comparison_path = REPORT / '雅篇_B字库_对比.png'
    board.save(comparison_path)
    rows = {r['line']: r for line in (WORK / 'analysis/layout/wrapped_final.jsonl').open(encoding='utf-8') if (r := json.loads(line))}
    scene = Image.new('RGB', (1400, 940), '#f4f1eb')
    draw = ImageDraw.Draw(scene)
    draw.text((30, 20), 'B方案完整对白静态回读｜现有换行保持', font=heading, fill='#272432')
    draw.text((30, 65), '原生框宽1270、原字体度量/行距60；下图为字库覆盖率CPU合成，非游戏截图。', font=label, fill='#55505d')
    checks = []
    metrics = Metrics(font)
    y = 130
    for record_id, custom in ((710, True), (10899, True)):
        row = rows[record_id]
        text = row['wrapped_body']
        for macro, name in (('#NAME[1]', '春夏秋冬夜' if custom else '立花'), ('#NAME[2]', '春夏秋冬夜' if custom else '夏美')):
            text = text.replace(macro, name)
        draw.text((30, y), f"记录{record_id}｜{('五字自定义姓名' if custom else '默认姓名')}", font=label, fill='#302d38')
        y += 39
        draw.rectangle((35, y, 1305, y + 299), fill='#383340', outline='#a99cac')
        widths = []
        for j, line in enumerate(text.split('\n')):
            assert metrics.width(line) <= 1270
            widths.append(metrics.width(line))
            pen, previous = (40, None)
            for c in line:
                if previous:
                    pen += metrics.kern.get((previous, c), 0)
                left, width, advance = font.metrics[font.cmap[c]]
                scene.paste('#fffaf3', (round(pen + left), y + 10 + j * font.line_feed), font.glyph(c))
                pen += advance
                previous = c
        checks.append({'record_id': record_id, 'five_character_names': custom, 'text': text, 'line_widths': widths})
        y += 335
    draw.text((30, 910), '未启动游戏/模拟器或实机；实际粗细、清晰度和动态姓名显示仍待用户复测。', font=small, fill='#68616e')
    scene_path = REPORT / '雅篇_B字库_对白.png'
    scene.save(scene_path)
    result = {'zip': release['path'], 'zip_sha256': release['sha256'], 'font_sha256': sha(font.data), 'approved_sample_pixels_and_metrics_equal': len(approval['approved_sample_characters']), 'images': [{'path': str(path), 'sha256': sha(path.read_bytes())} for path in (comparison_path, scene_path)], 'dialogue_checks': checks, 'runtime_tested': False}
    save_json(ROOT / 'release_visual.json', result)
    save_json(REPORT / '正式字库预览.json', result)
    progress('本篇正式ZIP字库CPU预览已生成：B小样与正式字库逐像素一致，默认名及五字姓名对白保持既定排版，准备视觉检查。')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
