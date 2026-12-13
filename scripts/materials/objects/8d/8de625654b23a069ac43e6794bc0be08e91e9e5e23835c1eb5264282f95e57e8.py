"""Independently compare baked native atlas cells with all three accepted siblings."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import hashlib
import json
import sys
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from resume_intake import WORK, REPORT, save, progress
from font_codec import decode, scalar_cell, palette
import numpy as np
from PIL import Image, ImageDraw, ImageFont

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def main():
    original = (WORK / 'common/02.bin').read_bytes()
    current = (WORK / 'build/font/main.tx').read_bytes()
    half = (WORK / 'build/font/ascii.tx').read_bytes()
    font = json.loads((REPORT / 'font-build.json').read_text(encoding='utf-8'))
    mapping = json.loads((REPORT / 'glyph-map.json').read_text(encoding='utf-8'))
    old_chars = (WORK / 'common/01.bin').read_bytes().decode('cp932').replace('\n', '').rstrip('\x00')
    current_pixels = decode(current)
    comparisons = []
    for chapter, label in (('earth', 'Earth'), ('wind', 'Wind'), ('fire', 'Fire')):
        reference = WORK.parent / f"{_ptp_config.value('input_ffe84d1fc3')}{chapter}_psp_20261206"
        report = REPORT.parent / f'Solomon_{label}_PSP_汉化_20261206'
        rmain = (reference / 'build/font/main.tx').read_bytes()
        rhalf = (reference / 'build/font/ascii.tx').read_bytes()
        rmap = json.loads((report / 'glyph-map.json').read_text(encoding='utf-8'))
        rpixels = decode(rmain)
        checked = 0
        for char, value in mapping.items():
            if 'slot' not in value or char not in rmap or 'slot' not in rmap[char]:
                continue
            left, right = (value['slot'], rmap[char]['slot'])
            a = current_pixels[left // 28 * 18:left // 28 * 18 + 18, left % 28 * 18:left % 28 * 18 + 18]
            b = rpixels[right // 28 * 18:right // 28 * 18 + 18, right % 28 * 18:right % 28 * 18 + 18]
            assert np.array_equal(a, b), (chapter, char, 'Accepted bitmap changed')
            checked += 1
        assert half == rhalf
        comparisons.append({'chapter': label, 'reference_main_sha256': sha(rmain), 'reference_map_sha256': sha((report / 'glyph-map.json').read_bytes()), 'shared_fullwidth_cells_identical': checked, 'entire_halfwidth_tx_identical': True})
    sample, punctuation, mixed = ('春花月天地心夢愛物語', '，。…―「」', 'ＢＧＭＱｇｙ０１')
    assert len(sample) == 10 and all((char in old_chars and char in mapping for char in sample + punctuation + mixed))

    def ribbon(blob, text, lookup, is_half=False):
        cells = []
        records = []
        for char in text:
            if is_half:
                row = lookup[char]
                x, y, width = (row['x'], row['y'], row['width'])
            else:
                slot = lookup[char]
                x, y, width = (slot % 28 * 18, slot // 28 * 18, 18)
            mask = scalar_cell(blob, x, y, width)
            cells.append(mask)
            records.append({'char': char, 'x': x, 'y': y, 'width': width, 'mask_sha256': sha(mask.tobytes())})
        alpha = palette(blob)[np.concatenate(cells, axis=1), 3]
        canvas = Image.new('RGB', (alpha.shape[1], alpha.shape[0]), (28, 36, 45))
        canvas.paste((255, 255, 255), mask=Image.fromarray(alpha))
        return (canvas, records)
    canvas = Image.new('RGB', (1120, 700), (243, 245, 247))
    draw = ImageDraw.Draw(canvas)
    title = ImageFont.truetype(_ptp_config.value('input_29718e28c3'), 26)
    ui = ImageFont.truetype(_ptp_config.value('input_8081272952'), 20)
    caption = ImageFont.truetype(_ptp_config.value('input_8081272952'), 17)
    draw.text((25, 18), "Solomon's Ring 水之章｜最终字库回读", font=title, fill='#233142')
    draw.text((25, 60), '沿用前三部验收字体：思源黑体 Medium 500；实际字库十字对比', font=ui, fill='#233142')
    evidence = []
    for row, (blob, lookup, label) in enumerate(((original, {c: old_chars.index(c) for c in sample + punctuation + mixed}, '水之章原版日文字库'), (current, {c: mapping[c]['slot'] for c in sample + punctuation + mixed}, '水之章最终中文字库：写入 TX 后独立回读'))):
        top = 110 + row * 200
        draw.text((25, top), label, font=ui, fill='#233142')
        line, records = ribbon(blob, sample, lookup)
        canvas.paste(line.resize((720, 72), Image.Resampling.NEAREST), (25, top + 34))
        canvas.paste(line, (805, top + 64))
        p, _ = ribbon(blob, punctuation, lookup)
        m, _ = ribbon(blob, mixed, lookup)
        canvas.paste(p.resize((p.width * 3, 54), Image.Resampling.NEAREST), (25, top + 123))
        canvas.paste(m.resize((m.width * 3, 54), Image.Resampling.NEAREST), (500, top + 123))
        evidence.append({'label': label, 'tx_sha256': sha(blob), 'sample_records': records})
    half_sample = ''.join((chr(c) for c in (65, 66, 67, 120, 121, 122, 48, 49, 50, 51, 44, 46, 59, 33, 63)))
    h, half_records = ribbon(half, half_sample, font['halfwidth_records'], True)
    draw.text((25, 518), '半角：与前三部最终 TX 整文件一致，保留变宽字槽和基线', font=ui, fill='#233142')
    canvas.paste(h.resize((h.width * 3, 54), Image.Resampling.NEAREST), (25, 553))
    draw.text((25, 627), f"覆盖检查 {font['repertoire']} 字符，缺字 0；共有全角字形已逐格比对前三部成品。", font=caption, fill='#34465a')
    draw.text((25, 658), 'CPU 原生字格预览，非游戏截图；保留色表与原生阴影路径，没有启动游戏。', font=caption, fill='#34465a')
    output = REPORT / '字体预览'
    output.mkdir(exist_ok=True)
    preview = output / '水之章_原版与前三部同字体_十字实际字库对比.png'
    canvas.save(preview)
    save('font-series-identity.json', {'current_main_sha256': sha(current), 'current_half_sha256': sha(half), 'comparisons': comparisons, 'sample': sample, 'sample_count': 10, 'preview': str(preview), 'preview_sha256': sha(preview.read_bytes()), 'actual_tx_records': evidence, 'half_records': half_records, 'runtime_tested': False, 'authorization': 'User requested same font as all three accepted predecessors'})
    progress('已对水之章实际字库与地/风/火三部最终字库逐格独立比对；所有共有字形相同、半角整文件相同，十字原版对比和标点/拉丁基线预览已保存。')
    print(json.dumps({'comparisons': comparisons, 'preview': str(preview)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
