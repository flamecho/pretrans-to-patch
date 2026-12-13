"""Bounded read-only native Console/font metadata audit for this PSP build."""
from __future__ import annotations
import hashlib
import json
import struct
from pathlib import Path
import review_dictionary_definition_layout_r2_20261204 as helper
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
OUTPUT = AUDIT / 'native_console_font_metadata_review_20261204.json'

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def metrics(path):
    tree = read(path)
    glyphs = tree['code']
    maxw, maxh = (float(tree['maxWidth']), float(tree['maxHeight']))
    width_over = [(c, g) for c, g in glyphs.items() if float(g['width']) > maxw or float(g['w']) > maxw]
    height_over = [(c, g) for c, g in glyphs.items() if float(g['h']) > maxh]

    def example(rows):
        preferred = sorted(rows, key=lambda item: (item[0].isspace(), ord(item[0]) > 127, ord(item[0])))
        return [{'char': c, 'codepoint': f'U+{ord(c):04X}', **{k: g[k] for k in ('width', 'height', 'w', 'h', 'a', 'b', 'd')}} for c, g in preferred[:12]]
    return {'path': str(path), 'sha256': sha(path), 'glyph_count': len(glyphs), 'header': {k: tree[k] for k in ('maxWidth', 'maxHeight', 'minWidth', 'minHeight')}, 'glyph_metric_ranges': {k: {'min': min((float(g[k]) for g in glyphs.values())), 'max': max((float(g[k]) for g in glyphs.values()))} for k in ('width', 'height', 'w', 'h', 'a', 'b', 'd')}, 'advance_or_rect_w_exceeding_header_maxWidth': len(width_over), 'rect_h_exceeding_header_maxHeight': len(height_over), 'width_over_examples': example(width_over), 'height_over_examples': example(height_over)}

