"""Sample-only font approval candidates, always decoded from written TX bytes."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
sys.path.insert(0, str(Path(__file__).resolve().parent))
from font_codec import decode, encode, palette, scalar_cell, render, dimensions
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_12ee25a755'))
FONTS = Path(_ptp_config.value('input_2117f106fd'))
SAMPLE = '春花月天地心夢愛物語'
PUNCT = '，。…―「」'
FULL_LATIN = 'ＢＧＭＱｇｙ０１'
HALF_LATIN = 'ABCxyz0123,.;!?'

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def main():
    out = WORK / 'font-preview'
    out.mkdir(exist_ok=True)
    report_dir = REPORT / '字体预览'
    report_dir.mkdir(exist_ok=True)
    main_blob = (WORK / 'common/02.bin').read_bytes()
    half_blob = (WORK / 'common/03.bin').read_bytes()
    maps = (WORK / 'common/01.bin').read_bytes().decode('cp932').replace('\n', '').rstrip('\x00')
    mapping = {char: i for i, char in enumerate(maps)}
    assert len(mapping) == len(maps)
    main_pixels, half_pixels = (decode(main_blob), decode(half_blob))
    assert encode(main_blob, main_pixels) == main_blob
    assert encode(half_blob, half_pixels) == half_blob
    main_palette, half_palette = (palette(main_blob), palette(half_blob))
    elf = (WORK / 'original/EBOOT.elf').read_bytes()[192:]
    keys = elf[580384:580514]
    indices = elf[580515:580645]
    widths = elf[580652:580782]
    xs = struct.unpack_from('<130H', elf, 580782)
    assert len(keys) == len(indices) == len(widths) == len(xs) == 130
    half_records = {}
    for char in HALF_LATIN:
        slot = indices[keys.index(ord(char))]
        half_records[char] = {'slot': slot, 'width': widths[slot], 'x': xs[slot], 'y': slot // 26 * 18}
    keyboard = elf[581042:581555].decode('cp932').replace('\x00', '')
    required = set((REPORT / 'candidate-repertoire.txt').read_text(encoding='utf-8')) | set(keyboard + SAMPLE + PUNCT + FULL_LATIN + HALF_LATIN)
    required.difference_update('\r\n\t\x00')
    (REPORT / 'preview-required-repertoire.txt').write_text(''.join(sorted(required)), encoding='utf-8')
    rows = [('原版日文字库', main_blob, half_blob)]
    evidence = {'sample': SAMPLE, 'sample_count': len(SAMPLE), 'main_cell': [18, 18], 'main_columns': 28, 'main_texture': list(dimensions(main_blob)), 'half_texture': list(dimensions(half_blob)), 'halfwidth_records': half_records, 'main_palette': main_palette.tolist(), 'half_palette': half_palette.tolist(), 'native_map_count': len(maps), 'main_original_sha256': sha(main_blob), 'half_original_sha256': sha(half_blob), 'preview_kind': 'CPU native TX written/readback, scalar PSP-swizzle cell decoder; not game screenshot', 'outline_policy': 'Both native palettes are white RGB/alpha coverage. No baked black outline exists in these resources; native runtime shadow/outline remains unchanged.', 'coverage_scope': 'Current adopted donor candidates, untranslated shared source, original fullwidth map, native three-page name-input keyboard and sample. Final supplements must be checked again.', 'runtime_tested': False, 'approval': 'pending', 'candidates': []}
    for weight, label in (('Regular', 'A：思源黑体 Regular 400'), ('Medium', 'B：思源黑体 Medium 500（推荐）')):
        source = FONTS / f'SourceHanSansSC-{weight}.otf'
        face = TTFont(source)
        cmap = face.getBestCmap()
        missing = [char for char in sorted(required) if ord(char) not in cmap or cmap[ord(char)] == '.notdef']
        face.close()
        assert not missing, missing
        main, half = (main_pixels.copy(), half_pixels.copy())
        font = ImageFont.truetype(str(source), 132)
        latin = ImageFont.truetype(str(source), 136)
        records = []
        for char in SAMPLE + PUNCT + FULL_LATIN:
            slot = mapping[char]
            x, y = (slot % 28 * 18, slot // 28 * 18)
            baseline = 13.5 if char in 'Ｑｇｙ' else 15.5
            mask = render(font, char, 18, main_palette[:, 3], baseline)
            main[y:y + 18, x:x + 18] = mask
            records.append({'char': char, 'slot': slot, 'x': x, 'y': y, 'width': 18, 'baseline': baseline, 'indices_sha256': sha(mask.tobytes())})
        half_hashes = []
        for char in HALF_LATIN:
            record = half_records[char]
            x, y, width = (record['x'], record['y'], record['width'])
            mask = render(latin, char, width, half_palette[:, 3], baseline=13.5)
            half[y:y + 18, x:x + width] = mask
            half_hashes.append({**record, 'char': char, 'indices_sha256': sha(mask.tobytes())})
        packed_main, packed_half = (encode(main_blob, main), encode(half_blob, half))
        main_path, half_path = (out / f'{weight}-main.tx', out / f'{weight}-half.tx')
        main_path.write_bytes(packed_main)
        half_path.write_bytes(packed_half)
        reopened_main, reopened_half = (main_path.read_bytes(), half_path.read_bytes())
        for record in records:
            mask = scalar_cell(reopened_main, record['x'], record['y'], record['width'])
            assert sha(mask.tobytes()) == record['indices_sha256']
        for record in half_hashes:
            mask = scalar_cell(reopened_half, record['x'], record['y'], record['width'])
            assert sha(mask.tobytes()) == record['indices_sha256']
        rows.append((label, reopened_main, reopened_half))
        evidence['candidates'].append({'weight': weight, 'label': label, 'font': str(source), 'font_sha256': sha(source.read_bytes()), 'main_raster_px': 16.5, 'half_raster_px': 17, 'main_baseline': 15.5, 'half_baseline': 13.5, 'main_tx_sha256': sha(reopened_main), 'half_tx_sha256': sha(reopened_half), 'main_records': records, 'half_records': half_hashes, 'coverage_count': len(required), 'missing': missing, 'all_preview_cells_independently_decoded': True})

    def ribbon(blob, text, is_half=False):
        masks = []
        pal = palette(blob)
        for char in text:
            if is_half:
                r = half_records[char]
                cells = scalar_cell(blob, r['x'], r['y'], r['width'])
            else:
                i = mapping[char]
                cells = scalar_cell(blob, i % 28 * 18, i // 28 * 18, 18)
            masks.append(cells)
        alpha = pal[np.concatenate(masks, axis=1), 3]
        image = Image.new('RGB', (alpha.shape[1], alpha.shape[0]), (30, 37, 45))
        image.paste((255, 255, 255), mask=Image.fromarray(alpha))
        return image
    canvas = Image.new('RGB', (1160, 1135), (244, 245, 247))
    draw = ImageDraw.Draw(canvas)
    title = ImageFont.truetype(_ptp_config.value('input_6321c875a1'), 27)
    label_font = ImageFont.truetype(_ptp_config.value('input_f8d11d9d34'), 22)
    caption = ImageFont.truetype(_ptp_config.value('input_f8d11d9d34'), 17)
    ink = (30, 43, 58)
    draw.text((25, 18), "Solomon's Ring 风之章｜原版与中文候选字库", font=title, fill=ink)
    draw.text((25, 62), '相同十字：' + SAMPLE + '\u3000｜\u3000原生 18×18 字格；逐字写入 TX 后独立回读', font=label_font, fill=ink)
    for i, (label, main, half) in enumerate(rows):
        y = 115 + i * 315
        draw.text((25, y), label, font=label_font, fill=ink)
        line = ribbon(main, SAMPLE)
        canvas.paste(line.resize((720, 72), Image.Resampling.NEAREST), (25, y + 35))
        draw.text((800, y + 35), '原始存储像素', font=caption, fill=ink)
        canvas.paste(line, (800, y + 72))
        punct, mixed = (ribbon(main, PUNCT), ribbon(main, FULL_LATIN))
        canvas.paste(punct.resize((punct.width * 3, 54), Image.Resampling.NEAREST), (25, y + 132))
        canvas.paste(mixed.resize((mixed.width * 3, 54), Image.Resampling.NEAREST), (525, y + 132))
        draw.text((25, y + 191), '标点：，。…―「」', font=caption, fill=ink)
        draw.text((525, y + 191), '全角：ＢＧＭ／Ｑｇｙ／０１（检查基线与下伸部）', font=caption, fill=ink)
        narrow = ribbon(half, HALF_LATIN, True)
        canvas.paste(narrow.resize((narrow.width * 3, 54), Image.Resampling.NEAREST), (25, y + 223))
        draw.text((600, y + 236), '半角沿用游戏原变宽字格：' + HALF_LATIN, font=caption, fill=ink)
    draw.text((25, 1070), 'CPU 原生字形蒙版预览，非游戏截图。原调色板、字格和间距表保留；不臆造黑描边。', font=caption, fill=ink)
    draw.text((25, 1100), f'当前核验字符 {len(required)} 个：A、B 均无缺字。正式补译冻结后将再次核对完整字库。', font=caption, fill=ink)
    target = report_dir / '风之章_原版与思源黑体_十字实际字库对比.png'
    canvas.save(target)
    evidence['preview_image'] = str(target)
    (report_dir / 'font-preview-evidence.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'image': str(target), 'required_count': len(required), 'coverage': [{'weight': x['weight'], 'missing': x['missing']} for x in evidence['candidates']]}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
