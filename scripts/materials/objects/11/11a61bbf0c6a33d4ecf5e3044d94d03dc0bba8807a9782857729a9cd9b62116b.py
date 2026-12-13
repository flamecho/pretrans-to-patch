"""Record verified acceptance/archive/recycle results without changing releases."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import json
from pathlib import Path
from archive_closeout import CASE, CLOSE, REPORT, SKILL, WORK, load, progress, save, timestamp

def main():
    result = load(CLOSE / 'recycle_result.json')
    plan = load(CLOSE / 'recycle_plan.json')
    assert result['status'] == 'RECYCLED_AND_VERIFIED', result['status']
    assert result['top_level_targets'] == len(plan['targets']) == 37
    assert result['files'] == plan['file_count']
    assert result['bytes'] == plan['bytes']
    assert not result['permanent_delete_performed'] and (not result['quota_changed'])
    assert result['protected_files_and_archive_unchanged'] and result['preexisting_payloads_preserved']
    for row in result['targets']:
        assert row['status'] == 'RECYCLED_AND_VERIFIED'
        assert not Path(row['target']).exists()
        assert Path(row['metadata']).is_file() and Path(row['payload']).exists()
        assert row['all_paths_sizes_sha256_match']
    remaining = sorted((p.name for p in WORK.iterdir()))
    assert remaining == ['sources', 'translation_database'], remaining
    skill = load(CLOSE / 'skill_changes.json')
    validation = load(CLOSE / 'skill_validation.json')
    acceptance = load(CLOSE / 'acceptance.json')
    delivery = load(REPORT / 'final_delivery_v0.1.3.json')
    summary = {'status': 'COMPLETE', 'completed_at': timestamp(), 'user_accepted': True, 'accepted_version': '0.1.3', 'runtime_tested': False, 'patch_archive': delivery['archive'], 'patch_archive_sha256': delivery['sha256'], 'patch_exe': delivery['exe'], 'patch_exe_sha256': delivery['exe_sha256'], 'release_bytes_unchanged': True, 'skill': str(SKILL), 'case_archive': str(CASE), 'skill_changed': skill['changed'], 'skill_added_count': len(skill['added']), 'skill_removed': skill['removed'], 'skill_validation': validation, 'recycled_targets': result['top_level_targets'], 'recycled_files': result['files'], 'recycled_bytes': result['bytes'], 'all_recycle_payload_hashes_verified': True, 'permanent_delete_performed': False, 'recycle_quota_changed': False, 'retained_project_directories': remaining, 'private_archive': str(CLOSE), 'historical_user_iso': load(CLOSE / 'historical_user_output_absent_before_cleanup.json')}
    save(CLOSE / 'final_closeout.json', summary)
    source_map = {'project_sources': str(WORK / 'sources'), 'translation_database': str(WORK / 'translation_database'), 'source_review_bundle': str(CLOSE / 'project_sources_and_review_inputs.zip'), 'accepted_fonts': str(CLOSE / 'accepted_native_fonts'), 'build_metadata': str(CLOSE / 'retained_metadata'), 'patcher_source_metadata': str(CLOSE / 'retained_patcher_sources'), 'regression_images': str(CLOSE / 'regression_images'), 'shared_fonts': _ptp_config.value('input_fb9b4674fa'), 'skill_case': str(CASE), 'disposition': 'Generated work paths in historical reports are now recycled; use these retained paths. No original game or accepted release was reverted, overwritten or reconstructed.'}
    save(CLOSE / 'retained_path_map.json', source_map)
    state = load(REPORT / '当前阶段.json')
    state.update({'updated': timestamp(), 'stage': 'v0.1.3_user_accepted_archived_and_cleanup_complete', 'runtime_acceptance': 'user_accepted', 'user_accepted': True, 'runtime_tested': False, 'closeout': str(CLOSE / 'final_closeout.json'), 'retained_path_map': str(CLOSE / 'retained_path_map.json'), 'cleanup_status': 'os_recycle_verified'})
    save(REPORT / '当前阶段.json', state)
    ledger_path = REPORT / '字库与译文修订台账_v0.1.3.json'
    ledger = load(ledger_path)
    ledger.update({'status': 'user_accepted_v0.1.3_archived', 'user_accepted': True, 'runtime_tested': False, 'acceptance_record': str(CLOSE / 'acceptance.json'), 'closeout': str(CLOSE / 'final_closeout.json')})
    save(ledger_path, ledger)
    text = f"# 百鬼夜行 PSP v0.1.3 验收归档与清理完成记录\n\n完成时间：{summary['completed_at']}。用户已验收 v0.1.3；本次代理未启动游戏、模拟器或实机，`runtime_tested: false` 保持。\n\n## 成品保留\n\n- ZIP：{delivery['archive']}\n- ZIP SHA-256：`{delivery['sha256']}`\n- EXE：{delivery['exe']}\n- EXE SHA-256：`{delivery['exe_sha256']}{_ptp_config.value('text_data_eed82c331c')}{CASE}{_ptp_config.value('text_data_9ce7db2377')}{WORK}` 内的 37 个明确目标，合计 **{result['files']:,} 个文件、{result['bytes']:,} 字节（约 {result['bytes'] / 1000000000.0:.2f} GB / {result['bytes'] / 1024 ** 3:.2f}{_ptp_config.value('text_data_963fa1c7fe')}"
    (CLOSE / '验收归档与清理完成报告.md').write_text(text, encoding='utf-8')
    progress(f"验收归档与清理已完成：技能新增通用回归指南及61份本作案例材料；{result['top_level_targets']}个临时目标/{result['files']}文件/{result['bytes']}字节回收并核验，成品与原始资料保持。", True)
    print(json.dumps({k: summary[k] for k in ('status', 'recycled_targets', 'recycled_files', 'recycled_bytes', 'release_bytes_unchanged', 'runtime_tested')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
