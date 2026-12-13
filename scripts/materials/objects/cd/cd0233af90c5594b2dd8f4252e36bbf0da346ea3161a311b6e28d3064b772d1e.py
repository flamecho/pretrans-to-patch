"""Independent static readback for the smaller Source Han Sans SC v16 atlas."""
from __future__ import annotations
import _ptp_source_config_71baaf8fed as _ptp_config
import hashlib
import json
from pathlib import Path
import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from build_sourcehan_font_only_v18 import AUDIT, BASELINE, BASE_BUILD, CELL_H, CELL_W, FONT_SIZE, GLYPH_BYTES, GLYPH_MAP, GLYPH_COUNT, HORIZONTAL_OFFSET, INTENTIONAL_BLANKS, LICENSE, OUTPUT, PALETTE_ALPHA, PALETTE_FILL, ROOT, SUPERSAMPLE, VARIABLE_FONT, WEIGHT
from chronostasia_format import read_res_archive
SENTENCE = '请为主人公决定昵称。'
PREVIEW_CHARS = '世界時間主名前私心愛'
BLANK_ALLOWED = {' ', '\u3000', '\t'} | INTENTIONAL_BLANKS

def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def glyph_index(character: str) -> int:
    lead, trail = character.encode('cp932')
    lead_index = lead - (129 if lead < 161 else 193)
    return lead_index * 188 + trail - 64 - (trail >= 128)

def unpack(payload: bytes) -> np.ndarray:
    raw = np.frombuffer(payload, dtype=np.uint8)
    pixels = np.empty(raw.size * 2, dtype=np.uint8)
    pixels[0::2] = raw & 15
    pixels[1::2] = raw >> 4
    return pixels.reshape(CELL_H, CELL_W)

def make_independent_baker():
    face = ImageFont.truetype(str(VARIABLE_FONT), FONT_SIZE * SUPERSAMPLE)
    face.set_variation_by_axes([WEIGHT])
    alpha = np.asarray(PALETTE_ALPHA, dtype=np.float32) / 16
    fill_levels = np.asarray(PALETTE_FILL, dtype=np.float32) / 16

    def bake(character: str) -> bytes:
        if character in INTENTIONAL_BLANKS:
            return bytes(GLYPH_BYTES)
        mask = Image.new('L', (CELL_W * SUPERSAMPLE, CELL_H * SUPERSAMPLE), 0)
        draw = ImageDraw.Draw(mask)
        draw.text(((CELL_W * SUPERSAMPLE - face.getlength(character)) / 2 + HORIZONTAL_OFFSET * SUPERSAMPLE, BASELINE * SUPERSAMPLE), character, font=face, fill=255, anchor='ls', stroke_width=2, stroke_fill=255)
        mask = mask.filter(ImageFilter.MaxFilter(3))
        outer = mask.filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.GaussianBlur(radius=2))
        fill = np.asarray(mask.resize((CELL_W, CELL_H), Image.Resampling.LANCZOS), dtype=np.float32) / 255
        edge = np.asarray(outer.resize((CELL_W, CELL_H), Image.Resampling.LANCZOS), dtype=np.float32) / 255
        coverage = np.maximum(fill, edge)
        cost = (coverage[:, :, None] - alpha) ** 2 + (fill[:, :, None] - fill_levels * alpha) ** 2 * 2
        indices = np.argmin(cost, axis=2).astype(np.uint8).reshape(-1)
        return (indices[::2] | indices[1::2] << 4).tobytes()
    return bake

def palette_rgba() -> np.ndarray:
    alpha = np.asarray(PALETTE_ALPHA, dtype=np.uint16)
    fill = np.asarray(PALETTE_FILL, dtype=np.uint16)
    result = np.zeros((16, 4), dtype=np.uint8)
    result[:, :3] = fill[:, None] * 255 // 16
    result[:, 3] = alpha * 255 // 16
    return result

def make_preview(source_font: bytes, output_font: bytes, mapping: dict[str, list[int]]) -> Path:
    color_table = palette_rgba()

    def image_from_font(payload: bytes, text: str, mapping_data: dict[str, list[int]]) -> Image.Image:
        result = Image.new('RGBA', (CELL_W * len(text), CELL_H))
        for position, character in enumerate(text):
            if character in mapping_data:
                slot = mapping_data[character][2]
            else:
                slot = glyph_index(character)
            start = slot * GLYPH_BYTES
            cell = payload[start:start + GLYPH_BYTES]
            image = Image.fromarray(color_table[unpack(cell)])
            result.alpha_composite(image, (position * CELL_W, 0))
        background = Image.new('RGBA', result.size, '#697177')
        background.alpha_composite(result)
        return background.convert('RGB')
    original_line = image_from_font(source_font, PREVIEW_CHARS, {})
    new_line = image_from_font(output_font, PREVIEW_CHARS, mapping)
    sentence_line = image_from_font(output_font, SENTENCE, mapping)
    label = ImageFont.truetype(_ptp_config.value('input_056f146bd1'), 14)
    canvas = Image.new('RGB', (max(760, sentence_line.width * 3 + 40), 370), '#ecebe7')
    draw = ImageDraw.Draw(canvas)
    draw.text((18, 12), '原版游戏字库 vs v18 缩小思源黑体（真实字库读回）', font=label, fill='#20242a')
    draw.text((18, 42), '上：原版 FONT0.IMG；中：v18 思源黑体 SC 350 / 16px，柔和黑描边，向左下微调；下：译文句子实际字形。', font=label, fill='#30343b')
    top_lines = ((original_line, 76), (new_line, 166), (sentence_line, 256))
    for image, y in top_lines:
        enlarged = image.resize((image.width * 3, image.height * 3), Image.Resampling.NEAREST)
        canvas.paste(enlarged, (18, y))
    preview = AUDIT / 'v18_原版字库与缩小思源实际读回.png'
    canvas.save(preview)
    return preview

