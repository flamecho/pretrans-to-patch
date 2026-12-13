"""Compose labels around hash-checked native raster samples; never rerasterize them."""
import _ptp_source_config_2defc25e90 as _ptp_config
from pathlib import Path
import hashlib
import json
import sys
from PIL import Image, ImageDraw, ImageFont
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK))
from intake_grimmdc import REPORT, save, progress
SAMPLES = WORK / 'font-previews-v2'
FONT = _ptp_config.value('input_0adaa687d3')

def label(draw, xy, text, size=21, fill='#26354a'):
    draw.text(xy, text, font=ImageFont.truetype(FONT, size), fill=fill)

def native_panel(slug, size, scale=1, diagnostic=False):
    suffix = 'diagnostic' if diagnostic else str(size)
    fill = Image.open(SAMPLES / f'{slug}-{suffix}.png').convert('L')
    edge = Image.open(SAMPLES / f'{slug}-{suffix}-edge.png').convert('L')
    canvas = Image.new('RGB', (edge.width + 12, max(edge.height + 10, 32)), '#465466')
    x, y = (6, (canvas.height - edge.height) // 2)
    canvas.paste('#000000', (x, y), edge)
    canvas.paste('#ffffff', (x + 1, y + 1), fill)
    if scale != 1:
        canvas = canvas.resize((canvas.width * scale, canvas.height * scale), Image.Resampling.NEAREST)
    return canvas

def main():
    evidence = json.loads((REPORT / 'native-font-preview-raster-evidence.json').read_text(encoding='utf8'))
    for sample in evidence['samples']:
        path = Path(sample['path'])
        assert hashlib.sha256(Image.open(path).convert('L').tobytes()).hexdigest() == sample['sha256']
        edge_path = path.with_stem(path.stem + '-edge')
        assert hashlib.sha256(Image.open(edge_path).convert('L').tobytes()).hexdigest() == sample['native_edge_sha256']
    canvas = Image.new('RGB', (1260, 1140), '#f4f6fa')
    draw = ImageDraw.Draw(canvas)
    label(draw, (34, 22), '絶対迷宮グリム DC｜原字体与中文候选', 31)
    label(draw, (34, 70), '相同十字：少女世界物語運命夢愛\u3000｜\u3000Regular 400\u3000｜\u3000保留原生黑色描边', 21)
    label(draw, (34, 103), '游戏字体函数的离线渲染；原尺寸与整数倍放大。此图不是游戏运行截图。', 18, '#5b697b')
    for top, title, original, size in [(149, '正文默认字体：MS Gothic → 思源黑体 SC', 'original-body', 20), (555, '系统配置字体：MS PGothic → 思源黑体 SC', 'original-system', 16)]:
        draw.rounded_rectangle((24, top, 1236, top + 386), radius=13, fill='white', outline='#d9e0ea')
        label(draw, (44, top + 14), title, 24)
        label(draw, (45, top + 61), f'原尺寸 {size}px｜原字体', 19)
        canvas.paste(native_panel(original, size), (358, top + 60))
        label(draw, (704, top + 61), '中文候选', 19)
        canvas.paste(native_panel('candidate-sans', size), (891, top + 60))
        label(draw, (45, top + 136), '原字体 ×4', 20)
        canvas.paste(native_panel(original, size, 4), (358, top + 113))
        label(draw, (45, top + 276), '中文候选 ×4', 20)
        canvas.paste(native_panel('candidate-sans', size, 4), (358, top + 253))
    label(draw, (35, 966), '对应关系', 22)
    label(draw, (35, 1003), '正文、系统与菜单：思源黑体 SC Regular（400）；字号仍按各界面原值 16 / 20 / 24 / 29。', 20)
    label(draw, (35, 1038), '候选仅校准字体度量，防止游戏自动缩字；字形轮廓和 advance 保持原字体文件数值。', 19)
    label(draw, (35, 1074), '已盘点字符 4,155 个：字体映射与 Windows 字形查询均为 0 缺字。新增补译在制作时再次核查。', 19)
    main_path = REPORT / 'GrimmDC_PC_字体十字对比_v2.png'
    canvas.save(main_path)
    detail = Image.new('RGB', (1260, 1440), '#f4f6fa')
    draw = ImageDraw.Draw(detail)
    label(draw, (34, 23), '字号、标点、数字与拉丁字母补充对照', 30)
    label(draw, (34, 70), '以下字形全部来自相同原生字体函数；×3 / ×2 仅放大像素，不改变字重。', 19)
    top = 112
    for size in [16, 20, 24, 29]:
        original_panel = native_panel('original-system', size, 3)
        candidate_panel = native_panel('candidate-sans', size, 3)
        gap = original_panel.height + 12
        label(draw, (36, top + 11), f'{size}px 原字体 ×3', 20)
        label(draw, (36, top + gap + 11), f'{size}px 中文候选 ×3', 20)
        detail.paste(original_panel, (309, top))
        detail.paste(candidate_panel, (309, top + gap))
        top += gap + candidate_panel.height + 24
    label(draw, (34, top + 5), '20px 标点及混排诊断（×2）', 22)
    label(draw, (34, top + 58), '原字体', 19)
    detail.paste(native_panel('original-system', 20, 2, True), (213, top + 43))
    label(draw, (34, top + 155), '中文候选', 19)
    detail.paste(native_panel('candidate-sans', 20, 2, True), (213, top + 140))
    detail_path = REPORT / 'GrimmDC_PC_字体字号与标点对照_v2.png'
    detail.save(detail_path)
    outputs = [{'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'bytes': path.stat().st_size} for path in (main_path, detail_path)]
    save(REPORT / 'font-preview-v2-manifest.json', {'outputs': outputs, 'font_preview_approved': False, 'source_masks_hash_checked': True, 'patch_built': False, 'runtime_tested': False})
    progress(_ptp_config.value('text_data_92243c5b9e'))
    print(json.dumps(outputs, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
