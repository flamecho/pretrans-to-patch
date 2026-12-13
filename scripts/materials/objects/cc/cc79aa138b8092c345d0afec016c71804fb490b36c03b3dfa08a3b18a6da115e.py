"""Independent native lookup/cache/placement probes; no game startup."""
from collections import Counter
import hashlib
import json
import struct
from full_font import W, BUILD, FullFont, NativeFull, write_json
from smooth_palette_v7 import NativeSmooth
from native_font_check import RET
from unicorn.mips_const import UC_MIPS_REG_SP, UC_MIPS_REG_RA, UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_PC, UC_MIPS_REG_V0

def main():
    raw = (BUILD / 'N2_full_required.uf').read_bytes()
    mapping = json.loads((BUILD / 'character_keys.json').read_text(encoding='utf8'))
    native = NativeFull(raw, mapping)
    palette = NativeSmooth.check_palettes(native)
    metrics = {}
    ctx_address, text_address, list_address = (166854656, 166858752, 166862848)
    for i, (char, key) in enumerate(mapping.items()):
        font = native.font
        width, height, length, offset = font.record(font.index(char))
        assert native.lookup(key) == (1, (width, height))
        assert native.decoded_cache_indices(char) == font.indices(char), char
        if not char.isspace():
            assert any((index for row in font.indices(char) for index in row)), char
        u = native.uc
        context = bytearray(64)
        struct.pack_into('<f', context, 8, 1.0)
        struct.pack_into('<I', context, 24, list_address)
        u.mem_write(ctx_address, bytes(context))
        u.mem_write(text_address, font.encode(char) + b'\x00')
        u.mem_write(153219264, bytes(65536))
        u.mem_write(153698184, bytes(294 * 4))
        u.reg_write(UC_MIPS_REG_SP, 167739392)
        u.reg_write(UC_MIPS_REG_RA, RET)
        u.reg_write(UC_MIPS_REG_A0, 0)
        u.reg_write(UC_MIPS_REG_A1, ctx_address)
        u.reg_write(UC_MIPS_REG_A2, text_address)
        u.emu_start(142767112, RET, count=200000)
        assert u.reg_read(UC_MIPS_REG_PC) == RET, char
        advance = struct.unpack('<h', u.mem_read(ctx_address + 20, 2))[0]
        assert advance >= 0
        metrics[char] = dict(advance_scale_1=advance, width=width, height=height, key=key, native_result=u.reg_read(UC_MIPS_REG_V0))
        if i % 400 == 0:
            print('native glyph and placement', i, '/', len(mapping), flush=True)
    for key in (0, 31, 127, 65535):
        if key not in native.font.mapping:
            assert native.lookup(key) == (0, (27, 27))
    write_json(BUILD / 'native_glyph_metrics.json', metrics)
    report = dict(status='PASS_ISOLATED_CPU', font_sha256=hashlib.sha256(raw).hexdigest(), native_lookup_keys=len(mapping), native_cache_glyphs=len(mapping), native_placement_glyphs=len(mapping), palettes=palette, negative_lookup_controls=True, pen_step_histogram=dict(Counter((v['advance_scale_1'] for v in metrics.values()))), fullwidth_sample={c: metrics[c] for c in '世界時間主名前私心愛'}, native_placement_function='0x08827408', runtime_tested=False, game_or_graphics_initialized=False)
    write_json(BUILD / 'native_full_font_verification.json', report)
    print(json.dumps({k: v for k, v in report.items() if k not in ('palettes', 'fullwidth_sample')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
