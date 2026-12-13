"""Write ten-character GIM samples, read them back, audit candidate coverage."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b9a5c4ec44 as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import sys
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK / 'pydeps'))
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
from native_font import read_gim, glyph_record, lookup_index
from inspect_native import unpack_lzss
from intake import record, REPORT
SHARED = Path(_ptp_config.value('input_e5c60c564e'))
OUT = REPORT / '字体预览'
SAMPLE = '世界未来相思心中明月'
assert len(SAMPLE) == 10

def sha(data):
    return hashlib.sha256(data).hexdigest()

def literal_lzss(data):
    out = bytearray(b'LZSS' + struct.pack('<I', len(data)))
    for start in range(0, len(data), 8):
        chunk = data[start:start + 8]
        out.append((1 << len(chunk)) - 1)
        out.extend(chunk)
    return bytes(out)

def quantized_indices(alpha, palette):
    assert all((a == 0 or (r, g, b) == (255, 255, 255) for r, g, b, a in palette))
    return bytes((min(range(16), key=lambda i: abs(palette[i][3] - x)) for x in alpha.tobytes()))

def write_gim_pixels(original, alpha):
    """Keep all GIM sections; replace only swizzled 4-bit image payload."""
    image, meta = read_gim(original)
    assert alpha.size == image.size
    indices = quantized_indices(alpha, meta['palette'])
    row = meta['row_bytes']
    linear = bytearray(row * meta['height'])
    for y in range(meta['height']):
        for x in range(meta['width']):
            linear[y * row + x // 2] |= indices[y * meta['width'] + x] << 4 * (x % 2)
    if meta['order'] == 1:
        raw = bytearray()
        for by in range(0, meta['height'], 8):
            for bx in range(0, row, 16):
                for y in range(8):
                    o = (by + y) * row + bx
                    raw.extend(linear[o:o + 16])
    else:
        raw = linear
    result = bytearray(original)
    start = meta['pixel_start']
    result[start:start + len(raw)] = raw
    assert len(result) == len(original)
    return bytes(result)

def crop_original(char, hfd, pages):
    glyph_id, descriptor = glyph_record(hfd, char)
    page, left, body, right, x0, y0, x1, y1 = descriptor
    image, meta = read_gim(pages[page])
    assert 0 <= x0 < x1 <= meta['width'] and 0 <= y0 < y1 <= meta['height']
    return (image.crop((x0, y0, x1, y1)), {'char': char, 'glyph_id': glyph_id, 'record': list(descriptor)})

def assemble(glyphs, height=20):
    """Fixed comparison slots; not a claim about a widget's runtime tracking."""
    out = Image.new('RGBA', (len(glyphs) * 20, height), (0, 0, 0, 0))
    for i, glyph in enumerate(glyphs):
        out.alpha_composite(glyph, (i * 20, 0))
    return out

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    hfd = (WORK / 'decoded/font/MIDDLE.HFD').read_bytes()
    pages = {int(p.stem.split('_')[1]): p.read_bytes() for p in (WORK / 'decoded/font').glob('MIDDLE_*.GIM')}
    originals, descriptors = ([], [])
    for char in SAMPLE:
        image, rec = crop_original(char, hfd, pages)
        originals.append(image)
        descriptors.append(rec)
    candidate_chars = set((WORK / 'candidate_target_charset.txt').read_text('utf-8'))
    candidates = json.loads((WORK / 'donor_candidates.json').read_text('utf-8'))
    bad_rows = [r for r in candidates['records'] if '�' in r.get('target', '')]
    assert len(bad_rows) == 1
    candidate_chars.discard('�')
    native_chars = set()
    for a in range(256):
        for b in range(256):
            code = a << 8 | b
            raw = bytes([b]) if a == 0 else bytes([a, b])
            try:
                char = raw.decode('cp932')
                if len(char) != 1 or char.isspace() or ord(char) < 32:
                    continue
                index = lookup_index(code)
                if index >= 12844:
                    continue
                if struct.unpack_from('<H', hfd, 12 + index * 2)[0] < 3435:
                    native_chars.add(char)
            except (UnicodeDecodeError, ValueError):
                continue
    private_aliases = {ch for ch in native_chars if 57344 <= ord(ch) <= 63743}
    native_chars -= private_aliases
    assert not private_aliases.intersection(candidate_chars)
    gb2312 = set()
    for a in range(176, 248):
        for b in range(161, 255):
            try:
                gb2312.add(bytes([a, b]).decode('gb2312'))
            except UnicodeDecodeError:
                pass
    assert len(gb2312) == 6763
    coverage = []
    styles = [('原版 MIDDLE · 16 px', originals)]
    sample_evidence = []
    density = {'original': sum((sum(im.getchannel('A').tobytes()) for im in originals)) / 255}
    for label, weight in (('A  思源宋体 · 常规', 'Regular'), ('B  思源宋体 · 稍厚（推荐）', 'Medium')):
        font_path = SHARED / ('SourceHanSerifSC-' + weight + '.otf')
        face = TTFont(font_path)
        cmap = face.getBestCmap()
        scopes = {'matched_translation_chars': candidate_chars, 'native_mapped_cp932_chars': native_chars, 'gb2312_hanzi': gb2312}
        audits = {k: {'checked': len(v), 'missing': ''.join(sorted((ch for ch in v if not ch.isspace() and ord(ch) not in cmap)))} for k, v in scopes.items()}
        assert all((not x['missing'] for x in audits.values())), audits
        coverage.append({'file': str(font_path), 'sha256': sha(font_path.read_bytes()), 'version': face['name'].getDebugName(5), 'coverage': audits})
        raster = ImageFont.truetype(str(font_path), 16)
        alpha_pages = {}
        for rec in descriptors:
            page, left, body, right, x0, y0, x1, y1 = rec['record']
            if page not in alpha_pages:
                alpha_pages[page] = read_gim(pages[page])[0].getchannel('A')
            box = (x0, y0, x1, y1)
            glyph = Image.new('L', (x1 - x0, y1 - y0))
            draw = ImageDraw.Draw(glyph)
            draw.text((0, 14), rec['char'], fill=255, font=raster, anchor='ls')
            assert glyph.getbbox() is not None
            alpha_pages[page].paste(glyph, box)
        stage = OUT / (weight + '_原生样字')
        stage.mkdir(exist_ok=True)
        saved = {}
        for page, alpha in alpha_pages.items():
            gim = write_gim_pixels(pages[page], alpha)
            wrapped = literal_lzss(gim)
            path = stage / f'MIDDLE_{page:02d}.GIM'
            path.write_bytes(wrapped)
            decoded = unpack_lzss(path.read_bytes())
            assert decoded == gim
            saved[page] = read_gim(decoded)[0]
        readbacks = []
        for rec in descriptors:
            page, left, body, right, x0, y0, x1, y1 = rec['record']
            glyph = saved[page].crop((x0, y0, x1, y1))
            assert glyph.getchannel('A').getbbox()
            readbacks.append(glyph)
            sample_evidence.append({'candidate': weight, **rec, 'pixel_sha256': sha(glyph.tobytes())})
        styles.append((label, readbacks))
        density[weight] = sum((sum(im.getchannel('A').tobytes()) for im in readbacks)) / 255
    ui_font = ImageFont.truetype(_ptp_config.value('input_e8dd281e14'), 22)
    ui_small = ImageFont.truetype(_ptp_config.value('input_e8dd281e14'), 17)
    canvas = Image.new('RGB', (1320, 710), '#f3f5f8')
    draw = ImageDraw.Draw(canvas)
    draw.text((36, 20), 'STARDUST LOVERS / PSP   十字字库对照', font=ui_font, fill='#172638')
    draw.text((36, 57), '样字：世界未来相思心中明月    ·    每行相同十字    ·    原生字图写入后回读', font=ui_small, fill='#43546b')
    for i, (label, glyphs) in enumerate(styles):
        y = 105 + i * 178
        draw.text((36, y), label, font=ui_font, fill='#172638')
        draw.text((720, y + 3), '左：16 px 原尺寸    下：6 倍最近邻放大', font=ui_small, fill='#43546b')
        strip = assemble(glyphs)
        bg = Image.new('RGBA', strip.size, (42, 48, 61, 255))
        bg.alpha_composite(strip)
        canvas.paste(bg.convert('RGB'), (480, y + 4))
        canvas.paste(bg.resize((1200, 120), Image.Resampling.NEAREST).convert('RGB'), (48, y + 42))
    draw.text((36, 652), '字格排列用于字形对照；采用原版白色调色板。CPU 静态预览，尚未运行游戏。', font=ui_small, fill='#43546b')
    draw.text((36, 680), 'A、B 均保持 16 px，不添加额外加粗或描边。正式制作前等待字体确认。', font=ui_small, fill='#43546b')
    preview = OUT / '十字字体对比_A常规_B稍厚.png'
    canvas.save(preview)
    meta = {'status': 'WAITING_FOR_USER_FONT_APPROVAL', 'preview': str(preview), 'sample': SAMPLE, 'original_source': 'Decoded original FONT.BIN -> MIDDLE.HFD + MIDDLE_*.GIM', 'nominal_pixels': 16, 'baseline_pixels': 14, 'comparison_slot_pitch': 20, 'comparison_slots_are_runtime_tracking': False, 'small_font': {'nominal': 18, 'glyph_count': 0, 'all_lookup_entries': 'FFFF', 'atlas_all_transparent': True, 'reader': 'VA 0xB5F4 / 0xB810: missing index does not synthesize a font glyph'}, 'candidate_fonts': coverage, 'sample_pixel_records': sample_evidence, 'ten_glyph_coverage_pixel_sums': density, 'recommendation': 'B / Medium: native-size visual comparison and combined alpha coverage closest to original. This is not runtime acceptance.', 'private_cp932_aliases_not_in_translated_corpus': ''.join(sorted(private_aliases)), 'donor_corruption': {'source': bad_rows[0]['source'], 'target': bad_rows[0]['target'], 'proposed_reviewed_target': '从刚才起就停在同一位置。没有移动。', 'status': 'review correction pending in translation ledger'}, 'coverage_limitation': 'Final supplementary translations are not frozen; their exact charset and written glyphs must be rechecked after approval.', 'runtime_tested': False, 'release_built': False}
    (OUT / '字体预览核验.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
    record(_ptp_config.value('text_data_069396ce30'))
    print(json.dumps({'preview': str(preview), 'coverage': coverage}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
