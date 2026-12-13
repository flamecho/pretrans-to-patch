"""Build the smaller Source Han Sans SC 350 / 16px atlas on the audited v14 base."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import shutil
import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from chronostasia_format import read_res_archive
ROOT = Path(__file__).resolve().parent
AUDIT = ROOT / 'audit_font_candidate_v18_20261203'
VARIABLE_FONT = ROOT / 'audit_font_candidate_v15_20261203' / 'SourceHanSansSC-VF.ttf'
LICENSE = ROOT / 'audit_font_candidate_v15_20261203' / 'LICENSE-SourceHanSans.txt'
BASE_BUILD = ROOT / 'build_release_original_title_v14_20261203'
MAP_SOURCE = ROOT / 'build_release_nonbody_v12_20261202' / 'glyph_map.json'
OUTPUT = ROOT / 'build_release_sourcehan_v18_20261203'
GLYPH_MAP = OUTPUT / 'glyph_map.json'
WEIGHT = 350
FONT_SIZE = 16
BASELINE = 16.5
HORIZONTAL_OFFSET = -1.0
SUPERSAMPLE = 8
CELL_W = 22
CELL_H = 21
GLYPH_BYTES = 231
GLYPH_COUNT = 8836
INTENTIONAL_BLANKS = {'\u200b'}
PALETTE_ALPHA = [0, 4, 7, 10, 13, 12, 14, 15, 16, 6, 8, 10, 11, 12, 14, 16]
PALETTE_FILL = [0] * 9 + list(range(10, 17))

def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def font_metadata() -> dict:
    for path in (VARIABLE_FONT, LICENSE):
        if not path.is_file():
            raise FileNotFoundError(path)
    with TTFont(VARIABLE_FONT) as font:
        cmap = font.getBestCmap()
        version = next((name.toUnicode() for name in font['name'].names if name.nameID == 5))
        axes = {axis.axisTag: [axis.minValue, axis.defaultValue, axis.maxValue] for axis in font['fvar'].axes}
    assert len(cmap) >= 40000
    assert axes.get('wght', [0, 0, 0])[0] <= WEIGHT <= axes['wght'][2]
    return {'family': 'Source Han Sans SC', 'version': version, 'weight_axis': WEIGHT, 'weight_axis_range': axes, 'variable_font': str(VARIABLE_FONT), 'variable_font_sha256': digest(VARIABLE_FONT.read_bytes()), 'unicode_codepoints': len(cmap), 'license': str(LICENSE), 'license_sha256': digest(LICENSE.read_bytes()), 'license_name': 'SIL Open Font License 1.1'}

def make_baker():
    face = ImageFont.truetype(str(VARIABLE_FONT), FONT_SIZE * SUPERSAMPLE)
    face.set_variation_by_axes([WEIGHT])
    alpha = np.asarray(PALETTE_ALPHA, dtype=np.float32) / 16
    fill_levels = np.asarray(PALETTE_FILL, dtype=np.float32) / 16

    def bake(character: str) -> bytes:
        if character in INTENTIONAL_BLANKS:
            return bytes(GLYPH_BYTES)
        mask = Image.new('L', (CELL_W * SUPERSAMPLE, CELL_H * SUPERSAMPLE), 0)
        draw = ImageDraw.Draw(mask)
        advance = face.getlength(character)
        draw.text(((CELL_W * SUPERSAMPLE - advance) / 2 + HORIZONTAL_OFFSET * SUPERSAMPLE, BASELINE * SUPERSAMPLE), character, font=face, fill=255, anchor='ls', stroke_width=2, stroke_fill=255)
        mask = mask.filter(ImageFilter.MaxFilter(3))
        outline = mask.filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.GaussianBlur(radius=2))
        fill = np.asarray(mask.resize((CELL_W, CELL_H), Image.Resampling.LANCZOS), dtype=np.float32) / 255
        edge = np.asarray(outline.resize((CELL_W, CELL_H), Image.Resampling.LANCZOS), dtype=np.float32) / 255
        coverage = np.maximum(fill, edge)
        errors = (coverage[:, :, None] - alpha) ** 2 + (fill[:, :, None] - fill_levels * alpha) ** 2 * 2
        pixels = np.argmin(errors, axis=2).astype(np.uint8).reshape(-1)
        payload = (pixels[::2] | pixels[1::2] << 4).tobytes()
        assert len(payload) == GLYPH_BYTES
        return payload
    return bake

def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f'Refusing to overwrite {OUTPUT}')
    required = (BASE_BUILD / 'RES.DAT', BASE_BUILD / 'FONT0.IMG', MAP_SOURCE)
    for path in required:
        if not path.is_file():
            raise FileNotFoundError(path)
    metadata = font_metadata()
    mapping = json.loads(MAP_SOURCE.read_text(encoding='utf-8'))
    assert len(mapping) == 4228
    with TTFont(VARIABLE_FONT) as font:
        coverage = font.getBestCmap()
    missing = [char for char in mapping if ord(char) not in coverage and char not in INTENTIONAL_BLANKS]
    assert not missing, ('Source Han Sans SC coverage gap', missing)
    OUTPUT.mkdir()
    shutil.copyfile(MAP_SOURCE, GLYPH_MAP)
    original_font = (ROOT / 'FONT0.IMG').read_bytes()
    base_font = (BASE_BUILD / 'FONT0.IMG').read_bytes()
    assert len(original_font) == len(base_font) == GLYPH_BYTES * GLYPH_COUNT
    new_font = bytearray(base_font)
    bake = make_baker()
    used_slots: set[int] = set()
    for number, (character, entry) in enumerate(mapping.items(), 1):
        assert len(entry) == 3
        slot = entry[2]
        assert 0 <= slot < GLYPH_COUNT
        assert slot not in used_slots
        used_slots.add(slot)
        start = slot * GLYPH_BYTES
        new_font[start:start + GLYPH_BYTES] = bake(character)
        if number % 500 == 0 or number == len(mapping):
            print(f'Baked glyphs: {number}/{len(mapping)}', flush=True)
    new_font_bytes = bytes(new_font)
    (OUTPUT / 'FONT0.IMG').write_bytes(new_font_bytes)
    base_res = (BASE_BUILD / 'RES.DAT').read_bytes()
    members = read_res_archive(base_res)
    font_members = [(offset, size) for name, offset, size, _ in members if name == 'FONT0.IMG']
    assert len(font_members) == 1
    font_offset, font_size = font_members[0]
    assert font_size == len(new_font_bytes)
    output_res = bytearray(base_res)
    output_res[font_offset:font_offset + font_size] = new_font_bytes
    output_res_bytes = bytes(output_res)
    assert output_res_bytes[:font_offset] == base_res[:font_offset]
    assert output_res_bytes[font_offset + font_size:] == base_res[font_offset + font_size:]
    (OUTPUT / 'RES.DAT').write_bytes(output_res_bytes)
    for name in ('EBOOT.BIN', 'EBOOT.ELF', 'MES.DAT', 'PARAM.SFO'):
        shutil.copyfile(BASE_BUILD / name, OUTPUT / name)
        assert (OUTPUT / name).read_bytes() == (BASE_BUILD / name).read_bytes()
    assert 'クロノスタシア'.encode('utf-8') in (OUTPUT / 'PARAM.SFO').read_bytes()
    shutil.copyfile(LICENSE, OUTPUT / 'LICENSE-SourceHanSans.txt')
    build_report = {'title_id': 'ULJM06359', 'version': '1.01', 'release': 'v18_sourcehan_sans_sc_350_16px_smooth_outline', 'build_date': '2026-12-03', 'base_build': str(BASE_BUILD), 'font': metadata, 'font_family': 'Source Han Sans SC', 'font_weight': WEIGHT, 'font_size_px': FONT_SIZE, 'font_style': 'weight 350, smoothed black game-cell outline', 'mapped_characters': len(mapping), 'intentionally_blank': ['U+200B ZERO WIDTH SPACE'], 'EBOOT_sha256': digest((OUTPUT / 'EBOOT.BIN').read_bytes()), 'MES_sha256': digest((OUTPUT / 'MES.DAT').read_bytes()), 'RES_sha256': digest(output_res_bytes), 'FONT0_sha256': digest(new_font_bytes), 'PARAM_SFO_sha256': digest((OUTPUT / 'PARAM.SFO').read_bytes()), 'PARAM_SFO_title': 'クロノスタシア', 'PARAM_SFO_unchanged_from_v14': True, 'MES_unchanged_from_v14': True, 'EBOOT_unchanged_from_v14': True, 'RES_changed_region': {'member': 'FONT0.IMG', 'offset': font_offset, 'length': font_size}, 'runtime_tested': False}
    (OUTPUT / 'build_report.json').write_text(json.dumps(build_report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (OUTPUT / 'sourcehan_font_build_audit_v18.json').write_text(json.dumps({'font': metadata, 'bake_parameters': {'cell': [CELL_W, CELL_H], 'font_size_px': FONT_SIZE, 'weight_axis': WEIGHT, 'supersampling': SUPERSAMPLE, 'baseline': BASELINE, 'horizontal_offset_px': HORIZONTAL_OFFSET, 'stroke_width_high_resolution': 2, 'fill_expansion': 'MaxFilter(3)', 'outline_expansion': 'MaxFilter(13), 0.75 px radius; GaussianBlur(2 high-resolution px)', 'resampling': 'LANCZOS', 'palette_alpha': PALETTE_ALPHA, 'palette_fill': PALETTE_FILL}, 'glyph_map_source': str(MAP_SOURCE), 'mapped_characters': len(mapping), 'intentional_blank_characters': ['U+200B ZERO WIDTH SPACE'], 'base_build': str(BASE_BUILD), 'only_font_member_replaced_in_res': True, 'EBOOT_MES_PARAM_SFO_unchanged': True, 'runtime_tested': False}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'build': str(OUTPUT), 'font_family': 'Source Han Sans SC', 'weight': WEIGHT, 'font_size_px': FONT_SIZE, 'mapped_characters': len(mapping), 'FONT0_sha256': digest(new_font_bytes), 'RES_sha256': digest(output_res_bytes), 'runtime_tested': False}, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
