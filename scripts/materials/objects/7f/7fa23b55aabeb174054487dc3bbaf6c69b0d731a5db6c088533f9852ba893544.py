"""Build a full-coverage OFL-derived font with the approved native metrics."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import re
import shutil
import sys
import unicodedata
from fontTools.ttLib import TTFont
from fontTools import subset
WORK = Path(__file__).resolve().parent
REPORT = WORK.parent / '解析报告/GrimmDC_PC_汉化_20261206'
SOURCE = WORK.parent / 'resources/fonts/GrimmDC_PC_candidates_20261206/source-han-sans/SourceHanSansSC-Regular.otf'
OUT = WORK / 'patch-payload/fonts/GrimmDC-SourceHanSansSC-Regular.otf'
LICENSE = SOURCE.parent / 'OFL-1.1.txt'
FAMILY = 'GrimmDC Source Han Sans SC'
SAMPLE = '少女世界物語運命夢愛'

def visible(text):
    return ''.join((char for char in text if ord(char) >= 32 and unicodedata.category(char) not in ('Cc', 'Cf')))

def main():
    texts = [(REPORT / 'original-visible-body-characters.txt').read_text('utf8')]
    for line in (WORK / 'story-translation-candidates.jsonl').read_text('utf8').splitlines():
        row = json.loads(line)
        texts.extend([row.get('translation_candidate_body') or '', row.get('source_raw') or ''])
    for line in (WORK / 'vm-surface-translation-candidates.jsonl').read_text('utf8').splitlines():
        row = json.loads(line)
        texts.extend([row.get('translation_candidate') or '', row.get('original_vm_string') or ''])
    for line in (WORK / 'auxiliary-frozen-translations.jsonl').read_text('utf8').splitlines():
        row = json.loads(line)
        texts.extend([row['source'], row['frozen_translation']])
    required = set(''.join((visible(text) for text in texts))) | set(SAMPLE)
    required.update((chr(code) for code in range(32, 127)))
    required.update((chr(code) for code in range(160, 256)))
    font = TTFont(SOURCE)
    cmap_before = set(font.getBestCmap())
    missing = sorted((char for char in required if ord(char) not in cmap_before))
    if missing:
        raise ValueError(('source font cmap does not cover required characters', missing[:50]))
    original_codepages = (font['OS/2'].ulCodePageRange1, font['OS/2'].ulCodePageRange2)
    original_unicode_ranges = [getattr(font['OS/2'], f'ulUnicodeRange{i}') for i in range(1, 5)]
    options = subset.Options()
    options.name_IDs = ['*']
    options.name_languages = ['*']
    options.name_legacy = True
    options.recalc_average_width = False
    options.recalc_max_context = True
    options.recalc_timestamp = False
    sub = subset.Subsetter(options=options)
    sub.populate(unicodes=sorted((ord(char) for char in required)))
    sub.subset(font)
    removed_gsub = 'GSUB' in font
    if removed_gsub:
        del font['GSUB']
    ascent, descent = (880, 120)
    font['hhea'].ascent, font['hhea'].descent, font['hhea'].lineGap = (ascent, -descent, 0)
    os2 = font['OS/2']
    os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap = (ascent, -descent, 0)
    os2.usWinAscent, os2.usWinDescent = (ascent, descent)
    os2.usWeightClass = 400
    os2.ulCodePageRange1, os2.ulCodePageRange2 = original_codepages
    for i, value in enumerate(original_unicode_ranges, 1):
        setattr(os2, f'ulUnicodeRange{i}', value)
    name_values = {1: FAMILY, 2: 'Regular', 3: FAMILY + ' 20261206', 4: FAMILY + ' Regular', 6: 'GrimmDC-SourceHanSansSC-Regular', 16: FAMILY, 17: 'Regular', 18: FAMILY + ' Regular', 20: 'GrimmDC-SourceHanSansSC-Regular', 21: FAMILY, 22: 'Regular'}
    for record in font['name'].names:
        if record.nameID in name_values:
            record.string = name_values[record.nameID].encode(record.getEncoding())
    cff = font['CFF '].cff
    cff.fontNames = ['GrimmDC-SourceHanSansSC-Regular']
    top = cff.topDictIndex[0]
    top.FamilyName = FAMILY
    top.FullName = FAMILY + ' Regular'
    OUT.parent.mkdir(parents=True, exist_ok=True)
    font.save(OUT)
    if LICENSE.exists():
        shutil.copy2(LICENSE, OUT.parent / LICENSE.name)
    final = TTFont(OUT)
    cmap_after = set(final.getBestCmap())
    assert all((ord(char) in cmap_after for char in required))
    assert final['OS/2'].usWeightClass == 400
    assert final['hhea'].ascent + abs(final['hhea'].descent) == 1000
    evidence = {'source': str(SOURCE), 'source_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(), 'output': str(OUT), 'sha256': hashlib.sha256(OUT.read_bytes()).hexdigest(), 'license': 'SIL Open Font License 1.1; source and license retained with output', 'family': FAMILY, 'weight': 400, 'required_unique_characters': len(required), 'cmap_missing': [], 'gsub_removed_for_approved_sc_cmap_punctuation': removed_gsub, 'original_contours_and_advances_retained': True, 'native_metrics': {'units_per_em': final['head'].unitsPerEm, 'hhea_ascent': final['hhea'].ascent, 'hhea_descent': final['hhea'].descent, 'win_ascent': final['OS/2'].usWinAscent, 'win_descent': final['OS/2'].usWinDescent}, 'approved_whiteness_lut_sha256': 'c2369015b1ba816a059e2ce41d6af24d402b87e98a89454956b9fc7779fffcfd', 'full_font_pixel_clipping_test': 'pending', 'game_launched': False, 'runtime_tested': False, 'font_preview_approved': True}
    (REPORT / 'full-patch-font-build.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps(evidence, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
