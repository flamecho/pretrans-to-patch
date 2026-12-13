"""Approved outline-preserving title-local subset and pixel equivalence check."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import hashlib
import json
import sys
from pathlib import Path
W = Path(__file__).resolve().parent
sys.path.insert(0, str(W / 'pydeps'))
from fontTools import subset
from fontTools.ttLib import TTFont
import freetype
from PIL import Image
from preview_fonts import render, FONTS, OUT

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    reuse = '--verify-existing' in sys.argv
    ledger = json.loads((W / 'translation_ledger_frozen.json').read_text('utf8'))
    required = {ord(c) for r in ledger for c in r['frozen_translation'] if c.isprintable()}
    from translation_definitions import NAMES
    required.update((ord(c) for s in NAMES.values() for c in s if c.isprintable()))
    required.update((ord(c) for c in '红伤骑士X Rev.系统数据麻黄晶'))
    gb = set()
    for a in range(161, 248):
        for b in range(161, 255):
            try:
                gb.update(map(ord, bytes([a, b]).decode('gb2312')))
            except UnicodeDecodeError:
                pass
    original = TTFont(FONTS['original'])
    original_cmap = set(original.getBestCmap())
    original.close()
    native_symbols = {c for c in original_cmap if c < 13312 or 65280 <= c <= 65519}
    preflight = set(map(ord, (W / 'required_characters_preflight.txt').read_text('utf8')))
    selected = required | gb | native_symbols | preflight | set(range(32, 127))
    font = TTFont(FONTS['regular'])
    source_cmap = font.getBestCmap()
    assert not required - set(source_cmap)
    selected &= set(source_cmap)
    before = {size: render(FONTS['regular'], size) for size in (15, 16, 18)}
    options = subset.Options()
    options.hinting = True
    options.retain_gids = False
    options.recalc_average_width = False
    options.recalc_max_context = False
    options.name_IDs = ['*']
    options.name_legacy = True
    options.name_languages = ['*']
    if not reuse:
        sub = subset.Subsetter(options=options)
        sub.populate(unicodes=selected)
        sub.subset(font)
    names = {1: 'SRXRev Chinese Serif', 2: 'Regular', 3: 'SRXRev-Chinese-Serif-20261204', 4: 'SRXRev Chinese Serif Regular', 6: 'SRXRevChineseSerif-Regular', 16: 'SRXRev Chinese Serif', 17: 'Regular'}
    for n in font['name'].names:
        if n.nameID in names:
            n.string = names[n.nameID].encode(n.getEncoding())
    if 'CFF ' in font:
        cff = font['CFF '].cff
        cff.fontNames = ['SRXRevChineseSerif-Regular']
        top = cff.topDictIndex[0]
        top.FullName = 'SRXRev Chinese Serif Regular'
        top.FamilyName = 'SRXRev Chinese Serif'
    dest = W / 'font/zhfont.otf'
    dest.parent.mkdir(exist_ok=True)
    if not reuse:
        font.save(dest)
    font.close()
    check = TTFont(dest)
    cm = check.getBestCmap()
    assert selected <= set(cm)
    assert set(cm) <= set(source_cmap)
    assert check['name'].getDebugName(1) == 'SRXRev Chinese Serif'
    assert not required - set(cm)
    assert not gb - set(cm)
    assert check['OS/2'].usWeightClass == 400
    check.close()
    assert dest.stat().st_size < 6 * 1024 * 1024, (dest.stat().st_size, 'Leave at least 4 MiB in original 10 MiB font pool')
    raster = []
    for size, (mask, glyphs) in before.items():
        new, new_glyphs = render(dest, size)
        assert mask.size == new.size and mask.tobytes() == new.tobytes(), size
        if size in (16, 18):
            approved = Image.open(OUT / f'regular_{size}pt_mask.png')
            assert approved.size == new.size and approved.tobytes() == new.tobytes()
        for a, b in zip(glyphs, new_glyphs):
            assert {k: v for k, v in a.items() if k != 'glyph_index'} == {k: v for k, v in b.items() if k != 'glyph_index'}
        raster.append(dict(point_size=size, sample='世界生命心音未来少年', pixels_identical=True, raw_pixel_sha256=hashlib.sha256(new.tobytes()).hexdigest()))
    assert max(required) < 65536
    metrics = []
    for size in (15, 16, 18):
        a = freetype.Face(str(FONTS['regular']))
        b = freetype.Face(str(dest))
        for face in (a, b):
            face.set_char_size(size * 64, size * 64, 128, 128)
        for cp in required:
            values = []
            for face in (a, b):
                assert face.get_char_index(cp) > 0
                face.load_char(chr(cp), freetype.FT_LOAD_DEFAULT | freetype.FT_LOAD_NO_BITMAP)
                g = face.glyph
                m = g.metrics
                values.append((g.advance.x, g.advance.y, m.width, m.height, m.horiBearingX, m.horiBearingY, m.vertAdvance))
            assert values[0] == values[1], (size, hex(cp), values)
        metrics.append(dict(point_size=size, checked_characters=len(required), metrics_identical=True))
    report = dict(source_font=str(FONTS['regular']), source_sha256=sha(FONTS['regular']), output_sha256=sha(dest), output_bytes=dest.stat().st_size, required_final_characters=len(required), missing_final_characters=[], subset_cmap_characters=len(cm), gb2312_characters=len(gb), original_cmap_characters=len(original_cmap), original_cmap_not_retained=len(original_cmap - set(cm)), custom_name_support='GB2312 Chinese and retained native kana/Latin/symbols; arbitrary Unicode names are not guaranteed.', original_cmap_not_in_source=[f'U+{c:04X}' for c in sorted(original_cmap - set(source_cmap))], approved_weight=400, synthetic_bold=0, outline=0, internal_family='SRXRev Chinese Serif', outlines_and_hinting_preserved=True, approved_sample_rasters=raster, native_font_pool_bytes=10 * 1024 * 1024, all_required_glyph_metrics=metrics, required_text_is_bmp_only=True, memory_limitation='Subset file below 6 MiB; allocator and glyph cache peak have not been tested in game.', runtime_tested=False)
    (W / 'font/font_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), 'utf8')
    (W / 'font/required_final_characters.txt').write_text(''.join(map(chr, sorted(required))), 'utf8')
    approval_path = OUT / '预览与覆盖报告.json'
    approval = json.loads(approval_path.read_text('utf8'))
    approval['approval_status'] = 'approved'
    approval['approval_evidence'] = 'User replied 行 to the proposed Regular original-size preview; no synthetic bold or outline.'
    approval_path.write_text(json.dumps(approval, ensure_ascii=False, indent=2), 'utf8')
    print(json.dumps(report, ensure_ascii=False))
if __name__ == '__main__':
    main()
