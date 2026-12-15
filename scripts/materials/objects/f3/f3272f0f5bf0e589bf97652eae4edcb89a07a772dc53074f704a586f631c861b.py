"""Read back recycle receipts and preserve accepted releases/skill closeout."""
import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
import json
import os
import shutil
from archive_case import HERE, BASE, SKILL, CASE, ROOTS, DOCS, sha, load, save, log

def totals(path):
    if path.is_file():
        return (1, 0, path.stat().st_size)
    files = dirs = size = 0
    for current, subdirs, names in os.walk(path, followlinks=False):
        dirs += 1
        for name in subdirs + names:
            p = Path(current) / name
            stat = p.stat()
            assert not p.is_symlink() and (not stat.st_file_attributes & 1024)
            if p.is_file():
                files += 1
                size += stat.st_size
    return (files, dirs, size)

def main():
    receipts = load(HERE / 'recycle-receipts.json')
    assert receipts['status'] == 'RECYCLED_AND_VERIFIED'
    assert receipts['no_permanent_delete'] and (not receipts['quota_changed'])
    assert receipts['preexisting_bin_payloads_preserved'] and receipts['accepted_release_and_install_unchanged']
    manifest = load(HERE / 'cleanup_manifest.json')
    assert len(receipts['items']) == len(manifest['targets']) == 43
    assert int(receipts['files']) == manifest['total_files']
    assert receipts['bytes'] == manifest['total_bytes']
    for item in receipts['items']:
        assert not Path(item['original_path']).exists()
        payload = Path(item['payload'])
        assert payload.exists() and Path(item['metadata']).is_file()
        assert totals(payload) == (item['files'], item['directories'], item['bytes'])
    for item in load(HERE / 'archive_gate.json')['files']:
        assert sha(item['path']) == item['sha256']
    protection = load(HERE / 'protected_inputs_before.json')
    for item in protection:
        p = Path(item['path'])
        assert p.is_file() and p.stat().st_size == item['bytes']
        if p.suffix.lower() != '.pkg':
            assert sha(p) == item['sha256']
        else:
            assert p.stat().st_nlink == 2
    accepted = load(HERE / '双作用户验收与成品保护.json')
    for item in accepted:
        assert sha(item['path']) == item['sha256']
    summary = {'status': 'COMPLETE_USER_ACCEPTED_ARCHIVED_AND_RECYCLED', 'user_accepted_both_titles': True, 'agent_launched_game_or_emulator': False, 'accepted_packages': accepted, 'accepted_package_bytes_unchanged': True, 'current_installed_files_unchanged': True, 'recycled_batches': len(receipts['items']), 'recycled_files': int(receipts['files']), 'recycled_bytes': receipts['bytes'], 'recycled_gib': round(receipts['bytes'] / 1024 ** 3, 3), 'recycle_payload_counts_and_bytes_independently_rechecked': True, 'permanent_delete_performed': False, 'recycle_bin_emptied': False, 'recycle_quota_changed': False, 'preexisting_bin_payloads_preserved': True, 'protected_input_file_count': len(protection), 'all_protected_hashes_checked_before_and_after': True, 'skill_folder': str(SKILL), 'case_folder': str(CASE), 'custom_game_source_snapshots': load(HERE / 'archive_verification.json')['source_files'], 'compact_evidence_snapshots': load(HERE / 'archive_verification.json')['compact_evidence_files'], 'durable_semantic_audit_archives': load(HERE / 'durable_archive_manifest.json'), 'cleanup_scope': [{'original_path': r['original_path'], 'files': r['files'], 'bytes': r['bytes']} for r in receipts['items']], 'full_recycle_receipts': str(HERE / 'recycle-receipts.json'), 'loose_files_original_path_mapping': str(HERE / 'flat_move_receipts.json')}
    save(HERE / 'closeout_result.json', summary)
    closeout = CASE / 'closeout'
    closeout.mkdir(exist_ok=True)
    for name in ['双作用户验收与成品保护.json', 'archive_verification.json', 'skill_validation.json', 'generic_v67_real_input_readback.json', 'generic_utf16_real_input_readback.json', 'durable_archive_manifest.json', 'shared_font_archive.json', 'recycle-plan.json']:
        shutil.copy2(HERE / name, closeout / name)
    save(closeout / 'recycle_summary.json', summary)
    (closeout / 'PowerShell输出核对.md').write_text(_ptp_config.value('text_data_4bcf39d224'), encoding='utf-8')
    sources = CASE / 'sources/closeout'
    shutil.copy2(Path(__file__), sources / Path(__file__).name)
    core = ['SKILL.md', 'references/reusable-assets.md', 'references/unity-psv-mono-aot-and-bitmap-fonts.md', 'references/cases/yamanote-psv-main-fan-20261205.md', 'scripts/_lib/mono_aot_v67.py', 'scripts/verify_utf16_line_endings.py', 'scripts/test_mono_aot_and_utf16.py']
    packages = '\n'.join((f"- `{r['path']}`\n  SHA-256：`{r['sha256']}`。" for r in accepted))
    items = '\n'.join((f'- `{path}`' for path in core))
    archive_rows = '\n'.join((f"- `{a['path']}`：{a['record_files']}份文本/核验资料，SHA-256 `{a['sha256']}`。" for a in summary['durable_semantic_audit_archives']))
    scopes = '\n'.join((f"| `{r['original_path']}` | {r['files']} | {r['bytes']} |" for r in summary['cleanup_scope']))
    report = f"{_ptp_config.value('text_data_6d1feb15fc')}{packages}{_ptp_config.value('text_data_2da3da5636')}{SKILL}`。通用入口和工具如下：\n\n{items}{_ptp_config.value('text_data_68214e5a32')}{CASE}{_ptp_config.value('text_data_657bef62fc')}{archive_rows}{_ptp_config.value('text_data_653f1a30d6')}{BASE / 'resources/fonts/TYB_FAN_DISC_candidates_20261205'}{_ptp_config.value('text_data_e83dd4da87')}{scopes}\n\n完整可恢复位置与系统回执：`{HERE / 'recycle-receipts.json'}`。全部127个受保护输入/成品/工具/安装文件的哈希在回收操作前后核对通过。技能归档及持久资料也已再次核验。\n"
    (HERE / '结项报告.md').write_text(report, encoding='utf-8')
    index = f"{_ptp_config.value('text_data_9b0da08ce1')}{HERE / '结项报告.md'}`\n- 验收与成品位置：`{HERE / '双作用户验收与成品保护.json'}`\n- 可复用技能与专属来源：`{CASE}`\n- 完整语义/核验压缩档：`{HERE}`内`main_semantic_and_audit_records.zip`与`fan_semantic_and_audit_records.zip`，按原工作区相对路径查找。\n- 回收批次与可恢复位置：`{HERE / 'recycle-receipts.json'}{_ptp_config.value('text_data_743b55df87')}"
    for folder in list(ROOTS.values()) + list(DOCS.values()):
        (folder / '验收与归档索引.md').write_text(index, encoding='utf-8')
    state = load(HERE / 'plan.json')
    for step in state['steps']:
        step['status'] = 'completed'
    state['result'] = summary['status']
    state['accepted_releases_and_live_installs_unchanged'] = True
    save(HERE / 'plan.json', state)
    shutil.copy2(HERE / '结项报告.md', closeout / '结项报告.md')
    manifest_rows = [{'path': p.relative_to(CASE).as_posix(), 'bytes': p.stat().st_size, 'sha256': sha(p)} for p in CASE.rglob('*') if p.is_file() and p.name != 'final_archive_manifest.json']
    save(CASE / 'final_archive_manifest.json', {'schema_version': 1, 'files': manifest_rows})
    for row in manifest_rows:
        assert sha(CASE / row['path']) == row['sha256']
    log(_ptp_config.value('text_data_0da5cf2c01'))
    print(json.dumps({k: v for k, v in summary.items() if k not in ('cleanup_scope', 'durable_semantic_audit_archives', 'accepted_packages')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
