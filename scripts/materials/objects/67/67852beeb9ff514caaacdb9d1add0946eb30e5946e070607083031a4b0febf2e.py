"""Run FD's source-verified parser in an isolated environment with MAIN advances."""
import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
import importlib
import json
import shutil
import sys
from fd_common import ROOT, OLD, load, save, sha, log
LAYOUT = ROOT / 'layout_work'

def copy_input(relative):
    source, destination = (OLD / relative, LAYOUT / relative)
    if destination.exists():
        if relative == 'translation/frozen_records.jsonl' and (ROOT / 'translation_supplement_ledger.json').exists():
            ledger = load(ROOT / 'translation_supplement_ledger.json')
            assert sha(source) == ledger['source_frozen_sha256']
            refinement = ROOT / 'managed_translation_refinement.json'
            if refinement.exists():
                final = load(refinement)
                assert final['input_frozen_sha256'] == ledger['new_frozen_sha256']
                assert sha(destination) == final['output_frozen_sha256']
            else:
                assert sha(destination) == ledger['new_frozen_sha256']
        else:
            assert sha(destination) == sha(source), str(destination)
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)

def prepare():
    for relative in ['translation/frozen_records.jsonl', 'translation/frozen_pending.json', 'translation/inline_alignment.json', 'translation/inline_alignment_pending.json', 'translation/native_message_plan.json', 'extract/textasset_inventory_by_id.json', 'extract/original_alr_invalid_anchors.json', 'extract/managed_methods.json', 'extract/managed_tables.json']:
        copy_input(relative)
    advance = LAYOUT / 'build/font_advance_map.json'
    advance.parent.mkdir(parents=True, exist_ok=True)
    if advance.exists():
        assert sha(advance) == sha(ROOT / 'font/advance_map.json')
    else:
        shutil.copyfile(ROOT / 'font/advance_map.json', advance)
    limit = LAYOUT / 'translation/cumulative_row_limits.json'
    if not limit.exists():
        save(limit, {})
    supplement_path = ROOT / 'translation_supplement_ledger.json'
    if not supplement_path.exists():
        supplemental = _ptp_config.value('supplemental_1f63fc295c')
        old_hash = sha(OLD / 'translation/frozen_records.jsonl')
        records = [json.loads(line) for line in (LAYOUT / 'translation/frozen_records.jsonl').read_text('utf-8').splitlines()]
        inline_ids = {row['record'] for row in load(LAYOUT / 'translation/inline_alignment.json')}
        assert not inline_ids.intersection(supplemental), 'Re-align inline events before changing such a field.'
        changes = []
        for row in records:
            if row['record'] not in supplemental:
                continue
            assert row['kind'] == 'body'
            changes.append({'record': row['record'], 'asset_id': row['asset_id'], 'asset_name': row['asset_name'], 'source': row['source'], 'previous_target': row['target'], 'target': supplemental[row['record']], 'provenance': 'Current model directly translated retained English dialogue/end card in source context; no translation API.'})
            row['target'] = supplemental[row['record']]
            row['provenance'].append('main_standard_rebuild_direct_english_supplement_20261205')
        assert len(changes) == len(supplemental) == 5
        path = LAYOUT / 'translation/frozen_records.jsonl'
        with path.open('w', encoding='utf-8', newline='\n') as stream:
            for row in records:
                stream.write(json.dumps(row, ensure_ascii=False) + '\n')
        save(supplement_path, {'source_frozen_sha256': old_hash, 'new_frozen_sha256': sha(path), 'changes': changes, 'all_other_record_targets_controls_ids_and_source_spans_unchanged': True})
        log('已在重制副本中补译旧包5处英文正文/结束语并重新冻结：源文、前后语境和新旧译文均列台账；原旧冻结文件不改。此后重排只改变软换行，不将补译与排版混为一项。')
    sys.path.insert(0, str(OLD))
    project = importlib.import_module('project')
    assert Path(project.__file__).resolve() == (OLD / 'project.py').resolve()
    project.ROOT = LAYOUT
    project.log = log
    return project

def main():
    prepare()
    layout = importlib.import_module('plan_layout')
    writer = importlib.import_module('write_scripts')
    pages = importlib.import_module('audit_native_pages')
    limits = importlib.import_module('limit_cumulative_rows')
    managed = importlib.import_module('plan_managed_patch')
    layout.CONFIGS['memory_dialogue'] = layout.CONFIGS['dialogue']
    original_hash = sha(OLD / 'translation/frozen_records.jsonl')
    frozen_hash = sha(LAYOUT / 'translation/frozen_records.jsonl')
    log(_ptp_config.value('text_data_7a35259bfc'))
    layout.main()
    overflows = load(LAYOUT / 'build/script_layout_overflows.json')
    if overflows:
        save(ROOT / 'layout_review_required.json', overflows)
        print(json.dumps({'phase': 'single_record_layout_review', 'overflows': len(overflows), 'samples': overflows[:12]}, ensure_ascii=False, indent=2))
        return
    for iteration in range(6):
        writer.main()
        pages.main()
        if not load(LAYOUT / 'build/native_cumulative_overflows.json'):
            break
        limits.main()
        layout.main()
        assert not load(LAYOUT / 'build/script_layout_overflows.json')
    else:
        raise AssertionError('Cumulative page audit still needs review after six passes.')
    managed.main()
    assert not load(LAYOUT / 'build/managed_layout_pending.json')
    plan = load(LAYOUT / 'build/managed_patch_plan.json')
    headers = load(ROOT / 'source_method_headers.json')
    defaults = []
    for method in headers:
        if method['owner'] not in ['Sqt.ALL.keyvalue', 'Sqt.BV.keyvalue', 'Sqt.FG.keyvalue', 'Sqt.PR.keyvalue']:
            continue
        assert '::.cctor()' in method['signature']
        empty = [i['offset'] for i in method['instructions'] if i['op'] == 'ldsfld' and i['operand'] == 'System.String System.String::Empty']
        assert empty == [61, 86, 111]
        row = {'method_token': method['token'], 'il_offset': empty[0], 'source_op': 'ldsfld', 'source': '', 'target': '千寻', 'owner': method['owner'], 'field': 'default_given_name', 'provenance': 'Match accepted MAIN default name; preserve family/modified Empty assignments.'}
        defaults.append(row)
    assert len(defaults) == 4
    plan.extend(defaults)
    save(ROOT / 'managed_plan.json', plan)
    assert sha(OLD / 'translation/frozen_records.jsonl') == original_hash
    assert sha(LAYOUT / 'translation/frozen_records.jsonl') == frozen_hash
    result = {'status': 'PASS_FD_MAIN_ADVANCE_REFLOW_AND_SCRIPT_REBUILD', 'source_frozen_translation_sha256': original_hash, 'frozen_translation_sha256': frozen_hash, 'separate_direct_supplement_records': 5, 'wording_unchanged_after_new_freeze': True, 'body_records': len(load(LAYOUT / 'build/script_layout_plan.json')), 'scripts': len(load(LAYOUT / 'build/script_build_ledger.json')), 'already_read_indices': len(load(LAYOUT / 'build/alr_build_ledger.json')), 'cumulative': load(LAYOUT / 'build/native_cumulative_summary.json'), 'managed_fields': len(plan), 'default_name_initializers': len(defaults), 'runtime_tested': False}
    save(ROOT / 'layout_report.json', result)
    log(f"FD按MAIN字体重排完成：{result['body_records']}条正文、1085剧本及1085已读索引原生CRLF重建；累计页超界0。托管界面计划{len(plan)}字段，含新增检查的4处默认名。冻结正文不变，继续原布局AOT同步。")
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
