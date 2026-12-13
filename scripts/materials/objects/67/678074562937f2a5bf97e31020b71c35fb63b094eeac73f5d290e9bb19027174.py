"""Resume only the three reviewed FD UI fields; preserve verified body outputs."""
import _ptp_source_config_c2377310ae as _ptp_config
import hashlib
import importlib
import json
from fd_common import ROOT, OLD, DURABLE, load, save, sha, log
from reflow_and_rebuild import prepare, LAYOUT

def main():
    prepare()
    original_hash = sha(OLD / 'translation/frozen_records.jsonl')
    frozen = LAYOUT / 'translation/frozen_records.jsonl'
    records = [json.loads(line) for line in frozen.read_text('utf-8').splitlines()]
    refinement_path = ROOT / 'managed_translation_refinement.json'
    if not refinement_path.exists():
        before = sha(frozen)
        row = next((row for row in records if row['record'] == 199270))
        assert row['kind'] == 'managed:description'
        previous = row['target']
        assert previous == '今天是ＴＹＢ的第一天。被选中的山手ＢＯＹＳ们，各自迎来了启程的时刻。'
        target = '今天是ＴＹＢ的第一天。入选的山手ＢＯＹＳ们，各自踏上了旅程。'
        row['target'] = target
        row['provenance'].append('current_model_source_checked_managed_summary_refinement_20261205')
        with frozen.open('w', encoding='utf-8', newline='\n') as stream:
            for record in records:
                stream.write(json.dumps(record, ensure_ascii=False) + '\n')
        save(refinement_path, {'input_frozen_sha256': before, 'output_frozen_sha256': sha(frozen), 'record': row['record'], 'kind': row['kind'], 'source': row['source'], 'previous_target': previous, 'target': target, 'reason': 'Source-checked concise summary for the native two-row widget; do not split the selected BOYS noun phrase, shrink the font, or change the frame.', 'all_other_records_and_all_body_records_unchanged': True, 'provenance': 'Current model direct refinement in source context; no external translation API.'})
    refinement = load(refinement_path)
    assert sha(frozen) == refinement['output_frozen_sha256']
    old = [json.loads(line) for line in (OLD / 'translation/frozen_records.jsonl').read_text('utf-8').splitlines()]
    allowed = {r['record']: r['target'] for r in load(ROOT / 'translation_supplement_ledger.json')['changes']}
    allowed[199270] = refinement['target']
    assert len(old) == len(records)
    for source, target in zip(old, records):
        assert source.keys() == target.keys()
        for key in source:
            if key == 'target' and source['record'] in allowed:
                assert target[key] == allowed[source['record']]
            elif key == 'provenance' and source['record'] in allowed:
                assert target[key][:len(source[key])] == source[key]
            else:
                assert target[key] == source[key], (source['record'], key)
    reused = []
    for name in ['script_build_ledger.json', 'alr_build_ledger.json']:
        ledger = load(LAYOUT / 'build' / name)
        assert len(ledger) == 1085
        for entry in ledger:
            assert sha(entry['path']) == entry['sha256']
        reused.append({'ledger': name, 'sha256': sha(LAYOUT / 'build' / name), 'files': len(ledger)})
    assert not load(LAYOUT / 'build/script_layout_overflows.json')
    assert not load(LAYOUT / 'build/native_cumulative_overflows.json')
    cumulative = load(LAYOUT / 'build/native_cumulative_summary.json')
    assert cumulative['overflow_pages'] == 0
    layout = importlib.import_module('plan_layout')
    managed = importlib.import_module('plan_managed_patch')
    reviewed = _ptp_config.value('reviewed_ec71a1ca55')
    by_target = {}
    for record in records:
        if record['record'] in reviewed:
            explanation = record['target'].split('】', 1)[1]
            lines = reviewed[record['record']]
            assert ''.join(lines) == explanation
            by_target[explanation] = lines
    assert len(by_target) == 2
    base = layout.Wrapper

    class ReviewedWrapper(base):

        def wrap(self, text, width, maxrows, size, **kwargs):
            if text in by_target:
                lines = by_target[text]
                assert len(lines) <= maxrows and all((self.width(line, size) <= width for line in lines))
                assert all((line[0] not in layout.CLOSING for line in lines))
                return (lines, [])
            return super().wrap(text, width, maxrows, size, **kwargs)
    managed.Wrapper = ReviewedWrapper
    managed.main()
    assert not load(LAYOUT / 'build/managed_layout_pending.json')
    plan = load(LAYOUT / 'build/managed_patch_plan.json')
    defaults = []
    for method in load(ROOT / 'source_method_headers.json'):
        if method['owner'] not in ['Sqt.ALL.keyvalue', 'Sqt.BV.keyvalue', 'Sqt.FG.keyvalue', 'Sqt.PR.keyvalue']:
            continue
        assert '::.cctor()' in method['signature']
        empty = [i['offset'] for i in method['instructions'] if i['op'] == 'ldsfld' and i['operand'] == 'System.String System.String::Empty']
        assert empty == [61, 86, 111]
        defaults.append({'method_token': method['token'], 'il_offset': empty[0], 'source_op': 'ldsfld', 'source': '', 'target': '千寻', 'owner': method['owner'], 'field': 'default_given_name', 'provenance': 'Match accepted MAIN default name; preserve family/modified Empty assignments.'})
    assert len(defaults) == 4
    plan.extend(defaults)
    assert len(plan) == 3043
    save(ROOT / 'managed_plan.json', plan)
    wrapper = ReviewedWrapper(records)
    save(ROOT / 'manual_managed_layout_review.json', {'summary_refinement_ledger': str(refinement_path), 'wrap_only_explanations': [{'record': key, 'lines': lines, 'widths': [wrapper.width(line, 13) for line in lines]} for key, lines in reviewed.items()], 'reason': 'Complete punctuation and phrase boundaries; no line-length balancing. The standalone 地下 keeps the indivisible parenthetical English term intact within 350 units.', 'body_outputs_reused_after_hash_verification': reused, 'original_history_lookup_unchanged': True, 'history_alias_map_from_old_planner_is_diagnostic_only_no_helper_applied': True})
    assert sha(OLD / 'translation/frozen_records.jsonl') == original_hash
    result = {'status': 'PASS_FD_MAIN_ADVANCE_REFLOW_AND_SCRIPT_REBUILD', 'source_frozen_translation_sha256': original_hash, 'frozen_translation_sha256': sha(frozen), 'separate_direct_supplement_records': 5, 'separate_managed_summary_refinements': 1, 'wording_unchanged_after_new_freeze': True, 'body_records': len(load(LAYOUT / 'build/script_layout_plan.json')), 'scripts': 1085, 'already_read_indices': 1085, 'cumulative': cumulative, 'managed_fields': len(plan), 'default_name_initializers': 4, 'runtime_tested': False}
    save(ROOT / 'layout_report.json', result)
    save(DURABLE / '排版与正文重建核验.json', result)
    status = load(ROOT / 'plan.json')
    for index, step in enumerate(status['steps']):
        step['status'] = 'completed' if index < 2 else 'in_progress' if index == 2 else 'pending'
    save(ROOT / 'plan.json', status)
    log(_ptp_config.value('text_data_cdfc697696'))
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
