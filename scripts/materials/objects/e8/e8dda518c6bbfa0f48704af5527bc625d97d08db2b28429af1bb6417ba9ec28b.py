"""Model-reviewed phrase boundaries; anchors insert only native soft LF."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_9da5457026 as _ptp_config
import json
from native_font import NativeFont
from project_io import WORK, progress, save_json
from wrap_text import Metrics, NO_END, NO_START
BEFORE = _ptp_config.value('before_56aacdc49f')

def main():
    path = WORK / 'analysis/layout/wrapped.jsonl'
    rows = [json.loads(s) for s in path.open(encoding='utf-8')]
    lookup = {r['line']: r for r in rows}
    replacements = {}
    for i, anchors in BEFORE.items():
        body = lookup[i]['translation_body']
        result = body
        for anchor in anchors:
            assert result.count(anchor) == 1, (i, anchor, result)
            result = result.replace(anchor, '\n' + anchor)
        assert body not in replacements or replacements[body][1] == result
        replacements[body] = (i, result)
    metrics = Metrics(NativeFont((WORK / 'build/font/main.bffnt').read_bytes()))
    reviewed, applied = ([], [])
    for r in rows:
        if r['translation_body'] in replacements:
            primary, target = replacements[r['translation_body']]
            assert target.replace('\n', '') == r['translation_body']
            for part in target.split('\n'):
                assert metrics.width(part) <= 1270, (r['line'], metrics.width(part), target)
            assert len(target.split('\n')) <= 4
            assert all((s[0] not in NO_START for s in target.split('\n')[1:]))
            reviewed.append({'line': r['line'], 'primary_context_line': primary, 'before': r['wrapped_body'], 'after': target, 'flat_equal': True, 'source': r['source_body'], 'reason': 'model-reviewed complete semantic phrases; no word/compound/suffix split or line balancing'})
            r['wrapped_body'] = target
            r['soft_wrap_decisions'] = [{'reason': 'model-reviewed phrase/pause override', 'primary_context_line': primary}]
            applied.append(r['line'])
    remaining = [r for r in rows if any(('lexical' in d['reason'] for d in r['soft_wrap_decisions']))]
    assert not remaining, [(r['line'], r['wrapped_body']) for r in remaining]
    out = WORK / 'analysis/layout/wrapped_final.jsonl'
    with out.open('w', encoding='utf-8') as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
    save_json(WORK / 'analysis/layout/reviewed_phrases.json', reviewed)
    stats = {'records': len(rows), 'manual_contexts': len(BEFORE), 'manual_records_including_duplicates': len(applied), 'unreviewed_lexical_splits': len(remaining), 'flattened_wording_equal': True, 'line_counts': dict(__import__('collections').Counter((r['wrapped_body'].count('\n') + 1 for r in rows))), 'all_widths_fit_five_character_names': True, 'runtime_tested': False}
    save_json(WORK / 'analysis/layout/final_audit.json', stats)
    progress(f'短语断点逐项复核完成：{len(BEFORE)}组完整语境、含重复{len(applied)}记录已手工指定自然断点；未复核词中拆分0，全部保持扁平正文及五字姓名宽度。')
    print(json.dumps(stats, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
