"""Independent model translations of omitted native outline/nameplate text."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e929e94767 as _ptp_config
import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
SOURCE = AUDIT / 'outline_nameplate_coverage_audit_20261204.json'
QUEUE = AUDIT / 'outline_translation_queue_20261204.json'
OUTPUT = AUDIT / 'outline_translation_proposals_20261204.json'
NAME_OUTPUT = AUDIT / 'nameplate_display_translation_proposals_20261204.json'
FROZEN_BATCH = AUDIT / 'outline_translation_proposals_20261204_batch_000_099.json'
NAME_MAP = _ptp_config.value('name_map_76608cca29')
TRANSLATIONS = _ptp_config.value('translations_87aa5bef8a')
LAYOUT_NOTES = _ptp_config.value('layout_notes_1fd23b3f9b')

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def write(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main(queue_only=False):
    audit = read(SOURCE)
    groups = {}
    for item in audit['outline_items']:
        groups.setdefault(item['source'], []).append(item)
    queue = []
    for index, (source, occurrences) in enumerate(groups.items()):
        queue.append({'id': f'outline_{index:04d}', 'index': index, 'source': source, 'source_line_count': source.count('\n') + 1, 'source_file_class': occurrences[0]['source_file_class'], 'member': occurrences[0]['location'].split(':')[0], 'location': occurrences[0]['location'], 'locations': [x['location'] for x in occurrences], 'contexts': [{'location': x['location'], 'referencing_scenes': x['referencing_scenes']} for x in occurrences], 'database_match_type': occurrences[0]['match_type']})
    assert len(queue) == 359
    write(QUEUE, {'input_audit_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(), 'unique_count': len(queue), 'records': sum((len(x['locations']) for x in queue)), 'items': queue})
    font_codes = [read(WORK / f'production_fonts_20261204_r3/textfont{i}_16_0/readback/textfont{i}_16_0.json')['code'] for i in range(6)]
    name_items = []
    for item in audit['effective_nameplate_texts']:
        source = item['source']
        assert source in NAME_MAP, source
        target = NAME_MAP[source]
        widths = [sum((float(code[c]['width']) if c in code else 16 for c in target)) for code in font_codes] if target is not None else []
        missing = sorted({c for c in target or '' if any((c not in code for code in font_codes))}, key=ord)
        name_items.append({'source': source, 'target': target, 'retail_narrative_occurrences': item['retail_narrative_occurrences'], 'debug_or_other_occurrences': item['debug_or_other_occurrences'], 'action': 'PRESERVE_DISP_NULL_DYNAMIC_PLAYER_NAME' if source == '彩雪○' else 'KEEP_EXISTING_NATIVE_FIELDS' if source == target else 'SET_OR_TRANSLATE_ROW1_DISPLAY_ONLY', 'preserve_row0_and_voice_name': True, 'source_line_count': 1, 'target_line_count': None if target is None else 1, 'candidate_widths_at_16px': widths, 'name_area_width': 160, 'widths_include_fullwidth_projection_for_missing_glyphs': bool(missing), 'missing_characters_in_current_production_fonts': missing, 'locations': item['locations'], 'provenance': '当前模型依据姓名牌上下文及既有正文称谓补译；未调用外部翻译API。伊比加、美加里、三毛、樫丸、抚子沿用正文译法；非姓名角色说明译成中文。', 'database_candidates': item['translation_candidates']})
    write(NAME_OUTPUT, {'status': 'DISPLAY_ONLY_CANDIDATES_NOT_APPLIED', 'items': name_items, 'unique_display_texts': len(name_items), 'retail_unique_display_texts': sum((x['retail_narrative_occurrences'] > 0 for x in name_items)), 'dynamic_player_rows_must_keep_disp_null': audit['summary']['retail_dynamic_player_name_rows_to_keep_disp_null'], 'preserve_empty_and_whitespace_name_suppressors': True, 'source_resource_writes': False, 'runtime_tested': False})
    if queue_only:
        print(json.dumps({'queue_unique': len(queue), 'name_mappings': len(name_items)}, ensure_ascii=False))
        return
    items = []
    sys.path.insert(0, str(AUDIT))
    import plan_story_soft_wraps_20261204 as planner
    metrics = planner.Metrics(WORK / 'production_fonts_20261204_r3')
    for index, target in sorted(TRANSLATIONS.items()):
        q = queue[index]
        lines = target.split('\n')
        flat = ''.join(lines)
        missing = sorted({c for c in flat if any((c not in code for code in font_codes))}, key=ord)
        widths = []
        for line in lines:
            widths.append(max((sum((float(code[c]['width']) if c in code else 16 if unicodedata.east_asian_width(c) in ('W', 'F') else 8 for c in line)) for code in font_codes)))
        assert max(widths) <= 400, (index, widths, lines)
        assert len(lines) <= 3, (index, lines)
        assert planner.controls(q['source']) == planner.controls(target), index
        assert all((line and (not line[0].isspace()) and (line[0] not in planner.PROHIBIT_START) for line in lines)), index
        assert len(lines) == q['source_line_count'] or (len(lines) > q['source_line_count'] and max((sum((float(code[c]['width']) if c in code else 16 for c in flat)) for code in font_codes)) > 400 * q['source_line_count']), index
        items.append({**q, 'target': target, 'target_baseline': flat, 'lines': lines, 'target_baseline_sha256': hashlib.sha256(flat.encode('utf-8')).hexdigest(), 'target_line_count': len(lines), 'reason': LAYOUT_NOTES[index], 'width_limit': 400, 'height': 72, 'font_size': 16, 'line_height': 24, 'actual_font_line_widths_or_fullwidth_projection_for_missing_glyphs': widths, 'missing_characters_in_current_production_fonts': missing, 'layout_status': 'PASS_ACTUAL_FONT_ADVANCES' if not missing else 'FITS_WIDTH_REQUIRES_GLYPH_EXTENSION_AND_REMEASURE', 'source_ruby_annotations': re.findall('\\[[^\\]\\r\\n]*\\]', q['source']), 'ruby_policy': '原日文读音注释用于理解词义，中文译文不保留日文读音；动态宏及脚本控制串逐项保留。', 'provenance': '当前模型逐条阅读原生场景梗概及所在剧情补译；无译库命中，未调用外部翻译API。', 'source_preserved': True, 'game_resource_applied': False})
    write(OUTPUT, {'status': 'TRANSLATION_CANDIDATES_IN_PROGRESS' if len(items) < len(queue) else 'TRANSLATION_CANDIDATES_COMPLETE', 'queue_sha256': hashlib.sha256(QUEUE.read_bytes()).hexdigest(), 'unique_source_count': len(queue), 'translated_unique_count': len(items), 'untranslated_indices': sorted(set(range(len(queue))) - set(TRANSLATIONS)), 'items': items, 'source_resource_writes': False, 'runtime_tested': False})
    assert set(TRANSLATIONS) == set(range(100)) | set(range(355, 359))
    assert set(LAYOUT_NOTES) == set(TRANSLATIONS)
    write(FROZEN_BATCH, {'status': 'MODEL_TRANSLATION_BATCH_FROZEN_REQUIRES_FINAL_FONT_COVERAGE', 'source_queue_sha256': hashlib.sha256(QUEUE.read_bytes()).hexdigest(), 'indices': sorted(TRANSLATIONS), 'translated_unique_count': len(items), 'translated_record_count': sum((len(x['locations']) for x in items)), 'source_line_count_changed_indices': [x['index'] for x in items if x['target_line_count'] != x['source_line_count']], 'new_glyphs_required': ''.join(sorted({c for x in items for c in x['missing_characters_in_current_production_fonts']}, key=ord)), 'font_metric_inputs': [{'path': str(WORK / f'production_fonts_20261204_r3/textfont{i}_16_0/readback/textfont{i}_16_0.json'), 'sha256': hashlib.sha256((WORK / f'production_fonts_20261204_r3/textfont{i}_16_0/readback/textfont{i}_16_0.json').read_bytes()).hexdigest()} for i in range(6)], 'all_source_controls_preserved': True, 'items': items, 'source_resource_writes': False, 'runtime_tested': False})
    print(json.dumps({'translated_unique': len(items), 'remaining_unique': len(queue) - len(items)}, ensure_ascii=False))
if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--queue-only', action='store_true')
    args = ap.parse_args()
    main(args.queue_only)
