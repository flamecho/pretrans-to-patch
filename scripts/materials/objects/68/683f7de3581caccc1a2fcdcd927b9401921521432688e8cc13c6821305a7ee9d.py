"""Rebuild the GrimmDC subset with the final script's two missing glyphs."""
import json
from pathlib import Path
import sys
from build_embedded_font_exe import BASE_FONT, BASE_FONT_HASH, FAMILY, FONT_BUILD_REPORT, FONT_FILE, STAGE, WORK, sha
sys.path.insert(0, str(WORK / '_embedded_font_verification_deps'))
from fontTools import subset
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont
SOURCE = WORK.parent / 'resources/fonts/GrimmDC_PC_candidates_20261206/source-han-sans/SourceHanSansSC-Regular.otf'
SOURCE_SHA256 = 'f1d8611151880c6c336aabeac4640ef434fa13cbfbf1ffe82d0a71b2a5637256'
ADDITIONS = '询鉴'
POSTSCRIPT_NAME = 'GrimmDC-Chinese-Sans-Regular'
LINE_METRICS = {'hhea': ('ascent', 'descent', 'lineGap'), 'vhea': ('ascent', 'descent', 'lineGap'), 'OS/2': ('sTypoAscender', 'sTypoDescender', 'sTypoLineGap', 'usWinAscent', 'usWinDescent', 'usWeightClass', 'xAvgCharWidth', 'ulCodePageRange1', 'ulCodePageRange2', 'ulUnicodeRange1', 'ulUnicodeRange2', 'ulUnicodeRange3', 'ulUnicodeRange4')}

def glyph_shape(glyphs, name):
    pen = DecomposingRecordingPen(glyphs)
    glyphs[name].draw(pen)
    return pen.value

def compare_glyphs(before, after, codes):
    old_cmap, new_cmap = (before.getBestCmap(), after.getBestCmap())
    old_glyphs, new_glyphs = (before.getGlyphSet(), after.getGlyphSet())
    for code in codes:
        old_name, new_name = (old_cmap[code], new_cmap[code])
        for table in ('hmtx', 'vmtx'):
            assert before[table][old_name] == after[table][new_name], (hex(code), table)
        assert glyph_shape(old_glyphs, old_name) == glyph_shape(new_glyphs, new_name), hex(code)
        assert before['VORG'][old_name] == after['VORG'][new_name], hex(code)

def main():
    assert sha(SOURCE.read_bytes()) == SOURCE_SHA256 and sha(BASE_FONT.read_bytes()) == BASE_FONT_HASH
    with TTFont(BASE_FONT) as previous, TTFont(SOURCE) as font:
        existing = set(previous.getBestCmap())
        additions = set(map(ord, ADDITIONS))
        assert not existing & additions
        wanted = existing | additions
        assert wanted <= set(font.getBestCmap())
        options = subset.Options()
        options.name_IDs = ['*']
        options.name_languages = ['*']
        options.name_legacy = True
        options.recalc_average_width = False
        options.recalc_max_context = True
        options.recalc_timestamp = False
        sub = subset.Subsetter(options=options)
        sub.populate(unicodes=sorted(wanted))
        sub.subset(font)
        if 'GSUB' in font:
            del font['GSUB']
        for table, fields in LINE_METRICS.items():
            for field in fields:
                setattr(font[table], field, getattr(previous[table], field))
        names = {1: FAMILY, 2: 'Regular', 3: FAMILY + ' 20261207', 4: FAMILY + ' Regular', 6: POSTSCRIPT_NAME, 16: FAMILY, 17: 'Regular', 18: FAMILY + ' Regular', 20: POSTSCRIPT_NAME, 21: FAMILY, 22: 'Regular'}
        for record in font['name'].names:
            if record.nameID in names:
                record.string = names[record.nameID].encode(record.getEncoding())
        cff = font['CFF '].cff
        cff.fontNames = [POSTSCRIPT_NAME]
        cff.topDictIndex[0].FamilyName = FAMILY
        cff.topDictIndex[0].FullName = FAMILY + ' Regular'
        STAGE.mkdir(exist_ok=True)
        with FONT_FILE.open('xb') as output:
            font.save(output)
        with TTFont(FONT_FILE) as final, TTFont(SOURCE) as original:
            assert set(final.getBestCmap()) == wanted
            assert final['head'].unitsPerEm == previous['head'].unitsPerEm
            for table, fields in LINE_METRICS.items():
                assert all((getattr(final[table], field) == getattr(previous[table], field) for field in fields)), table
            compare_glyphs(previous, final, existing)
            compare_glyphs(original, final, additions)
    evidence = {'source': str(SOURCE), 'source_sha256': SOURCE_SHA256, 'previous_font_sha256': BASE_FONT_HASH, 'font_sha256': sha(FONT_FILE.read_bytes()), 'font_family': FAMILY, 'previous_glyphs_verified': len(existing), 'added_glyphs': list(ADDITIONS), 'new_glyph_count': len(wanted), 'outline_advances_bearings_and_vertical_origins_verified': True}
    with FONT_BUILD_REPORT.open('x', encoding='utf-8') as output:
        json.dump(evidence, output, ensure_ascii=False, indent=2)
    print(json.dumps(evidence, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
