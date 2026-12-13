"""Read-only artifact verification, followed by closeout receipt bookkeeping.

Never deletes, recycles, restores, patches, or executes game files.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import shutil
import sys
import zipfile
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from project_common import load, progress, write
CLOSE = ROOT / 'closeout-20261207'
ACCEPTANCE = load(CLOSE / 'acceptance.json')
DURABLE = Path(ACCEPTANCE['durable_archive'])
CASE = Path(ACCEPTANCE['skill_case'])
SKILL = CASE.parents[2]

def digest_stream(stream):
    result = hashlib.sha256()
    while (chunk := stream.read(4 * 1024 * 1024)):
        result.update(chunk)
    return result.hexdigest()

def digest(path):
    with Path(path).open('rb') as stream:
        return digest_stream(stream)

def check_file(path, expected_sha256, size=None):
    path = Path(path)
    assert path.is_file(), f'Missing retained file: {path}'
    if size is not None:
        assert path.stat().st_size == size, f'Size mismatch: {path}'
    actual = digest(path)
    assert actual == expected_sha256, f'Hash mismatch: {path}'
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': actual}

def main():
    plan = load(CLOSE / 'cleanup-plan.json')
    receipt_path = CLOSE / 'recycle-receipt.json'
    receipt = load(receipt_path)
    bin_after = load(CLOSE / 'recycle-bin-postcheck.json')
    assert ACCEPTANCE['user_accepted'] and plan['user_accepted']
    assert receipt['authorized'] and (not receipt['permanent_delete'])
    assert not receipt['errors'], receipt['errors']
    expected = {str(Path(item['path'])): item for item in plan['targets']}
    entries = receipt['entries']
    assert len(entries) == len(expected) == plan['target_count']
    assert len({entry['path'] for entry in entries}) == len(entries)
    for entry in entries:
        item = expected[entry['path']]
        assert entry['status'] == 'recycled'
        assert entry['shell_callback_flags'] & 128
        assert (entry['file_count'], entry['bytes']) == (item['file_count'], item['bytes'])
        assert not Path(entry['path']).exists(), entry['path']
    file_count = sum((item['file_count'] for item in entries))
    total_bytes = sum((item['bytes'] for item in entries))
    assert file_count == plan['files'] == 681
    assert total_bytes == plan['bytes'] == 6699226941
    assert bin_after['bytes'] - receipt['recycle_bin_before_bytes'] == total_bytes
    assert bin_after['items'] - receipt['recycle_bin_before_items'] == len(entries)
    patch = check_file(ACCEPTANCE['patch_path'], ACCEPTANCE['patch_sha256'], ACCEPTANCE['patch_size'])
    installed = Path(ACCEPTANCE['game_directory'])
    installed_files = []
    with zipfile.ZipFile(patch['path']) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names)), 'Duplicate release members'
        manifest = json.loads(archive.read('manifest.json'))
        assert set(names) == {'manifest.json'} | {item['path'] for item in manifest['files']}
        for item in manifest['files']:
            info = archive.getinfo(item['path'])
            assert info.file_size == item['size']
            with archive.open(info) as stream:
                assert digest_stream(stream) == item['sha256']
        by_name = {item['path']: item for item in manifest['files']}
        assert len(manifest['runtime_payload']) == 5
        for relative in manifest['runtime_payload']:
            item = by_name[relative]
            installed_files.append(check_file(installed / relative, item['sha256'], item['size']))
        for item in manifest['original_dependencies']:
            check_file(installed / item['path'], item['sha256'], item['size'])
    private_index = Path(plan['private_archive_index'])
    check_file(private_index, plan['private_archive_index_sha256'])
    private_archives = []
    for item in load(private_index)['archives']:
        private_archives.append(check_file(item['path'], item['sha256'], item['bytes']))
    case_manifest = load(CASE / 'archive-manifest.json')
    for item in case_manifest['files']:
        check_file(CASE / item['path'], item['sha256'], item['size'])
    skill_validation = load(CLOSE / 'skill-validation.json')
    assert skill_validation['all_passed']
    for item in skill_validation['updated_files']:
        check_file(item['path'], item['sha256'])
    source_manifest = load(ROOT / 'analysis/source-manifest.json')
    for item in source_manifest:
        check_file(ROOT / item['local'], item['sha256'], item['size'])
    protected = plan['protected']
    retention_warnings = []
    for key, value in protected.items():
        for path in value if isinstance(value, list) else [value]:
            if not Path(path).exists() and key == 'original_game_archive':
                retention_warnings.append({'path': path, 'status': 'not_found_at_historical_path', 'current_location': 'unknown', 'outside_all_cleanup_targets': True, 'restored_or_recreated': False})
                continue
            assert Path(path).exists(), f'Protected {key} missing: {path}'
    check_file(protected['standalone_translation_database'], '1336b885819dd21ba220632e56b75b58bedc532f652dcf975bb8491c45c967c2')
    if Path(protected['original_game_archive']).is_file():
        check_file(protected['original_game_archive'], '9dbbfd973d0738fedb161e4a5fe10a8839b7fe7866bca306e157250122a7f83e')
    font_root = Path(protected['shared_fonts_and_notices'])
    for item in load(ROOT / 'analysis/current-status.json')['candidate_fonts']:
        check_file(font_root / item['file'], item['sha256'])
    for filename in ('LICENSE-ChillRound.txt', 'LICENSE-SourceHanSans.txt', 'LICENSE-SourceHanSerif.txt', 'font-sources.json'):
        assert (font_root / filename).is_file()
    releases = []
    for checksum in sorted(Path(patch['path']).parent.glob('冠を持つ神の手*.zip.sha256.txt')):
        target = checksum.with_name(checksum.name.removesuffix('.sha256.txt'))
        releases.append(check_file(target, checksum.read_text(encoding='utf-8-sig').split()[0]))
    assert len(releases) == 5
    for item in case_manifest['files']:
        if item['path'].startswith('sources/') and Path(item['source']).is_file():
            check_file(item['source'], item['sha256'], item['size'])
    preserved = CLOSE / 'recycle-receipt.incremental-before-summary.json'
    if not preserved.exists():
        shutil.copy2(receipt_path, preserved)
    receipt.update(finished=max((entry['finished'] for entry in entries)), summary_verified_at=datetime.now().astimezone().isoformat(timespec='seconds'), recycled_target_count=len(entries), recycled_file_count=file_count, recycled_bytes=total_bytes, recycle_bin_after_bytes=bin_after['bytes'], recycle_bin_after_items=bin_after['items'], recycle_bin_byte_delta_matches=True, recycle_bin_item_delta_matches=True, all_planned_targets_recycled=True, bookkeeping_recovery={'reason': 'Original PowerShell Measure-Object could not summarize OrderedDictionary entries after all 123 successful moves', 'original_incremental_receipt': str(preserved), 'original_incremental_receipt_sha256': digest(preserved), 'recycle_actions_repeated': False, 'local_script_summary_fixed': True})
    write(receipt_path, receipt)
    categories = Counter()
    for item in entries:
        relative = Path(item['path']).relative_to(ROOT)
        categories[relative.parts[0]] += 1
    now = datetime.now().astimezone().isoformat(timespec='seconds')
    final = {'title': ACCEPTANCE['title'], 'date': '2026-12-07', 'finished': now, 'user_accepted': True, 'runtime_tested': False, 'runtime_tested_by_agent': False, 'phase': 'accepted_archived_and_cleanup_complete', 'all_checks_passed': not retention_warnings, 'artifact_integrity_checks_passed': True, 'cleanup_checks_passed': True, 'completed_with_retention_warnings': bool(retention_warnings), 'patch': patch, 'installed_game': str(installed), 'installed_payload_files_verified': installed_files, 'source_manifest_files_verified': len(source_manifest), 'skill_case_files_verified': len(case_manifest['files']), 'skill_validation_receipt': str(DURABLE / 'skill-validation.json'), 'private_archives_verified': private_archives, 'all_five_delivered_release_zips_verified': releases, 'all_protected_paths_exist': not retention_warnings, 'retention_warnings': retention_warnings, 'game_files_written_during_closeout': False, 'recycled_targets': len(entries), 'recycled_files': file_count, 'recycled_bytes': total_bytes, 'recycled_top_level_categories': dict(categories), 'permanent_delete': False, 'cleanup_errors': [], 'recycle_bin_byte_and_item_deltas_match': True, 'receipt': str(DURABLE / 'recycle-receipt.json'), 'historical_data_recovery': 'Restore private archives only to a new isolated workspace; never restore originals over accepted game'}
    write(CLOSE / 'final-closeout.json', final)
    status_path = ROOT / 'analysis/current-status.json'
    status = load(status_path)
    status.update(phase=final['phase'], user_accepted=True, release_accepted=True, runtime_tested=False, runtime_tested_by_agent=False, archival_complete=True, cleanup_complete=True, cleanup_permanent_delete=False, retention_warnings=retention_warnings, final_closeout=str(DURABLE / 'final-closeout.json'), recycle_receipt=str(DURABLE / 'recycle-receipt.json'), next_steps=[], user_latest_feedback='用户已验收v5，已完成技能归档及仅回收站清理', choice_transition_fix='Original identity repair retained in user-accepted v5; agent static-only verification', historical_resource_candidate=status.get('resource_candidate'), resource_candidate='Temporary candidates recycled; accepted v5 ZIP retained')
    analysis_archive = str(DURABLE / '完整分析台账_20261207.zip')
    status['archived_evidence_members'] = {'regression_evidence': 'analysis/regression-choice-loading-20261207/', 'name_separator_revision_report': 'analysis/revision-name-separator-20261207/release-artifact.v4.json', 'first_person_revision_report': 'analysis/revision-first-person-20261207/release-artifact.v5.json'}
    for key in status['archived_evidence_members']:
        status[key] = analysis_archive
    write(status_path, status)
    summary = f"# 《冠を持つ神の手 Unity版》验收归档与清理完成\n\n- 日期：2026-12-07。用户已验收v5；代理未启动游戏，`runtime_tested: false`。\n- 成品：`{patch['path']}`。\n- 大小：{patch['bytes']:,} 字节。SHA256：`{patch['sha256']}`。\n- 已安装汉化副本：`{installed}`。五个补丁文件与成品逐项一致，收尾过程未写入游戏文件或存档。\n- 技能：`{SKILL}{_ptp_config.value('text_data_9ab33035a6')}{CASE}`；完整分析台账、历史工具输入和程序审计：`{DURABLE}{_ptp_config.value('text_data_da8a68938a')}"
    (CLOSE / '收尾报告.md').write_text(summary, encoding='utf-8')
    for destination in (DURABLE, CASE / 'closeout'):
        for filename in ('recycle-receipt.json', 'recycle-receipt.incremental-before-summary.json', 'recycle-bin-postcheck.json', 'final-closeout.json', '收尾报告.md'):
            shutil.copy2(CLOSE / filename, destination / filename)
    shutil.copy2(status_path, DURABLE / 'final-project-status.json')
    retention_path = DURABLE / 'retention-and-recovery.json'
    retention = load(retention_path)
    retention.update(cleanup_complete=True, cleanup_receipt=str(DURABLE / 'recycle-receipt.json'), final_closeout=str(DURABLE / 'final-closeout.json'), recycled_target_count=len(entries), recycled_file_count=file_count, recycled_bytes=total_bytes, permanent_delete=False, retention_warnings=retention_warnings)
    write(retention_path, retention)
    progress('验收归档与仅回收站清理已完成', [f"v5成品和安装的5个文件哈希保持；成品SHA256 {patch['sha256']}。", '123项、681个临时文件共6699226941字节已入回收站；回收站条目和字节增量完全一致，无永久删除。', '译库/source/共享字体/依赖/全部历史发布与独立修订备份均保留；历史原版ZIP不在记录路径，已明确登记且不属于清理范围。代理未启动游戏或改写存档。', f'终检报告、回收回执和保留/恢复索引已同步至{DURABLE}及技能案例closeout。'])
    print(json.dumps({key: final[key] for key in ('phase', 'all_checks_passed', 'recycled_targets', 'recycled_files', 'recycled_bytes', 'recycled_top_level_categories', 'patch', 'source_manifest_files_verified', 'skill_case_files_verified', 'retention_warnings')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
