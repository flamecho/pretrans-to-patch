"""Small wording fixes discovered during semantic line-break review."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_dd3699d310 as _ptp_config
from pathlib import Path
import hashlib
import json
import re
import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_reviews import init_native, measure_lines, read, jsonl, js, macro_counts, SOFT
DECISIONS = _ptp_config.value('decisions_dee99cfb2e')
TRADITIONAL_BLOCK = _ptp_config.value('traditional_block_09ad919d80')

def main():
    profiles, advance = init_native()
    corpus = {(r['pid'], r['sheet'], r['row']): r for r in read(HERE.parent / 'story_reflowed.jsonl')}
    decisions = dict(DECISIONS)
    for row, after in TRADITIONAL_BLOCK.items():
        decisions[2963, 0, row] = (after, '逐条读完BAmad_18f中译库混入的连续繁体片段，按相同词义统一简体；保留原显式行数及宏')
    male_names = _ptp_config.value('male_names_132ec41617')
    for selector, record in corpus.items():
        before = record['target']
        after = before
        for name in male_names:
            after = after.replace(name + '学姐', name + '学长')
        if selector == (3009, 0, 515):
            after = after.replace(_ptp_config.value('original_text_d6efd21d59'), _ptp_config.value('replacement_text_7eb931547d'))
        if selector == (3039, 0, 1438):
            after = after.replace('她爸爸', '他爸爸')
        if selector == (3039, 0, 1187):
            after = after.replace(_ptp_config.value('original_text_1c1fe9e892'), _ptp_config.value('replacement_text_6a867d7204'))
        if after != before:
            assert selector not in decisions
            decisions[selector] = (after, '按本作男性角色介绍及同场景人物，纠正先輩误译为学姐；相关单指/群指代词同步核对')
    output = []
    glyphs_before = set()
    glyphs_after = set()
    for key, (after, reason) in sorted(decisions.items()):
        row = corpus[key]
        before = SOFT.sub('', row['target'])
        assert len(SOFT.split(after)) == len(SOFT.split(row['source']))
        assert macro_counts(row['source']) == macro_counts(after)
        assert not re.search('[ぁ-ゖァ-ヺ]', after)
        widths = measure_lines(after, profiles[row['layout']['window']], advance)
        assert max(widths) <= row['layout']['width'] + 0.001, (key, widths)
        output.append({'pid': key[0], 'sheet': key[1], 'row': key[2], 'source': row['source'], 'before': before, 'original_before': before, 'original_reflowed_before': row['target'], 'after': after, 'after_flat_rich': SOFT.sub('', after), 'target': after, 'reason': reason, 'source_lines': len(SOFT.split(row['source'])), 'window': row['layout']['window'], 'line_widths': widths, 'width_limit': row['layout']['width'], 'original_db_ids': row['db_ids'], 'provenance': 'current_model_source_context_correction_no_external_translation_api'})
        glyphs_before.update(re.sub('<[^>]+>', '', before))
        glyphs_after.update(re.sub('<[^>]+>', '', SOFT.sub('', after)))
    jsonl(HERE / 'wording_overrides.jsonl', output)
    original_glyphs = set((HERE.parent / 'story_intake/glyphs.txt').read_text(encoding='utf8'))
    extra = glyphs_after - original_glyphs
    (HERE / 'wording_extra_glyphs.txt').write_text(''.join(sorted(extra)), encoding='utf8')
    js(HERE / 'wording_status.json', {'entries': len(output), 'sha256': hashlib.sha256((HERE / 'wording_overrides.jsonl').read_bytes()).hexdigest(), 'all_sources_context_reviewed': True, 'source_lines_preserved': True, 'name_macros_preserved': True, 'all_measured_within_width': True, 'additional_glyphs': ''.join(sorted(extra)), 'runtime_tested': False})
    print(json.dumps({'wording_records': len(output), 'extra_glyphs': ''.join(sorted(extra))}, ensure_ascii=False))
if __name__ == '__main__':
    main()