def main():
    original, production = ([], [])
    for slot in range(6):
        for size in (8, 16, 24):
            for variant in (0, 1):
                name = f'textfont{slot}_{size}_{variant}'
                original.append({'resource': name, **metrics(WORK / f'plain/font_psb/{name}.json')})
                production.append({'resource': name, **metrics(WORK / f'production_fonts_20261204_r3/{name}/readback/{name}.json')})
    elf_path = WORK / 'source/PSP_GAME/SYSDIR/EBOOT.BIN.dec'
    data = elf_path.read_bytes()

    def word(address):
        return struct.unpack_from('<I', data, address - 142618624)[0]
    assert word(143200952) == 2946498560 and word(143200960) == 2946498564
    assert word(143200976) == 60831777 and word(143200984) == 237182333
    assert word(143423016) == 3304390656 and word(143423024) == 3304325124
    assert word(143423060) == 3860070488 and word(143423064) == 3860136020
    assert word(143416036) == 2357330004 and word(143416040) == 2357395544
    assert word(143197920) == 237180601 and word(143197932) == 3349151748
    assert word(143423176) == 2919235712 and word(143415992) == 3296723072
    assert word(143423212) == 2717909188 and word(143423220) == 2717909189
    assert word(143416084) == 2424438980 and word(143416100) == 2424438981
    assert word(143452816) == 3864264728 and word(143452828) == 3858759684
    assert word(143448548) == 2357329944 and word(143448552) == 2357395484
    assert data[1581724:1581733] == b'maxWidth\x00'
    assert data[1581736:1581746] == b'maxHeight\x00'
    out = {'date': '2026-12-04', 'status': 'BOUNDED_STATIC_EVIDENCE_WITH_REMAINING_NATIVE_UNKNOWNS', 'source_elf': {'path': str(elf_path), 'sha256': sha(elf_path)}, 'original_fonts': original, 'production_r3_fonts': production, 'font_metadata_summary': {'original_resources': 36, 'original_glyphs_over_header_maxWidth': sum((x['advance_or_rect_w_exceeding_header_maxWidth'] for x in original)), 'original_resources_with_rect_h_over_maxHeight': sum((x['rect_h_exceeding_header_maxHeight'] > 0 for x in original)), 'production_glyphs_over_header_maxWidth': sum((x['advance_or_rect_w_exceeding_header_maxWidth'] for x in production)), 'header_was_modified_by_this_audit': False, 'interpretation': 'All 36 original fonts keep width and w within maxWidth, so the originals provide NO preexisting-width-overflow proof. Original h can exceed maxHeight; that is a separate vertical metric and cannot prove wider glyphs safe. Original slot3/slot5 nominal16 fonts can declare maxHeight20/18 while code.height stays16, so metadata maxima must not be assumed equal to line pitch.'}, 'proven_console_constructor_defaults': {'spaceX': 0.0, 'spaceY': 0.0, 'scrollSpeed': 0.0, 'eraseLeftEndSpace': False, 'warnOverflow': False, 'scope': 'SQConsole constructor at 0x08891228 uses the MConsole constructor at 0x088c75f4; this is static constructor-path evidence, not a runtime test.', 'proof_chains': ['0x088912b8/12c0 store a zero spacing pair; 12d0 passes it in a3 to MConsole. 0x088c7628/7630 load the pair and 7654/7658 store object+0x58/+0x54. getSpaceY wrapper 0x088906b0 calls pair getter 0x088c5ae4 and returns its second member (+0x58).', 'MConsole constructor 0x088c76c8 zeros object+0x80. getScrollSpeed wrapper 0x088909e8 tailcalls 0x088c5ab4, whose delay slot loads float object+0x80.', 'MConsole constructor 0x088c76ec/76f4 zeros bytes object+0xc4/+0xc5. Registered getEraseLeftEndSpace/getWarnOverflow wrappers reach byte getters 0x088c5b10/5b20 at those offsets.']}, 'font_consumption_proven': {'metadata_loader': 'MPSBFont initializer reads maxWidth/maxHeight by PSB names at native addresses 0x0898529c/0x089852a8, scales them by font X/Y scale and stores object+0x18/+0x1c (0x088cea90/cea9c).', 'global_size_getter': 'Virtual getter 0x088cd9e4 returns the pair at object+0x18/+0x1c; global maxima are consumed, not dead metadata.', 'per_character_size_getter': 'MPSBFont virtual method 0x088ce750 calls lookup 0x088ce2dc with the character; it loads two returned per-character values from lookup result and scales them by object+0x10/+0x14. No maxWidth clamp occurs in this local getter.', 'not_yet_proven': 'The full Console/Indicator pen-step and GPU raster path has not been exhausted. This audit does not yet prove that width>maxWidth is safe everywhere, nor that header.maxHeight is native line pitch. Do not enlarge maxima blindly.'}, 'remaining_layout_unknowns': ['Console explicit newline vertical advance formula and exact initial baseline', 'Console automatic horizontal folding policy; source-string tabs versus visible indentation', 'overflow beyond 128/200px: scroll, clip, or truncate; scrollSpeed=0 alone does not prove any one behavior', 'all consumer paths for PSB maxWidth: whether any path caps glyphs or reserves advance from the global maximum', 'full-font raster bounds for each actual face at final scale'], 'affected_candidates_requiring_height_confirmation': {'dictionary_272x128_16px': {'extra_rows': [{'index': 92, 'rows': 8}, {'index': 145, 'rows': 8}, {'index': 224, 'rows': 7}, {'index': 259, 'rows': 8}, {'index': 283, 'rows': 8}, {'index': 298, 'rows': 6}]}, 'replay_120x200_15px': {'parent_reported_final_rows': [{'index': 45, 'rows': 9}, {'index': 46, 'rows': 9}, {'index': 116, 'rows': 5}], 'status': 'Need the same native line-pitch and overflow proof; source/index decisions are owned by parent.'}}, 'machine_code_evidence': {'sqconsole_default_spacing_pair': helper.mips_listing(data, 143200940, 143201000), 'console_initialization': helper.mips_listing(data, 143422964, 143423268), 'spaceY_binding': helper.mips_listing(data, 143205948, 143206044), 'getSpaceY_wrapper': helper.mips_listing(data, 143197872, 143197964), 'getSpace_pair': helper.mips_listing(data, 143416036, 143416056), 'scrollSpeed_getter_wrapper': helper.mips_listing(data, 143198696, 143198764), 'scroll_and_flag_native_getters': helper.mips_listing(data, 143415980, 143416104), 'font_global_maxima_loader': helper.mips_listing(data, 143452660, 143452832), 'font_global_size_getter': helper.mips_listing(data, 143448548, 143448568), 'font_per_character_size_getter': helper.mips_listing(data, 143451984, 143452084)}, 'decoder_limit': 'The embedded scalar decoder leaves unfamiliar opcodes explicit. COP1 operands are retained raw; descriptions above use checked words, not guessed mnemonic replacements.', 'script_sha256': sha(__file__), 'native_resources_modified': False, 'runtime_tested': False}
    OUTPUT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(out['font_metadata_summary'], ensure_ascii=False, indent=2))
    print(str(OUTPUT))
if __name__ == '__main__':
    main()
