"""Restore the baseline blank U+200B glyph without changing visible glyphs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_7959bc26cb as _ptp_config
from dataclasses import asdict
from pathlib import Path
import hashlib
import json
import struct
from PIL import Image, ImageChops
from fontTools.ttLib import TTFont
from intake import ROOT, REPORT, progress, save
from native_font_sample import NativeFont, decode_bc4_block, encode_bc4
from audit_native_font import decode_sheets

def main():
    source = ROOT / 'font_full_v3/main.bffnt'
    destination = ROOT / 'font_full_v3r2'
    assert not destination.exists()
    before = NativeFont(source.read_bytes())
    baseline = NativeFont((ROOT / 'baseline_font_members/main.bffnt').read_bytes())
    char = '\u200b'
    assert baseline.glyph(char).getbbox() is None
    index, sheet, left, top = before.box(char)
    original_width = baseline.font.get_char_width(baseline.font.char_map[ord(char)])
    assert asdict(original_width) == {'left': 0, 'glyph_width': 1, 'char_width': 1}
    source_face = TTFont(_ptp_config.value('input_0cfc481d67'))
    cmap = source_face.getBestCmap()
    missing_source_outlines = sorted(set(before.font.char_map) - set(cmap))
    assert missing_source_outlines == [8203], missing_source_outlines
    data = bytearray(before.data)
    blocks = {}
    for y in range(62):
        ry = 1023 - top - y
        for x in range(55):
            rx = left + x
            address = before.address(sheet, rx // 4, ry // 4)
            if address not in blocks:
                blocks[address] = bytearray(decode_bc4_block(before.data[address:address + 8]))
            blocks[address][ry % 4 * 4 + rx % 4] = 0
    for address, values in blocks.items():
        data[address:address + 8] = encode_bc4(values)
    cwdh = before.font.finf.cwdh_offset - 8
    struct.pack_into('<bBB', data, cwdh + 16 + 3 * index, original_width.left, original_width.glyph_width, original_width.char_width)
    after = NativeFont(bytes(data))
    assert after.glyph(char).getbbox() is None
    assert asdict(after.font.get_char_width(index)) == asdict(original_width)
    assert before.font.char_map == after.font.char_map
    old_sheets, new_sheets = (decode_sheets(before), decode_sheets(after))
    unchanged = 0
    for cp, glyph_index in before.font.char_map.items():
        c = chr(cp)
        if c == char:
            continue
        _, layer, x, y = before.box(c)
        a = old_sheets[layer].crop((x, y, x + 55, y + 62))
        b = new_sheets[layer].crop((x, y, x + 55, y + 62))
        assert ImageChops.difference(a, b).getbbox() is None, ('Neighbor changed', c)
        assert asdict(before.font.get_char_width(glyph_index)) == asdict(after.font.get_char_width(glyph_index))
        unchanged += 1
    assert unchanged == 10729
    destination.mkdir()
    target = destination / 'main.bffnt'
    with target.open('xb') as stream:
        stream.write(data)
    metrics = json.loads((ROOT / 'font_full_v3/metrics.json').read_text(encoding='utf-8'))
    metrics[char].update({'left': 0, 'glyph_width': 1, 'advance': 1, 'bbox': None, 'mask_sha256': hashlib.sha256(bytes(55 * 62)).hexdigest(), 'nonprinting_preserved_from_baseline': True})
    save(destination / 'metrics.json', metrics)
    record = {'status': 'PASS', 'character': 'U+200B', 'source_font_has_outline': False, 'baseline_widths_restored': asdict(original_width), 'blank_native_bitmap_verified': True, 'other_glyph_pixels_and_widths_unchanged': unchanged, 'all_mappings_unchanged': True, 'input': str(source), 'file': str(target), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(), 'actual_font_outline_coverage_checked': len(cmap), 'missing_source_outlines_handled_as_nonprinting': ['U+200B'], 'text_or_soft_lf_changed': False, 'runtime_tested': False}
    save(REPORT / '零宽字符定点修复核验.json', record)
    progress(_ptp_config.value('text_data_6ba8945b11'))
    print(json.dumps(record, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
