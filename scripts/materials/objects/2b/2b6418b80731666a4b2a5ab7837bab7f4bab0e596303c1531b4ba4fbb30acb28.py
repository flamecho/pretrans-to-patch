"""Current-model translations of native outlines 225..354; independent handoff."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path
AUDIT = Path(__file__).resolve().parent
WORK = AUDIT.parent
QUEUE = AUDIT / 'outline_translation_queue_20261204.json'
OUTPUT = AUDIT / 'outline_translation_batch_225_354_20261204.json'
FONTS = WORK / 'production_fonts_20261204_r5'
TRANSLATIONS = _ptp_config.value('translations_f6934dd30f')

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def main():
    queue = read(QUEUE)
    if set(TRANSLATIONS) != set(range(225, 355)):
        raise ValueError('Manual translation identity set incomplete')
    font_trees = [read(FONTS / f'textfont{i}_16_0/readback/textfont{i}_16_0.json') for i in range(6)]
    original_pages = [len(read(WORK / f'plain/font_psb/textfont{i}_16_0.json')['source']) for i in range(6)]
    fonts = [x['code'] for x in font_trees]
    sys.path.insert(0, str(AUDIT))
    import plan_story_soft_wraps_20261204 as planner
    items = []
    for q in queue['items']:
        index = q['index']
        if index not in TRANSLATIONS:
            continue
        authored, reason = TRANSLATIONS[index]
        lines = authored.split('|')
        baseline = ''.join(lines)
        if not 1 <= len(lines) <= 3 or any((not x or x[0].isspace() or x[0] in planner.PROHIBIT_START for x in lines)):
            raise ValueError(f'Invalid manual line count/start: {index}')
        if planner.controls(q['source']) != planner.controls('\n'.join(lines)):
            raise ValueError(f'Protected controls changed: {index}')
        missing_lookup = sorted({c for c in baseline if any((c not in f for f in fonts))}, key=ord)
        missing_selected = sorted({c for c in baseline if not c.isspace() and any((c not in f or int(f[c]['id']) < original_pages[i] for i, f in enumerate(fonts)))}, key=ord)
        provisional = set(missing_lookup) | set(missing_selected)
        widths = [max((sum((float(font[c]['width']) if c in font and c not in provisional else 16 if unicodedata.east_asian_width(c) in ('W', 'F', 'A') else 8 for c in line)) for font in fonts)) for line in lines]
        if max(widths) > 400 + 1e-06:
            raise ValueError(f'Line exceeds actual/provisional 400px width: {index}/{widths}/{lines}')
        row_exception = len(lines) != q['source_line_count']
        items.append({**q, 'target_baseline': baseline, 'target_baseline_sha256': hashlib.sha256(baseline.encode('utf-8')).hexdigest(), 'lines': lines, 'target': '\n'.join(lines), 'target_line_count': len(lines), 'reason': reason, 'source_line_count_exception': row_exception, 'line_count_exception_reason': reason if row_exception else None, 'width_limit': 400, 'height': 72, 'font_size': 16, 'line_height': 24, 'actual_font_line_widths_or_fullwidth_projection_for_missing_glyphs': widths, 'missing_lookup_characters_in_current_production_fonts': missing_lookup, 'missing_characters_in_current_production_fonts': sorted(provisional, key=ord), 'characters_still_pointing_to_unreplaced_native_atlases': missing_selected, 'source_ruby_annotations': re.findall('\\[[^\\]\\r\\n]*\\]', q['source']), 'ruby_policy': '日文振假名仅作词义依据并随源文原样归档，不保留于中文正文；动态宏及真正控制串完整保留。', 'layout_status': 'PASS_ACTUAL_R5_FONT_ADVANCES' if not provisional else 'FITS_WIDTH_REQUIRES_GLYPH_EXTENSION_AND_REMEASURE', 'controls_preserved': True, 'source_preserved': True, 'game_resource_applied': False, 'provenance': '当前模型逐条阅读原生梗概及相邻剧情，依既定姓名与术语补译；无译库命中，未调用外部翻译API。'})
    if len(items) != 130 or [x['index'] for x in items] != list(range(225, 355)):
        raise ValueError('Output identity mismatch')
    new_chars = {c for x in items for c in x['missing_characters_in_current_production_fonts']}
    sys.path.insert(0, _ptp_config.value('input_f6ebf9d9d5'))
    from fontTools.ttLib import TTFont
    corpus = read(AUDIT / 'production_font_corpus_20261204.json')
    cmap_checks = {}
    for name, record in corpus['selected_faces'].items():
        with TTFont(record['path'], lazy=True) as font:
            available = {chr(code) for code, glyph in (font.getBestCmap() or {}).items() if glyph != '.notdef'}
        missing = sorted(new_chars - available, key=ord)
        cmap_checks[name] = {'path': record['path'], 'sha256': sha(record['path']), 'new_characters_checked': ''.join(sorted(new_chars, key=ord)), 'missing': missing}
    output = {'status': 'INDEPENDENT_MODEL_TRANSLATIONS_REQUIRE_MAIN_REVIEW_AND_FINAL_FONT_COVERAGE', 'source_queue_sha256': sha(QUEUE), 'script_sha256': sha(__file__), 'font_root': str(FONTS), 'indices': list(range(225, 355)), 'translated_unique_count': len(items), 'translated_record_count': sum((len(x['locations']) for x in items)), 'source_line_count_changed_indices': [x['index'] for x in items if x['source_line_count_exception']], 'new_glyphs_required': ''.join(sorted(new_chars, key=ord)), 'new_glyphs_selected_ttf_cmap_checks': cmap_checks, 'selected_face_coverage_note': 'Missing includes absent lookup entries AND old native glyph mappings not yet regenerated with the selected Chinese face; no text was substituted to avoid a missing glyph.', 'items': items, 'source_resource_writes': False, 'shared_proposal_writes': False, 'runtime_tested': False}
    OUTPUT.write_text(json.dumps(output, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    back = read(OUTPUT)
    if any((''.join(x['lines']) != x['target_baseline'] for x in back['items'])):
        raise ValueError('Readback baseline/soft-break mismatch')
    print(json.dumps({'output': str(OUTPUT), 'sha256': sha(OUTPUT), 'translated': len(items), 'source_row_exceptions': output['source_line_count_changed_indices'], 'new_glyphs_required': output['new_glyphs_required'], 'max_width': max((w for x in items for w in x['actual_font_line_widths_or_fullwidth_projection_for_missing_glyphs']))}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
