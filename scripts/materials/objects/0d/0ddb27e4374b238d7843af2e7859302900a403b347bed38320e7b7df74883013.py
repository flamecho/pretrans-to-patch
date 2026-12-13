"""Build Wind native glyphs with the user's selected accepted Earth font."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import hashlib
import json
import math
import struct
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from fontTools.ttLib import TTFont
from PIL import ImageFont
from resume_intake import WORK, REPORT, save, progress
from font_codec import decode, scalar_cell, palette, render
EARTH = Path(_ptp_config.value('input_a4ee66dacc'))
EARTH_REPORT = Path(_ptp_config.value('input_7759f19e63'))
FONT = Path(_ptp_config.value('input_bd6823f7b6'))

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def native_key(code):
    return ((code[0] - 256 if code[0] >= 128 else code[0]) << 8) + (code[1] - 256 if code[1] >= 128 else code[1])

def jis(code):
    hi, lo = code
    row = (hi - (129 if hi < 160 else 193)) * 2 + 33
    return row + 1 << 8 | lo - 126 if lo >= 159 else row << 8 | lo - (32 if lo > 127 else 31)

def encode_growing(original, pixels):
    height, width = pixels.shape
    original_w, original_h = struct.unpack_from('<HH', original, 22)
    head = bytearray(original[:48])
    struct.pack_into('<H', head, 14, 1 << math.ceil(math.log2(height)))
    struct.pack_into('<HH', head, 22, width, height)
    rows = pixels[:, ::2] | pixels[:, 1::2] << 4
    packed = rows.reshape(height // 8, 8, width // 32, 16).transpose(0, 2, 1, 3).tobytes()
    struct.pack_into('<I', head, 32, 48 + len(packed) + 64)
    return bytes(head) + packed + original[48 + original_w * original_h // 2:]

def main():
    state = json.loads((REPORT / '当前状态.json').read_text(encoding='utf-8'))
    assert state['font_preview_approved'] and '地之章' in state['font_approval']
    assert sha(FONT.read_bytes()) == '1df61d31687d04fd2f928a3bb6ca6cd61f0e988cc267cf317f32406edbb49f70'
    earth_data = (EARTH / 'build/native/DATA.DAT').read_bytes()
    expected = json.loads((EARTH_REPORT / 'final-resources-v1.0.1.json').read_text(encoding='utf-8'))
    assert sha(earth_data) == expected['data_sha256'], 'Reference must be the verified final Earth resource, not an old candidate'
    start, length = struct.unpack_from('<II', earth_data, 17 * 8)
    pak = earth_data[start:start + length]

    def part(i):
        p = 4 + i * 4
        start = p + struct.unpack_from('<I', pak, p)[0]
        size = struct.unpack_from('<I', pak, 4 + 25 * 4 + i * 4)[0]
        return pak[start:start + size]
    earth_main, earth_half = (part(2), part(3))
    assert earth_main == (EARTH / 'build/font/main.tx').read_bytes()
    assert earth_half == (EARTH / 'build/font/ascii.tx').read_bytes()
    earth_map = json.loads((EARTH_REPORT / 'glyph-map.json').read_text(encoding='utf-8'))
    original = (WORK / 'common/02.bin').read_bytes()
    assert (WORK / 'common/03.bin').read_bytes() == (EARTH / 'common/03.bin').read_bytes()
    alphas = palette(original)[:, 3]
    assert list(alphas) == list(range(0, 256, 17))
    required = set((REPORT / 'final-repertoire.txt').read_text(encoding='utf-8'))
    face = TTFont(FONT)
    cmap = face.getBestCmap()
    missing = [char for char in sorted(required) if ord(char) not in cmap or cmap[ord(char)] == '.notdef']
    face.close()
    assert not missing, missing
    full = sorted((c for c in required if ord(c) > 127))
    elf = (WORK / 'original/EBOOT.elf').read_bytes()[192:]
    keyboard = set(elf[581042:581555].decode('cp932').replace('\x00', ''))
    assigned, used = ({}, set())
    for char in sorted(full, key=lambda c: (c not in keyboard, c)):
        try:
            code = char.encode('cp932')
        except UnicodeEncodeError:
            continue
        if len(code) == 2 and 129 <= code[0] <= 239 and (code not in used):
            assigned[char] = code
            used.add(code)
    available = []
    for hi in list(range(136, 160)) + list(range(224, 235)):
        for lo in list(range(64, 127)) + list(range(128, 253)):
            code = bytes((hi, lo))
            if code in used:
                continue
            try:
                code.decode('cp932')
            except UnicodeDecodeError:
                continue
            available.append(code)
    for char in full:
        if char not in assigned:
            assigned[char] = available.pop(0)
    ordered = sorted(full, key=lambda c: native_key(assigned[c]))
    assert len(set((native_key(assigned[c]) for c in ordered))) == len(full)
    pages = math.ceil(len(full) / 784)
    height = math.ceil(((pages - 1) * 504 + 512) / 8) * 8
    assert height <= 2048 and len(full) * 2 <= 8192
    pixels = np.zeros((height, 512), dtype=np.uint8)
    font = ImageFont.truetype(str(FONT), 132)
    mapping = {c: {'bytes': c.encode('ascii').hex()} for c in required if ord(c) < 128}
    reused = []
    new = []
    for slot, char in enumerate(ordered):
        baseline = 13.5 if 'ａ' <= char <= 'ｚ' or char == 'Ｑ' else 15.5
        if char == '；':
            baseline = 15.25
        mask = render(font, char, 18, alphas, baseline)
        if char in earth_map and 'slot' in earth_map[char]:
            index = earth_map[char]['slot']
            accepted = scalar_cell(earth_main, index % 28 * 18, index // 28 * 18, 18)
            assert np.array_equal(mask, accepted), (char, 'Earth raster differs')
            mask = accepted
            reused.append(char)
        else:
            new.append(char)
        assert char.isspace() or np.any(mask), char
        x, y = (slot % 28 * 18, slot // 28 * 18)
        pixels[y:y + 18, x:x + 18] = mask
        mapping[char] = {'bytes': assigned[char].hex(), 'slot': slot, 'native_key': native_key(assigned[char]), 'mask_sha256': sha(mask.tobytes()), 'baseline': baseline}
    out = WORK / 'build/font'
    out.mkdir(parents=True, exist_ok=True)
    encoded = encode_growing(original, pixels)
    (out / 'main.tx').write_bytes(encoded)
    (out / 'ascii.tx').write_bytes(earth_half)
    reread = (out / 'main.tx').read_bytes()
    for char in full:
        slot = mapping[char]['slot']
        mask = scalar_cell(reread, slot % 28 * 18, slot // 28 * 18, 18)
        assert sha(mask.tobytes()) == mapping[char]['mask_sha256']
    preview = json.loads((REPORT / '字体预览/font-preview-evidence.json').read_text(encoding='utf-8'))['candidates'][1]
    for record in preview['main_records']:
        assert mapping[record['char']]['mask_sha256'] == record['indices_sha256']
    listing = b'\n'.join((b''.join((assigned[c] for c in ordered[i:i + 28])) for i in range(0, len(ordered), 28))) + b'\x00'
    (out / 'glyph-list.bin').write_bytes(listing)
    unicode_table = bytearray((WORK / 'common/00.bin').read_bytes())
    for char, code in assigned.items():
        struct.pack_into('<H', unicode_table, jis(code) * 2, ord(char))
    (out / 'jis-unicode.bin').write_bytes(unicode_table)
    for char in keyboard - {'\x00'}:
        if ord(char) > 127:
            assert assigned[char] == char.encode('cp932'), (char, 'keyboard encoding changed')
    save('glyph-map.json', mapping)
    earth_font = json.loads((EARTH_REPORT / 'font-build.json').read_text(encoding='utf-8'))
    audit = {'font': str(FONT), 'font_sha256': sha(FONT.read_bytes()), 'repertoire': len(required), 'main_glyphs': len(full), 'pages': pages, 'main_texture': [512, height], 'cmap_missing': [], 'main_tx_sha256': sha(reread), 'half_tx_sha256': sha(earth_half), 'earth_accepted_data_sha256': expected['data_sha256'], 'shared_glyphs_identical_to_earth': len(reused), 'additional_wind_glyphs': new, 'halfwidth_atlas_identical_to_earth': True, 'halfwidth_records': earth_font['latin_records'], 'main_raster_px': 16.5, 'half_raster_px': 17, 'baseline_policy': 'CJK and non-descending fullwidth capitals15.5; Q/lowercase13.5; exact Earth accepted masks wherever shared', 'new_glyph_bearing_exception': {'；': 'baseline15.25, quarter-pixel upward bearing correction avoids bottom clipping; unchanged16.5px raster'}, 'main_approved_preview_identical': True, 'all_final_cells_independently_decoded': True, 'keyboard_raw_cp932_preserved': True, 'palette_tail_preserved': True, 'font_index_buffer_required_bytes': len(full) * 2, 'index_buffer_planned_bytes': 8192, 'runtime_tested': False}
    save('font-build.json', audit)
    print(json.dumps({k: v for k, v in audit.items() if k not in ('halfwidth_records', 'additional_wind_glyphs')}, ensure_ascii=False, indent=2))
    print('ADDED', ''.join(new))
    progress(f'风之章全字库完成：所需{len(required)}字无缺字；{len(reused)}个共有全角字形与地之章最终资源逐像素一致，半角TX整文件一致，新增{len(new)}字按相同参数生成；{len(full)}字形原生回读通过。')
if __name__ == '__main__':
    main()
