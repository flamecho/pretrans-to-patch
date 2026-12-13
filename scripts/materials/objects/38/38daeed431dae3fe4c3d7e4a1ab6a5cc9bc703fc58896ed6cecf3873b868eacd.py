"""Fire-specific font mapping, exact approved masks and native TX readback."""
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
sys.path.insert(0, _ptp_config.value('input_378300ed12'))
from font_codec import decode, palette, render, scalar_cell
from fontTools.ttLib import TTFont
from PIL import ImageFont
import numpy as np
EARTH = Path(_ptp_config.value('input_e20c42ed23'))
ER = Path(_ptp_config.value('input_b2af432cf7'))
FONT = Path(_ptp_config.value('input_4e3750eda2'))

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def native_key(code):
    return ((code[0] - 256 if code[0] >= 128 else code[0]) << 8) + (code[1] - 256 if code[1] >= 128 else code[1])

def jis(code):
    hi, lo = code
    row = (hi - (129 if hi < 160 else 193)) * 2 + 33
    return row + 1 << 8 | lo - 126 if lo >= 159 else row << 8 | lo - (32 if lo > 127 else 31)

def encode_growing(original, pixels):
    h, w = pixels.shape
    ow, oh = struct.unpack_from('<HH', original, 22)
    head = bytearray(original[:48])
    struct.pack_into('<H', head, 14, 1 << math.ceil(math.log2(h)))
    struct.pack_into('<HH', head, 22, w, h)
    rows = pixels[:, ::2] | pixels[:, 1::2] << 4
    packed = rows.reshape(h // 8, 8, w // 32, 16).transpose(0, 2, 1, 3).tobytes()
    struct.pack_into('<I', head, 32, 48 + len(packed) + 64)
    return bytes(head) + packed + original[48 + ow * oh // 2:]

def main():
    state = json.loads((REPORT / '当前状态.json').read_text(encoding='utf-8'))
    assert state['font_preview_approved'] is True
    assert sha(FONT.read_bytes()) == '1df61d31687d04fd2f928a3bb6ca6cd61f0e988cc267cf317f32406edbb49f70'
    required = set((REPORT / 'frozen-repertoire.txt').read_text(encoding='utf-8'))
    face = TTFont(FONT)
    cmap = face.getBestCmap()
    missing = [c for c in sorted(required) if ord(c) not in cmap or cmap[ord(c)] == '.notdef']
    face.close()
    assert not missing, missing
    full = sorted((c for c in required if ord(c) > 127))
    elf = (WORK / 'original/EBOOT.elf').read_bytes()[192:]
    keyboard = set(elf[514134:514647].decode('cp932').replace('\x00', ''))
    assigned, used = ({}, set())
    for c in sorted(full, key=lambda c: (c not in keyboard, c)):
        try:
            code = c.encode('cp932')
        except UnicodeEncodeError:
            continue
        if len(code) == 2 and 129 <= code[0] <= 239 and (code not in used):
            assigned[c] = code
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
    for c in full:
        if c not in assigned:
            assigned[c] = available.pop(0)
    ordered = sorted(full, key=lambda c: native_key(assigned[c]))
    assert len(set((native_key(assigned[c]) for c in ordered))) == len(full)
    for c in keyboard:
        if ord(c) > 127:
            assert assigned[c] == c.encode('cp932'), c
    original = (WORK / 'font-original/main.tx').read_bytes()
    half_original = (WORK / 'font-original/half.tx').read_bytes()
    assert sha(original) == '3cbaf60574b0c7ea4bbc92038c5c3c6a06d8f4d9b5fafc59beade77dffae67b4'
    assert sha(half_original) == 'e75f40a6678747ef0b150b7a330e3efa6de951e4129d9f35e19b7ccb13b11f9a'
    earth_main = (EARTH / 'build/font/main.tx').read_bytes()
    earth_half = (EARTH / 'build/font/ascii.tx').read_bytes()
    assert sha(earth_main) == '967d14a732b310624d981c7fe3a1e0e5f2fa62a96758a23a2acb03e7aa78fe3d'
    assert sha(earth_half) == 'e792a569d3fd9fee238949f1e24e99b29efd0e23b524b3969e84f9a6ef01fe06'
    assert palette(half_original).tolist() == palette(earth_half).tolist()
    earth_map = json.loads((ER / 'glyph-map.json').read_text(encoding='utf-8'))
    earth_audit = json.loads((ER / 'font-build.json').read_text(encoding='utf-8'))
    alphas = palette(original)[:, 3]
    pages = math.ceil(len(full) / 784)
    height = math.ceil(((pages - 1) * 504 + 512) / 8) * 8
    assert height <= 2048
    pixels = np.zeros((height, 512), dtype=np.uint8)
    font = ImageFont.truetype(str(FONT), 132)
    mapping = {c: {'bytes': c.encode('ascii').hex()} for c in required if ord(c) < 128}
    reused, new = ([], [])
    for slot, c in enumerate(ordered):
        baseline = 13.5 if 'ａ' <= c <= 'ｚ' or c == 'Ｑ' else 15.5
        if c == '；':
            baseline = 15.25
        mask = render(font, c, 18, alphas, baseline)
        if c in earth_map and 'slot' in earth_map[c]:
            old = earth_map[c]['slot']
            accepted = scalar_cell(earth_main, old % 28 * 18, old // 28 * 18, 18)
            assert np.array_equal(mask, accepted), (c, 'changed accepted raster')
            reused.append(c)
            mask = accepted
        else:
            new.append(c)
        assert c.isspace() or np.any(mask), (c, 'blank glyph')
        x, y = (slot % 28 * 18, slot // 28 * 18)
        pixels[y:y + 18, x:x + 18] = mask
        mapping[c] = {'bytes': assigned[c].hex(), 'slot': slot, 'native_key': native_key(assigned[c]), 'mask_sha256': sha(mask.tobytes()), 'baseline': baseline}
    out = WORK / 'build/font'
    out.mkdir(parents=True, exist_ok=True)
    main_blob = encode_growing(original, pixels)
    (out / 'main.tx').write_bytes(main_blob)
    (out / 'ascii.tx').write_bytes(earth_half)
    reopened = (out / 'main.tx').read_bytes()
    for c in full:
        slot = mapping[c]['slot']
        assert sha(scalar_cell(reopened, slot % 28 * 18, slot // 28 * 18, 18).tobytes()) == mapping[c]['mask_sha256']
    approved = json.loads((REPORT / '字体预览/font-preview-evidence.json').read_text(encoding='utf-8'))
    for r in approved['main_records']:
        assert mapping[r['char']]['mask_sha256'] == r['mask_sha256']
    for r in approved['half_records']:
        assert sha(scalar_cell(earth_half, r['x'], r['y'], r['width']).tobytes()) == r['mask_sha256']
    listing = b''.join((assigned[c] for c in ordered)) + b'\x00'
    assert len(listing) == 2 * len(full) + 1 and b'\n' not in listing
    (out / 'glyph-list.bin').write_bytes(listing)
    raw = next((WORK / 'members').glob('00001_*')).read_bytes()
    unicode_table = bytearray(raw[:131072])
    for c, code in assigned.items():
        struct.pack_into('<H', unicode_table, 2 * jis(code), ord(c))
    (out / 'jis-unicode.bin').write_bytes(unicode_table)
    save('glyph-map.json', mapping)
    report = {'font': str(FONT), 'font_sha256': sha(FONT.read_bytes()), 'repertoire': len(required), 'main_glyphs': len(full), 'pages': pages, 'main_texture': [512, height], 'cmap_missing': [], 'main_tx_sha256': sha(reopened), 'half_tx_sha256': sha(earth_half), 'main_tx_bytes': len(reopened), 'glyph_list_bytes': len(listing), 'glyph_list_sha256': sha(listing), 'glyph_list_format': 'Fire ELF contiguous signed-key CP932 pairs + terminal NUL, no LF', 'jis_unicode_sha256': sha(unicode_table), 'shared_glyphs_identical_to_earth': len(reused), 'additional_fire_glyphs': new, 'halfwidth_atlas_identical_to_earth': True, 'halfwidth_records': earth_audit['latin_records'], 'main_raster_px': 16.5, 'half_raster_px': 17, 'baseline_policy': 'same exact accepted Earth/Wind glyphs where shared; CJK/capitals15.5, Q/lowercase13.5; fullwidth semicolon15.25', 'main_approved_preview_identical': True, 'all_final_cells_independently_decoded': True, 'keyboard_raw_cp932_preserved': True, 'palette_tail_preserved': True, 'runtime_tested': False}
    save('font-build.json', report)
    print(json.dumps({k: v for k, v in report.items() if k not in ('halfwidth_records', 'additional_fire_glyphs')}, ensure_ascii=False, indent=2))
    progress(f'用户已确认火之章字库预览；全字库已制作并原生回读：{len(required)}字符无缺字，{len(full)}主字形4页，{len(reused)}字与地/风验收字形完全一致；半角整TX保持一致，键盘原CP932码保留。')
if __name__ == '__main__':
    main()
