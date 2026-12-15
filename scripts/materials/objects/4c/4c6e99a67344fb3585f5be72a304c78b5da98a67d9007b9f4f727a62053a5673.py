"""Bake Water native TX4 cells from the accepted series face; read every cell back."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import hashlib
import json
import math
import struct
import sys
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from resume_intake import WORK, REPORT, save, progress
from font_codec import dimensions, palette, render, scalar_cell
from fontTools.ttLib import TTFont
from PIL import ImageFont
import numpy as np
EARTH = ROOT.parent / _ptp_config.value('input_0908122963')
EARTH_REPORT = REPORT.parent / 'Solomon_Earth_PSP_汉化_20261206'
FONT = ROOT.parent / 'resources/fonts/Solomon_Wind_PSP_candidates_20261206/SourceHanSansSC-Medium.otf'

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def native_key(code):
    return ((code[0] - 256 if code[0] > 127 else code[0]) << 8) + (code[1] - 256 if code[1] > 127 else code[1])

def jis(code):
    hi, lo = code
    row = (hi - (129 if hi < 160 else 193)) * 2 + 33
    return row + 1 << 8 | lo - 126 if lo >= 159 else row << 8 | lo - (32 if lo > 127 else 31)

def encode_growing(original, pixels):
    height, width = pixels.shape
    old_width, old_height = dimensions(original)
    head = bytearray(original[:48])
    struct.pack_into('<H', head, 14, 1 << math.ceil(math.log2(height)))
    struct.pack_into('<HH', head, 22, width, height)
    rows = pixels[:, ::2] | pixels[:, 1::2] << 4
    packed = rows.reshape(height // 8, 8, width // 32, 16).transpose(0, 2, 1, 3).tobytes()
    struct.pack_into('<I', head, 32, 48 + len(packed) + 64)
    return bytes(head) + packed + original[48 + old_width * old_height // 2:]

def main():
    inputs = json.loads((REPORT / 'font-inputs.json').read_text(encoding='utf-8'))
    assert inputs['authorization'] == 'Use same final accepted Earth/Wind/Fire font'
    assert inputs['native_glyph_list_format'] == 'LF every 28 glyphs, terminal NUL'
    assert sha(FONT.read_bytes()) == '1df61d31687d04fd2f928a3bb6ca6cd61f0e988cc267cf317f32406edbb49f70'
    keyboard = set(inputs['keyboard']) - {'\x00'}
    frozen_path = REPORT / inputs.get('translation_frozen_path', 'translation-frozen.json')
    assert sha(frozen_path.read_bytes()) == inputs['translation_frozen_sha256']
    frozen = json.loads(frozen_path.read_text(encoding='utf-8'))
    required = set(''.join((row['target_frozen'] for row in frozen))) | keyboard
    required.update('春花月天地心夢愛物語，。…―「」ＢＧＭＱｇｙ０１')
    required.update((chr(code) for code in range(32, 127)))
    required.difference_update('\r\n\t\x00')
    face = TTFont(FONT)
    cmap = face.getBestCmap()
    missing = [c for c in sorted(required) if ord(c) not in cmap or cmap[ord(c)] == '.notdef']
    face.close()
    assert not missing, missing
    original = (WORK / 'common/02.bin').read_bytes()
    original_half = (WORK / 'common/03.bin').read_bytes()
    reference_main = (EARTH / 'build/font/main.tx').read_bytes()
    reference_half = (EARTH / 'build/font/ascii.tx').read_bytes()
    assert sha(reference_main) == '967d14a732b310624d981c7fe3a1e0e5f2fa62a96758a23a2acb03e7aa78fe3d'
    assert sha(reference_half) == 'e792a569d3fd9fee238949f1e24e99b29efd0e23b524b3969e84f9a6ef01fe06'
    assert palette(original).tolist() == palette(reference_main).tolist()
    assert palette(original_half).tolist() == palette(reference_half).tolist()
    reference_map = json.loads((EARTH_REPORT / 'glyph-map.json').read_text(encoding='utf-8'))
    reference_audit = json.loads((EARTH_REPORT / 'font-build.json').read_text(encoding='utf-8'))
    full = sorted((c for c in required if ord(c) > 127))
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
            assert available
            assigned[char] = available.pop(0)
    for char in keyboard:
        if ord(char) > 127:
            assert assigned[char] == char.encode('cp932'), char
    ordered = sorted(full, key=lambda c: native_key(assigned[c]))
    assert len(set((native_key(assigned[c]) for c in ordered))) == len(full)
    pages = math.ceil(len(full) / 784)
    height = math.ceil(((pages - 1) * 504 + 512) / 8) * 8
    assert height <= 2048 and len(full) * 2 <= inputs['native_index_buffer_bytes']
    pixels = np.zeros((height, 512), dtype=np.uint8)
    font = ImageFont.truetype(str(FONT), 132)
    alphas = palette(original)[:, 3]
    mapping = {c: {'bytes': c.encode('ascii').hex()} for c in required if ord(c) < 128}
    reused, new = ([], [])
    for slot, char in enumerate(ordered):
        baseline = 13.5 if 'ａ' <= char <= 'ｚ' or char == 'Ｑ' else 15.5
        if char == '；':
            baseline = 15.25
        mask = render(font, char, 18, alphas, baseline)
        if char in reference_map and 'slot' in reference_map[char]:
            previous = reference_map[char]['slot']
            accepted = scalar_cell(reference_main, previous % 28 * 18, previous // 28 * 18, 18)
            assert np.array_equal(mask, accepted), (char, 'Changed accepted glyph')
            mask = accepted
            reused.append(char)
        else:
            new.append(char)
        assert char.isspace() or np.any(mask), (char, 'Blank visible glyph')
        x, y = (slot % 28 * 18, slot // 28 * 18)
        pixels[y:y + 18, x:x + 18] = mask
        mapping[char] = {'bytes': assigned[char].hex(), 'slot': slot, 'native_key': native_key(assigned[char]), 'mask_sha256': sha(mask.tobytes()), 'baseline': baseline}
    output = WORK / 'build/font'
    output.mkdir(parents=True, exist_ok=True)
    encoded = encode_growing(original, pixels)
    (output / 'main.tx').write_bytes(encoded)
    (output / 'ascii.tx').write_bytes(reference_half)
    reopened = (output / 'main.tx').read_bytes()
    for char in full:
        slot = mapping[char]['slot']
        assert sha(scalar_cell(reopened, slot % 28 * 18, slot // 28 * 18, 18).tobytes()) == mapping[char]['mask_sha256']
    listing = b'\n'.join((b''.join((assigned[c] for c in ordered[i:i + 28])) for i in range(0, len(ordered), 28))) + b'\x00'
    (output / 'glyph-list.bin').write_bytes(listing)
    unicode_table = bytearray((WORK / 'common/00.bin').read_bytes())
    for char, code in assigned.items():
        struct.pack_into('<H', unicode_table, 2 * jis(code), ord(char))
    (output / 'jis-unicode.bin').write_bytes(unicode_table)
    save('glyph-map.json', mapping)
    (REPORT / 'frozen-repertoire.txt').write_text(''.join(sorted(required)), encoding='utf-8')
    audit = {'font': str(FONT), 'font_sha256': sha(FONT.read_bytes()), 'repertoire': len(required), 'main_glyphs': len(full), 'pages': pages, 'main_texture': [512, height], 'cmap_missing': [], 'main_tx_sha256': sha(encoded), 'main_tx_bytes': len(encoded), 'half_tx_sha256': sha(reference_half), 'glyph_list_bytes': len(listing), 'glyph_list_sha256': sha(listing), 'jis_unicode_sha256': sha(unicode_table), 'shared_glyphs_identical_to_earth': len(reused), 'additional_water_glyphs': new, 'halfwidth_atlas_identical_to_earth': True, 'halfwidth_records': reference_audit['latin_records'], 'main_raster_px': 16.5, 'half_raster_px': 17, 'baseline_policy': 'Same accepted series glyphs: CJK/capitals15.5; Q/lowercase13.5; semicolon15.25', 'native_glyph_list_format': inputs['native_glyph_list_format'], 'font_inputs': inputs, 'all_final_cells_independently_decoded': True, 'keyboard_raw_cp932_preserved': True, 'palette_tail_preserved': True, 'runtime_tested': False}
    save('font-build.json', audit)
    progress(f'水之章全字库完成：{len(required)}字符无缺字，{len(full)}主字形；{len(reused)}字与地之章最终字格逐像素一致、半角整TX一致，全部字格经独立原生寻址解码核验。')
    print(json.dumps({k: v for k, v in audit.items() if k not in ('halfwidth_records', 'additional_water_glyphs', 'font_inputs')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
