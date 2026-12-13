"""Current-model translations of native outline records 100--224 only.

Independent handoff output: never modifies the shared proposals or resources.
The authored translation is frozen as target_baseline; only its soft breaks
are represented by lines. Missing glyphs are reported, never substituted.
"""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_764740c6c9 as _ptp_config
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
QUEUE = AUDIT / 'outline_translation_queue_20261204.json'
OUTPUT = AUDIT / 'outline_translation_batch_100_224_20261204.json'
FONT_ROOT = WORK / 'production_fonts_20261204_r3'
TRANSLATIONS = _ptp_config.value('translations_2f15857e4b')

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def main():
    queue = read(QUEUE)
    assert set(TRANSLATIONS) == set(range(100, 225))
    fonts = [read(FONT_ROOT / f'textfont{i}_16_0/readback/textfont{i}_16_0.json')['code'] for i in range(6)]
    sys.path.insert(0, str(AUDIT))
    import plan_story_soft_wraps_20261204 as planner
    items = []
    for q in queue['items']:
        index = q['index']
        if index not in TRANSLATIONS:
            continue
        authored, reason = TRANSLATIONS[index]
        lines = authored.split('|')
        target = '\n'.join(lines)
        baseline = ''.join(lines)
        assert planner.controls(q['source']) == planner.controls(target), index
        assert 1 <= len(lines) <= 3, (index, lines)
        assert all((line and (not line[0].isspace()) and (line[0] not in planner.PROHIBIT_START) for line in lines)), (index, lines)
        missing = sorted({c for c in baseline if any((c not in font for font in fonts))}, key=ord)
        widths = [max((sum((float(font[c]['width']) if c in font else 16 if unicodedata.east_asian_width(c) in ('W', 'F') else 8 for c in line)) for font in fonts)) for line in lines]
        assert max(widths) <= 400, (index, widths, lines)
        row_exception = len(lines) != q['source_line_count']
        items.append({**q, 'target_baseline': baseline, 'lines': lines, 'target': target, 'reason': reason, 'target_line_count': len(lines), 'source_line_count_exception': row_exception, 'line_count_exception_reason': reason if row_exception else None, 'source_ruby_annotations': re.findall('\\[[^\\]\\r\\n]*\\]', q['source']), 'ruby_policy': '日文振假名只作词义依据，译文不保留日文读音；动态宏和脚本控制串完整保留。', 'font_size': 16, 'line_height': 24, 'width_limit': 400, 'height': 72, 'actual_font_line_widths_or_fullwidth_projection_for_missing_glyphs': widths, 'missing_characters_in_current_production_fonts': missing, 'layout_status': 'PASS_ACTUAL_FONT_ADVANCES' if not missing else 'FITS_WIDTH_REQUIRES_GLYPH_EXTENSION_AND_REMEASURE', 'controls_preserved': True, 'source_preserved': True, 'provenance': '当前模型逐条阅读梗概并对照已定人名和辞典术语补译；该源文无译库命中，未调用外部翻译API。', 'game_resource_applied': False})
    assert len(items) == 125
    assert [x['index'] for x in items] == list(range(100, 225))
    output = {'status': 'INDEPENDENT_MODEL_TRANSLATIONS_REQUIRE_MAIN_REVIEW_AND_FINAL_FONT_COVERAGE', 'source_queue_sha256': sha(QUEUE), 'script_sha256': sha(__file__), 'indices': list(range(100, 225)), 'translated_unique_count': len(items), 'translated_record_count': sum((len(x['locations']) for x in items)), 'source_line_count_changed_indices': [x['index'] for x in items if x['source_line_count_exception']], 'new_glyphs_required': ''.join(sorted({c for x in items for c in x['missing_characters_in_current_production_fonts']}, key=ord)), 'items': items, 'source_resource_writes': False, 'shared_proposal_writes': False, 'runtime_tested': False, 'acceptance_note': '静态候选只证明现字库宽度或缺字的全角投影不超400px；缺字扩展后必须重新测量，实际游戏显示尚未验收。'}
    OUTPUT.write_text(json.dumps(output, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    back = read(OUTPUT)
    assert len(back['items']) == 125
    assert all((''.join(x['lines']) == x['target_baseline'] for x in back['items']))
    print(json.dumps({'output': str(OUTPUT), 'sha256': sha(OUTPUT), 'translated_unique': len(items), 'row_exceptions': output['source_line_count_changed_indices'], 'missing_glyphs': output['new_glyphs_required'], 'max_line_width': max((max(x['actual_font_line_widths_or_fullwidth_projection_for_missing_glyphs']) for x in items))}, ensure_ascii=False))
if __name__ == '__main__':
    main()
