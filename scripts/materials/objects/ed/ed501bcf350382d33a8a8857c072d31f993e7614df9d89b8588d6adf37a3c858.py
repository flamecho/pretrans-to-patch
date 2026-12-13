"""Title-specific native TX/font map builder. Never writes original inputs."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import hashlib
import json
import math
import struct
import sys
import numpy as np
from fontTools.ttLib import TTFont
from PIL import ImageFont
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_1eba6191eb'))
sys.path.insert(0, str(WORK))
from preview_fonts import decode_tx, render_mask, cell
from native_probe import progress

def sha(b):
    return hashlib.sha256(b).hexdigest()

def jis(code):
    hi, lo = code
    row = (hi - (129 if hi < 160 else 193)) * 2 + 33
    if lo >= 159:
        return row + 1 << 8 | lo - 126
    return row << 8 | lo - (32 if lo > 127 else 31)

def native_key(code):
    return ((code[0] - 256 if code[0] > 127 else code[0]) << 8) + (code[1] - 256 if code[1] > 127 else code[1])

def encode_tx(original, pixels):
    height, width = pixels.shape
    rows = pixels[:, ::2] | pixels[:, 1::2] << 4
    swizzled = rows.reshape(height // 8, 8, width // 32, 16).transpose(0, 2, 1, 3).tobytes()
    old_width, old_height = struct.unpack_from('<HH', original, 22)
    head = bytearray(original[:48])
    struct.pack_into('<H', head, 14, 1 << math.ceil(math.log2(height)))
    struct.pack_into('<HH', head, 22, width, height)
    struct.pack_into('<I', head, 32, 48 + len(swizzled) + 64)
    tail = original[48 + old_width * old_height // 2:]
    result = bytes(head) + swizzled + tail
    assert np.array_equal(decode_tx(result), pixels)
    return result

def main():
    out = WORK / 'build/font'
    out.mkdir(parents=True, exist_ok=True)
    font_path = Path(_ptp_config.value('input_fe6717b5cd'))
    assert sha(font_path.read_bytes()) == '1df61d31687d04fd2f928a3bb6ca6cd61f0e988cc267cf317f32406edbb49f70'
    chars = set((REPORT / 'final-repertoire.txt').read_text(encoding='utf-8'))
    face = TTFont(font_path)
    cmap = face.getBestCmap()
    missing = sorted((c for c in chars if ord(c) not in cmap or cmap[ord(c)] == '.notdef'))
    assert not missing, missing
    face.close()
    full = sorted((c for c in chars if ord(c) > 127))
    assigned, used = ({}, set())
    for char in full:
        try:
            code = char.encode('cp932')
        except UnicodeEncodeError:
            continue
        if len(code) == 2 and code not in used and (129 <= code[0] <= 239):
            assigned[char] = code
            used.add(code)
    codes = []
    for hi in list(range(136, 160)) + list(range(224, 235)):
        for lo in list(range(64, 127)) + list(range(128, 253)):
            code = bytes((hi, lo))
            if code in used:
                continue
            try:
                code.decode('cp932')
            except UnicodeDecodeError:
                continue
            codes.append(code)
    for char in full:
        if char not in assigned:
            code = codes.pop(0)
            assigned[char] = code
            used.add(code)
    ordered = sorted(full, key=lambda c: native_key(assigned[c]))
    assert len(set((native_key(assigned[c]) for c in ordered))) == len(full)
    pages = math.ceil(len(full) / 784)
    assert pages <= 32 and len(full) * 2 <= 8192
    height = math.ceil((pages - 1) * 504 + 512) / 8
    height = math.ceil(height) * 8
    assert height <= 2048
    pixels = np.zeros((height, 512), dtype=np.uint8)
    font = ImageFont.truetype(str(font_path), 132)
    records = {}
    for slot, char in enumerate(ordered):
        descender_face = 'ａ' <= char <= 'ｚ' or char == 'Ｑ'
        mask = render_mask(font, char, 18, baseline=13.5 if descender_face else 15.5)
        x, y = (slot % 28 * 18, slot // 28 * 18)
        pixels[y:y + 18, x:x + 18] = mask
        if not char.isspace():
            assert mask.any(), (char, 'blank glyph')
        records[char] = {'bytes': assigned[char].hex(), 'slot': slot, 'native_key': native_key(assigned[char]), 'mask_sha256': sha(mask.tobytes())}
    native = (WORK / 'common/02.bin').read_bytes()
    packed = encode_tx(native, pixels)
    (out / 'main.tx').write_bytes(packed)
    readback = decode_tx((out / 'main.tx').read_bytes())
    approved = json.loads((REPORT / '字体预览/font-preview-evidence-v2.json').read_text(encoding='utf-8'))['candidates'][1]
    for record in approved['glyph_records']:
        c = record['char']
        actual = cell(readback, records[c]['slot'], 18, 28)
        assert sha(actual.tobytes()) == record['mask_sha256'], c
    glyph_list = b'\n'.join((b''.join((assigned[c] for c in ordered[i:i + 28])) for i in range(0, len(ordered), 28))) + b'\x00'
    (out / 'glyph-list.bin').write_bytes(glyph_list)
    unicode_table = bytearray((WORK / 'common/00.bin').read_bytes())
    for char, code in assigned.items():
        struct.pack_into('<H', unicode_table, 2 * jis(code), ord(char))
    (out / 'jis-unicode.bin').write_bytes(unicode_table)
    elf = (WORK / 'original/EBOOT.elf').read_bytes()[192:]
    keys = elf[582496:582626]
    glyph_indices = elf[582627:582757]
    widths = elf[582764:582894]
    xs = struct.unpack_from('<130H', elf, 582894)
    ascii_pixels = np.zeros_like(decode_tx((WORK / 'common/03.bin').read_bytes()))
    latin = ImageFont.truetype(str(font_path), 136)
    latin_records = {}
    for value in range(32, 127):
        char = chr(value)
        if value == 32:
            continue
        if value not in keys:
            assert char not in chars or char == '@', (char, 'missing native ASCII key')
            continue
        slot = glyph_indices[keys.index(value)]
        width, x, y = (widths[slot], xs[slot], slot // 26 * 18)
        try:
            mask = render_mask(latin, char, width, baseline=13.5)
        except AssertionError:
            wide = None
            for size in (17, 16.5, 16, 15.5, 15):
                try:
                    wide = render_mask(ImageFont.truetype(str(font_path), round(size * 8)), char, 24, baseline=13.5)
                    break
                except AssertionError:
                    pass
            assert wide is not None, char
            nonzero = np.where(np.any(wide, axis=0))[0]
            assert len(nonzero)
            from PIL import Image
            ink = Image.fromarray(wide[:, nonzero[0]:nonzero[-1] + 1] * 17)
            mask = np.rint(np.asarray(ink.resize((width, 18), Image.Resampling.LANCZOS), dtype=float) / 17).astype(np.uint8)
        ascii_pixels[y:y + 18, x:x + width] = mask
        latin_records[char] = {'slot': slot, 'width': width, 'x': x, 'y': y, 'mask_sha256': sha(mask.tobytes())}
    (out / 'ascii.tx').write_bytes(encode_tx((WORK / 'common/03.bin').read_bytes(), ascii_pixels))
    mapping = {c: {'bytes': c.encode('ascii').hex()} for c in chars if ord(c) < 128}
    mapping.update(records)
    (REPORT / 'glyph-map.json').write_text(json.dumps(mapping, ensure_ascii=False, indent=2), encoding='utf-8')
    report = {'font': str(font_path), 'font_sha256': sha(font_path.read_bytes()), 'repertoire': len(chars), 'main_glyphs': len(full), 'main_pages': pages, 'main_tx_size': [512, height], 'cmap_missing': missing, 'native_index_limit_original': 2380, 'new_index_buffer_bytes': 8192, 'all_main_cells_reopened': True, 'approved_main_masks_identical': True, 'latin_records': latin_records, 'runtime_tested': False, 'v1_0_1_baseline_repair': 'Non-descending fullwidth capitals including BGM use CJK baseline15.5 instead of13.5. Q tail and lowercase retain existing descender-safe placement; halfwidth atlas unchanged. Q at15.5 fails the padded clipping guard, so it is explicitly outside this scoped repair.', 'native_consumers': {'binary_search': '0x382E4', 'init': '0x17184', 'page_upload': '0x38630', 'draw': '0x39630'}, 'palette': 'Preserved original white RGB / alpha4 palette. Original native runtime shadows retained.', 'latin_preview_correction': 'v2 Latin used tentative fixed cells. Full bake uses proven variable native widths and positions; main approved sample masks unchanged.'}
    (REPORT / 'font-build.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print({k: v for k, v in report.items() if k not in ('latin_records',)})
    progress(f'全字库已生成并回读：{len(full)}个全角字形、{pages}个原生分页，半角字库按原生变宽字格重建；已批准的正文样本蒙版逐字哈希一致。')
if __name__ == '__main__':
    main()
