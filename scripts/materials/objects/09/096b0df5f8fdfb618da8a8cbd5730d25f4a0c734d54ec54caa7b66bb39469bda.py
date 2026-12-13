"""Bake only approval samples into copies of native TX glyph records and reread."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
from collections import Counter
import hashlib
import json
import math
import shutil
import struct
import sys
import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, str(Path(__file__).resolve().parent))
from decode_font_probe import unswizzle
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_dc14a07e3c'))
DEST = Path(_ptp_config.value('input_9504e7c182'))
SHARED = Path(_ptp_config.value('input_275ece8de5'))
SAMPLE = '春花月天地心夢愛物語'
PUNCTUATION = '，。…―「」'
ASCII_SAMPLE = 'ABCxyz0123'

def digest(blob):
    return hashlib.sha256(blob).hexdigest()

def decode_tx(blob):
    assert blob[:8] == b'xt.\x0000.1'
    assert struct.unpack_from('<H', blob, 8)[0] == 4
    width, height = struct.unpack_from('<HH', blob, 22)
    raw = unswizzle(blob[48:48 + width * height // 2], width // 2, height)
    pixels = np.empty((height, width), dtype=np.uint8)
    pixels[:, ::2], pixels[:, 1::2] = (raw & 15, raw >> 4)
    return pixels

def encode_tx(original, pixels):
    height, width = pixels.shape
    rows = pixels[:, ::2] | pixels[:, 1::2] << 4
    swizzled = rows.reshape(height // 8, 8, width // 32, 16).transpose(0, 2, 1, 3).tobytes()
    result = original[:48] + swizzled + original[48 + len(swizzled):]
    assert len(result) == len(original)
    assert np.array_equal(decode_tx(result), pixels)
    return result

def render_mask(font, char, width, height=18, baseline=15.5):
    factor = 8
    margin = 4
    image = Image.new('L', ((width + 2 * margin) * factor, (height + 2 * margin) * factor))
    pen = ImageDraw.Draw(image)
    advance = font.getlength(char) / factor
    x = (width - advance) / 2
    pen.text(((x + margin) * factor, (baseline + margin) * factor), char, font=font, fill=255, anchor='ls')
    image = image.resize((width + 2 * margin, height + 2 * margin), Image.Resampling.LANCZOS)
    quantized = np.rint(np.asarray(image, dtype=np.float32) / 17).astype(np.uint8)
    interior = quantized[margin:margin + height, margin:margin + width].copy()
    quantized[margin:margin + height, margin:margin + width] = 0
    assert not np.any(quantized), f'Preview glyph clipping: {char}'
    return interior

def cell(pixels, index, width, columns):
    x, y = (index % columns * width, index // columns * 18)
    return pixels[y:y + 18, x:x + width]

def strip(pixels, chars, mapping, width, columns):
    return Image.fromarray(np.concatenate([cell(pixels, mapping[c], width, columns) for c in chars], axis=1) * 17)

def colorize(image):
    rgba = Image.new('RGB', image.size, (26, 32, 40))
    rgba.paste((248, 247, 241), mask=image)
    return rgba

def main():
    DEST.mkdir(exist_ok=True)
    preview_dir = REPORT / '字体预览'
    preview_dir.mkdir(exist_ok=True)
    provenance = json.loads((SHARED / '来源与校验.json').read_text(encoding='utf-8'))
    selected = []
    for name in ('SourceHanSansSC-Regular.otf', 'SourceHanSansSC-Medium.otf', 'LICENSE.txt'):
        source = SHARED / name
        record = next((x for x in provenance['files'] if Path(x['path']).name == name))
        assert digest(source.read_bytes()) == record['sha256']
        target = DEST / name
        if target.exists():
            assert digest(target.read_bytes()) == record['sha256']
        else:
            shutil.copy2(source, target)
        selected.append({**record, 'path': str(target), 'copied_from': str(source)})
    (DEST / 'provenance.json').write_text(json.dumps({'repository': provenance['repository'], 'revision': provenance['revision'], 'files': selected, 'acquisition': 'Reused verified official sources already in shared fonts. Fresh raw.githubusercontent.com download failed DNS; official repository inspected through web tool.', 'license': 'SIL OFL 1.1'}, ensure_ascii=False, indent=2), encoding='utf-8')
    chars = (WORK / 'common/01.bin').read_bytes().decode('cp932').replace('\n', '')
    assert len(set(chars)) == len(chars)
    mapping = {c: i for i, c in enumerate(chars)}
    ascii_map = {c: row * 26 + i for row, line in enumerate(('ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz', '0123456789')) for i, c in enumerate(line)}
    original = (WORK / 'common/02.bin').read_bytes()
    small = (WORK / 'common/03.bin').read_bytes()
    pixels = decode_tx(original)
    small_pixels = decode_tx(small)
    assert encode_tx(original, pixels) == original
    assert encode_tx(small, small_pixels) == small
    required = set((REPORT / 'candidate-repertoire.txt').read_text(encoding='utf-8')) | set(SAMPLE + ASCII_SAMPLE + PUNCTUATION)
    required.difference_update('\n\r\t')
    rows = [('原版日文字库', pixels, small_pixels)]
    evidence = {'native_cell': [18, 18], 'ascii_cell': [12, 18], 'native_mapping_count': len(chars), 'sample': SAMPLE, 'sample_count': len(SAMPLE), 'runtime_tested': False, 'preview_kind': 'CPU decoded native 4bpp TX; not a game screenshot', 'outline': 'Original native palette is white alpha coverage. No black edge is baked into glyph TX. Runtime shadow/outline is not invented in this raw-glyph preview.', 'original_tx_sha256': digest(original), 'candidates': []}
    for weight, label in (('Regular', 'A：思源黑体 Regular 400'), ('Medium', 'B：思源黑体 Medium 500')):
        path = DEST / f'SourceHanSansSC-{weight}.otf'
        font = ImageFont.truetype(str(path), 132)
        latin_font = ImageFont.truetype(str(path), 17 * 8)
        face = TTFont(path)
        cmap = face.getBestCmap()
        missing = sorted((c for c in required if ord(c) not in cmap or cmap[ord(c)] == '.notdef'))
        coverage = {'required_count': len(required), 'missing': missing, 'scope': 'Current donor candidates plus remaining original visible table strings; final supplement repertoire must be checked again.'}
        face.close()
        candidate = pixels.copy()
        candidate_small = small_pixels.copy()
        sample_records = []
        for c in SAMPLE + PUNCTUATION:
            slot = mapping[c]
            x, y = (slot % 28 * 18, slot // 28 * 18)
            mask = render_mask(font, c, 18)
            candidate[y:y + 18, x:x + 18] = mask
            sample_records.append({'char': c, 'slot': slot, 'mask_sha256': digest(mask.tobytes())})
        for c in ASCII_SAMPLE:
            slot = ascii_map[c]
            x, y = (slot % 26 * 12, slot // 26 * 18)
            candidate_small[y:y + 18, x:x + 12] = render_mask(latin_font, c, 12, baseline=13.5)
        packed = encode_tx(original, candidate)
        packed_small = encode_tx(small, candidate_small)
        (WORK / f'preview-v2-{weight}-main.tx').write_bytes(packed)
        (WORK / f'preview-v2-{weight}-ascii.tx').write_bytes(packed_small)
        readback = decode_tx((WORK / f'preview-v2-{weight}-main.tx').read_bytes())
        ascii_back = decode_tx((WORK / f'preview-v2-{weight}-ascii.tx').read_bytes())
        assert np.array_equal(candidate, readback)
        assert np.array_equal(candidate_small, ascii_back)
        rows.append((label, readback, ascii_back))
        evidence['candidates'].append({'label': label, 'font_path': str(path), 'font_sha256': digest(path.read_bytes()), 'vector_raster_px': 16.5, 'baseline_y': 15.5, 'ascii_vector_raster_px': 17, 'ascii_baseline_y': 13.5, 'coverage': coverage, 'sample_ink_clipping': False, 'main_tx_sha256': digest(packed), 'ascii_tx_sha256': digest(packed_small), 'glyph_records': sample_records})
    image = Image.new('RGB', (1100, 900), (242, 243, 245))
    draw = ImageDraw.Draw(image)
    ui = ImageFont.truetype(_ptp_config.value('input_038eae0beb'), 22)
    title = ImageFont.truetype(_ptp_config.value('input_510aaf7fa2'), 27)
    small_ui = ImageFont.truetype(_ptp_config.value('input_038eae0beb'), 17)
    draw.text((25, 18), "Solomon's Ring 地之章｜原生字库十字对比", font=title, fill=(28, 37, 49))
    draw.text((25, 63), '同字对比：' + SAMPLE + '    正文字格 18×18；放大仅便于看像素', font=ui, fill=(44, 54, 66))
    for i, (label, main, latin) in enumerate(rows):
        top = 115 + i * 245
        draw.text((25, top), label, font=ui, fill=(22, 36, 51))
        main_line = colorize(strip(main, SAMPLE, mapping, 18, 28))
        image.paste(main_line.resize((720, 72), Image.Resampling.NEAREST), (25, top + 38))
        draw.text((775, top + 44), '原始像素大小', font=small_ui, fill=(58, 67, 80))
        image.paste(main_line, (775, top + 76))
        punct = colorize(strip(main, PUNCTUATION, mapping, 18, 28))
        image.paste(punct.resize((432, 72), Image.Resampling.NEAREST), (25, top + 126))
        latin_line = colorize(strip(latin, ASCII_SAMPLE, ascii_map, 12, 26))
        image.paste(latin_line.resize((480, 72), Image.Resampling.NEAREST), (500, top + 126))
        draw.text((25, top + 203), '标点：，。…―「」', font=small_ui, fill=(58, 67, 80))
        draw.text((500, top + 203), '半角字库：ABCxyz0123', font=small_ui, fill=(58, 67, 80))
    draw.text((25, 858), 'CPU 原生格式写入后回读；此图为字形蒙版对比，未冒充游戏截图或未核实的运行时描边。', font=small_ui, fill=(62, 70, 80))
    path = preview_dir / '原版_思源黑体_十字实际字库对比_v2.png'
    image.save(path)
    (preview_dir / 'font-preview-evidence-v2.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf-8')
    print('PREVIEW', path)
    print('COVERAGE', [(x['label'], x['coverage']) for x in evidence['candidates']])
if __name__ == '__main__':
    main()
