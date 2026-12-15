"""Prepare only the small approval sample; retain original licensed font intact."""
from pathlib import Path
import json
import hashlib
import sys
from fontTools.ttLib import TTFont
from fontTools import subset
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK))
from intake_grimmdc import REPORT, save, progress
SOURCE = WORK.parent / 'resources/fonts/GrimmDC_PC_candidates_20261206/source-han-sans/SourceHanSansSC-Regular.otf'
DEST = WORK / 'font-previews-v2/GrimmDC-Sans-Sample.otf'
SAMPLE = '少女世界物語運命夢愛'
EXTRA = '0123456789AaＷ「」『』，。！？、；：…——～・（）！？一二三汉语中文字体测试'

def main():
    font = TTFont(SOURCE)
    metrics = {'units_per_em': font['head'].unitsPerEm, 'hhea': {key: getattr(font['hhea'], key) for key in ('ascent', 'descent', 'lineGap')}, 'OS/2': {key: getattr(font['OS/2'], key) for key in ('sTypoAscender', 'sTypoDescender', 'sTypoLineGap', 'usWinAscent', 'usWinDescent')}}
    print('SOURCE_METRICS', json.dumps(metrics))
    original_codepages = (font['OS/2'].ulCodePageRange1, font['OS/2'].ulCodePageRange2)
    original_unicode_ranges = [getattr(font['OS/2'], f'ulUnicodeRange{i}') for i in range(1, 5)]
    options = subset.Options()
    options.name_IDs = ['*']
    options.name_languages = ['*']
    options.name_legacy = True
    sub = subset.Subsetter(options=options)
    sub.populate(text=SAMPLE + EXTRA + ''.join((chr(code) for code in range(32, 256))))
    sub.subset(font)
    if 'GSUB' in font:
        del font['GSUB']
    ascender, descender = (880, 120)
    font['hhea'].ascent, font['hhea'].descent, font['hhea'].lineGap = (ascender, -descender, 0)
    os2 = font['OS/2']
    os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap = (ascender, -descender, 0)
    os2.usWinAscent, os2.usWinDescent = (ascender, descender)
    os2.ulCodePageRange1, os2.ulCodePageRange2 = original_codepages
    for index, value in enumerate(original_unicode_ranges, 1):
        setattr(os2, f'ulUnicodeRange{index}', value)
    family = 'GrimmDC Sans Sample'
    for record in font['name'].names:
        values = {1: family, 2: 'Regular', 3: family + ' 20261206', 4: family + ' Regular', 6: 'GrimmDC-Sans-Sample', 16: family, 17: 'Regular', 18: family + ' Regular', 20: 'GrimmDC-Sans-Sample', 21: family, 22: 'Regular'}
        if record.nameID in values:
            record.string = values[record.nameID].encode(record.getEncoding())
    cff = font['CFF '].cff
    cff.fontNames = ['GrimmDC-Sans-Sample']
    cff.topDictIndex[0].FamilyName = family
    cff.topDictIndex[0].FullName = family + ' Regular'
    DEST.parent.mkdir(exist_ok=True)
    font.save(DEST)
    written = TTFont(DEST)
    assert set(SAMPLE + EXTRA) <= set((chr(code) for code in written.getBestCmap()))
    result = {'source': str(SOURCE), 'sample_font': str(DEST), 'sample_only': True, 'source_metrics': metrics, 'selected_gdi_metrics': {'ascent': ascender, 'descent': descender, 'line_gap': 0}, 'outline_contours_and_advances_unchanged': True, 'reason': 'Prevent native 51f000 fitting to oversized Windows metrics; preserve original nominal visual em size', 'derived_family_renamed_for_OFL_reserved_name': family, 'GSUB_disabled_for_stable_SC_cmap_glyphs_in_mixed_runs': True, 'basic_latin_and_latin1_retained_to_prevent_common_script_fallback': True, 'sample_font_sha256': hashlib.sha256(DEST.read_bytes()).hexdigest(), 'glyph_count': len(written.getGlyphOrder()), 'patch_built': False}
    save(REPORT / 'native-preview-font-metrics.json', result)
    progress('原生渲染发现思源黑体原始Windows度量会触发游戏自动缩字；正在仅用十字及标点样本校准字体度量，保持轮廓/字重与原版字号，避免预览和正式显示变小。未制作补丁。')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
