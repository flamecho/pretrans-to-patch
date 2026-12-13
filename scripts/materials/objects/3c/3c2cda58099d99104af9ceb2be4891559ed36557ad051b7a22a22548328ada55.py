from __future__ import annotations
import _ptp_source_config_e929e94767 as _ptp_config
import hashlib
import json
import sys
from pathlib import Path
sys.path.insert(0, _ptp_config.value('input_771397bfa1'))
from fontTools.ttLib import TTFont
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
PLAIN_FONT = WORK / 'plain' / 'font_psb'
PREVIOUS = AUDIT / 'user_selected_font_full_coverage_20261203_r3.json'
OUTPUT = AUDIT / 'user_selected_font_full_coverage_20261204_r1.json'
WENYUAN = AUDIT / 'font_candidates' / 'WenYuanFonts_v1.110' / 'ttf' / 'WenYuanRoundedSC-Regular.ttf'
FONTS = _ptp_config.value('text_mapping_811551fc0c')

def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8-sig'))

def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        while (chunk := stream.read(1024 * 1024)):
            digest.update(chunk)
    return digest.hexdigest()

def main() -> None:
    previous = read_json(PREVIOUS)
    required = set(previous['required_characters'])
    faces = []
    for slot, (path, label) in FONTS.items():
        font = TTFont(path, lazy=True)
        cmap = font.getBestCmap() or {}
        available = {chr(codepoint) for codepoint, glyph in cmap.items() if glyph != '.notdef'}
        missing = sorted(required - available, key=ord)
        reference = f'textfont{slot}_16_0'
        native_code = read_json(PLAIN_FONT / f'{reference}.json')['code']
        unsupported_original = sorted(set(native_code) - available - required, key=ord)
        faces.append({'slot': slot, 'face': label, 'file': str(path), 'sha256': sha256(path), 'cmap_codepoint_count': len(cmap), 'required_character_count': len(required), 'missing_count': len(missing), 'missing': missing, 'required_character_coverage': 'PASS' if not missing else 'INCOMPLETE', 'reference_resource': reference, 'unsupported_nonrequired_native_glyph_count': len(unsupported_original), 'unsupported_nonrequired_native_glyph_sample': unsupported_original[:40], 'font_name_table': sorted({name.toUnicode() for name in font['name'].names if name.nameID in (1, 2, 4, 6)})})
        font.close()
    native_reports = previous['native_mapping_resource_reports']
    native_counts = {}
    for report in native_reports:
        size = int(report['resource'].removeprefix('textfont').split('_')[1])
        native_counts.setdefault(size, report['required_mapping_missing_count'])
    output = {'status': 'MAPPING_EXTENSION_REQUIRED' if any((item['missing_count'] for item in faces)) or not all((report['required_mapping_complete'] for report in native_reports)) else 'PASS', 'font_cmap_status': 'PASS' if all((item['missing_count'] == 0 for item in faces)) else 'INCOMPLETE', 'native_lookup_mapping_status': previous['native_lookup_mapping_status'], 'corpus': {'source_report': str(PREVIOUS), 'database_translation_rows': previous['corpus_counts']['database_translation_rows'], 'unique_required_character_count': len(required), 'scope_note': 'This repeats the 2026-12-03 audited character set. Later translation or visible-label changes require a fresh coverage run.'}, 'font_mapping': {str(slot): str(path) for slot, (path, _) in FONTS.items()}, 'selected_faces': faces, 'native_mapping_missing_count_by_size': native_counts, 'native_font_resources': native_reports, 'limitations': ["TTF cmap coverage confirms each required Unicode character has a font glyph; it does not add the character to the game's PSP font lookup table.", 'The 36 native PSP font resources still require mapping/page expansion and independent readback before translated text can display all covered glyphs.', 'This report covers the current 3,201-character audited set; rerun after any new translation or visible-text proposal is finalized.'], 'read_only_inputs': previous['read_only_inputs']}
    OUTPUT.write_text(json.dumps(output, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'report': str(OUTPUT), 'status': output['status'], 'font_cmap_status': output['font_cmap_status'], 'required_character_count': len(required), 'faces': [{'slot': item['slot'], 'missing_count': item['missing_count'], 'unsupported_nonrequired_native_glyph_count': item['unsupported_nonrequired_native_glyph_count']} for item in faces], 'native_mapping_missing_count_by_size': native_counts}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