def main() -> None:
    source_map = json.loads((ROOT / 'build_release_nonbody_v12_20261202' / 'glyph_map.json').read_text(encoding='utf-8'))
    mapping = json.loads(GLYPH_MAP.read_text(encoding='utf-8'))
    assert mapping == source_map
    assert len(mapping) == 4228
    assert len({entry[2] for entry in mapping.values()}) == len(mapping)
    with TTFont(VARIABLE_FONT) as ttf:
        cmap = ttf.getBestCmap()
        missing = [character for character in mapping if ord(character) not in cmap and character not in INTENTIONAL_BLANKS]
        notdef = [character for character in mapping if character in cmap and ttf.getGlyphID(cmap[ord(character)]) == 0]
    assert not missing
    assert not notdef
    original_font = (ROOT / 'FONT0.IMG').read_bytes()
    base_font = (BASE_BUILD / 'FONT0.IMG').read_bytes()
    output_font = (OUTPUT / 'FONT0.IMG').read_bytes()
    expected_size = GLYPH_BYTES * GLYPH_COUNT
    assert len(original_font) == len(base_font) == len(output_font) == expected_size
    bake = make_independent_baker()
    mapped_slots: set[int] = set()
    changed_from_base = 0
    for number, (character, entry) in enumerate(mapping.items(), 1):
        slot = entry[2]
        assert slot == glyph_index_from_pair(entry[0], entry[1])
        assert output_font[slot * GLYPH_BYTES:(slot + 1) * GLYPH_BYTES] == bake(character)
        actual_pixels = unpack(output_font[slot * GLYPH_BYTES:(slot + 1) * GLYPH_BYTES])
        if character not in BLANK_ALLOWED:
            assert np.any(actual_pixels)
        if output_font[slot * GLYPH_BYTES:(slot + 1) * GLYPH_BYTES] != base_font[slot * GLYPH_BYTES:(slot + 1) * GLYPH_BYTES]:
            changed_from_base += 1
        mapped_slots.add(slot)
        if number % 500 == 0 or number == len(mapping):
            print(f'Verified baked glyphs: {number}/{len(mapping)}', flush=True)
    untouched = 0
    for slot in range(GLYPH_COUNT):
        if slot in mapped_slots:
            continue
        start = slot * GLYPH_BYTES
        end = start + GLYPH_BYTES
        assert output_font[start:end] == original_font[start:end], slot
        untouched += 1
    eboot = (OUTPUT / 'EBOOT.ELF').read_bytes()
    ascii_map = eboot[776960:777150]
    assert len(ascii_map) == 95 * 2
    for index in range(95):
        pair = ascii_map[index * 2:(index + 1) * 2]
        character = pair.decode('cp932')
        assert bytes(mapping[character][:2]) == pair
    base_res = (BASE_BUILD / 'RES.DAT').read_bytes()
    output_res = (OUTPUT / 'RES.DAT').read_bytes()
    base_members = read_res_archive(base_res)
    output_members = read_res_archive(output_res)
    assert [member[0] for member in output_members] == [member[0] for member in base_members]
    changed_members = []
    for (name, offset, size, _), (_, old_offset, old_size, _) in zip(output_members, base_members):
        data = output_res[offset:offset + size]
        previous = base_res[old_offset:old_offset + old_size]
        if name == 'FONT0.IMG':
            assert data == output_font
            assert size == old_size == expected_size
            assert data != previous
            changed_members.append(name)
        else:
            assert data == previous, name
    assert changed_members == ['FONT0.IMG']
    for name in ('EBOOT.BIN', 'EBOOT.ELF', 'MES.DAT', 'PARAM.SFO'):
        assert (OUTPUT / name).read_bytes() == (BASE_BUILD / name).read_bytes()
    assert 'クロノスタシア'.encode('utf-8') in (OUTPUT / 'PARAM.SFO').read_bytes()
    assert LICENSE.is_file() and b'SIL Open Font License' in LICENSE.read_bytes()
    preview = make_preview(original_font, output_font, mapping)
    report = {'date': '2026-12-03', 'build': str(OUTPUT), 'font_family': 'Source Han Sans SC', 'font_weight_axis': WEIGHT, 'font_size_px': FONT_SIZE, 'baseline': BASELINE, 'horizontal_offset_px': HORIZONTAL_OFFSET, 'variable_font_sha256': digest(VARIABLE_FONT.read_bytes()), 'license_sha256': digest(LICENSE.read_bytes()), 'font0_sha256': digest(output_font), 'font0_readback_from_res_matches': True, 'mapped_characters': len(mapping), 'glyphs_matching_independent_bake': len(mapping), 'missing_glyphs': missing, 'notdef_glyphs': notdef, 'mapped_glyphs_different_from_v14': changed_from_base, 'unused_native_glyphs_preserved': untouched, 'ascii_conversion_glyphs_verified': 95, 'changed_res_members': changed_members, 'mes_unchanged_from_v14': True, 'eboot_and_original_title_unchanged_from_v14': True, 'param_sfo_title': 'クロノスタシア', 'license_included': True, 'visual_readback': str(preview), 'runtime_tested': False, 'errors': 0}
    report_path = AUDIT / 'sourcehan_font_verification_v18.json'
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)

def glyph_index_from_pair(lead: int, trail: int) -> int:
    lead_index = lead - (129 if lead < 161 else 193)
    return lead_index * 188 + trail - 64 - (trail >= 128)
if __name__ == '__main__':
    main()
