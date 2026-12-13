"""Verify and document this accepted case; never builds or recycles anything."""
import _ptp_source_config_a1a52ea8d4 as _ptp_config
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import zipfile
HERE = Path(__file__).resolve().parent
CASE = HERE.parent
SKILL = CASE.parents[2]
WORK = Path(_ptp_config.value('input_4b999e6588'))
DURABLE = Path(_ptp_config.value('input_a9ef64ac4d'))
REPORT = Path(_ptp_config.value('input_dfa93f0553'))
PROGRESS = Path(_ptp_config.value('input_b21f2aebe2'))

def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()

def read(path):
    return json.loads(path.read_text('utf-8-sig'))

def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main():
    seal_path = HERE / 'final-closeout-manifest.json'
    summary_path = HERE / 'final-summary.json'
    if seal_path.exists() or summary_path.exists() or REPORT.exists():
        raise RuntimeError('Final closeout already exists; inspect it instead of overwriting')
    receipt = read(HERE / 'recycle-receipts.json')
    assert receipt['status'] == 'RECYCLED_AND_VERIFIED'
    assert receipt['original_path'] == str(WORK) and (not WORK.exists())
    assert receipt['source_absent'] and receipt['all_relative_file_hashes_match']
    assert receipt['no_permanent_delete'] and (not receipt['recycle_bin_emptied'])
    assert not receipt['quota_changed'] and receipt['protected_files_unchanged']
    assert receipt['os_delta'] == {'bytes': receipt['bytes'], 'items': 1}
    assert Path(receipt['payload']).is_dir() and Path(receipt['metadata']).is_file()
    raw_receipt = Path(receipt['metadata']).read_bytes()
    offset = 28 if int.from_bytes(raw_receipt[:8], 'little') == 2 else 24
    assert raw_receipt[offset:].decode('utf-16-le').split('\x00', 1)[0] == str(WORK)
    config = read(HERE / 'cleanup-manifest.json')
    inventory_path = Path(config['workspace_inventory'])
    assert sha(inventory_path) == config['workspace_inventory_sha256']
    inventory = read(inventory_path)
    assert (inventory['file_count'], inventory['directory_count_including_root'], inventory['bytes']) == (receipt['files'], receipt['directories'], receipt['bytes'])
    gate = read(Path(config['archive_gate']))
    assert gate['status'] == 'PASS'
    for row in gate['files']:
        assert sha(Path(row['path'])) == row['sha256'], row['path']
    immutable = read(CASE / 'archive-manifest.json')
    for name, row in immutable['files'].items():
        path = CASE / name
        assert path.stat().st_size == row['bytes'] and sha(path) == row['sha256'], name
    protected = read(Path(config['protected_record']))
    assert sha(Path(config['protected_record'])) == config['protected_record_sha256']
    for row in protected['files']:
        path = Path(row['path'])
        stat = path.stat()
        assert stat.st_size == row['bytes'] and stat.st_mtime_ns == row['last_write_ns'], str(path)
        assert sha(path) == row['sha256'], str(path)
    source = protected['source_game']
    source_stat = Path(source['path']).stat()
    assert source_stat.st_size == source['bytes'] and source_stat.st_mtime_ns == source['last_write_ns']
    acceptance = read(HERE / 'acceptance.json')
    assert acceptance['user_acceptance'] and (not acceptance['runtime_tested'])
    patch = Path(acceptance['accepted_package'])
    assert patch.stat().st_size == acceptance['bytes'] and sha(patch) == acceptance['sha256']
    with zipfile.ZipFile(patch) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names)) and archive.testzip() is None
        assert len(names) == 20
    assert read(DURABLE / 'final_verification.json')['status'] == 'PASS'
    state = read(HERE / 'progress-state.json')
    assert state['stop']
    backup = HERE / 'skill-before/SKILL.md'
    renamed_backup = HERE / 'skill-before/SKILL.md.before.txt'
    if backup.exists():
        assert not renamed_backup.exists()
        original_hash = sha(backup)
        backup.rename(renamed_backup)
        assert sha(renamed_backup) == original_hash
        dump(HERE / 'backup-renaming.json', {'from': str(backup), 'to': str(renamed_backup), 'sha256': original_hash, 'content_changed': False, 'reason': 'Prevent the historical SKILL.md backup from appearing as a duplicate installed skill'})
    assert renamed_backup.is_file() and (not backup.exists())
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    mib = receipt['bytes'] / (1024 * 1024)
    text = f"# ソラユメ v1.1.1 验收归档与清理\n\n状态：**完成**。结项时间：{stamp}{_ptp_config.value('text_data_f010a775e8')}{patch}`\n- 大小：{acceptance['bytes']:,}字节。\n- SHA-256：`{acceptance['sha256']}{_ptp_config.value('text_data_39bdd125e4')}{SKILL}{_ptp_config.value('input_dff1fedd0c')}{DURABLE / '完整文本与构建审计_验收归档.zip'}{_ptp_config.value('text_data_c286b754e0')}{WORK}`。\n- 共{receipt['files']:,}个文件、{receipt['directories']:,}个目录（含根目录），{receipt['bytes']:,}字节，约{mib:.2f}{_ptp_config.value('text_data_aee89b429c')}{receipt['metadata']}`。\n- 可恢复载荷：`{receipt['payload']}`。\n- 系统回收站增加1项、{receipt['os_delta']['bytes']:,}字节，与工作区完全一致。操作前{receipt['preexisting_live_payloads_preserved']}项有效回收载荷及其回执均保留；{receipt['preexisting_orphan_metadata_count']}{_ptp_config.value('text_data_20dfd0f21e')}"
    (HERE / '结项报告.md').write_text(text, encoding='utf-8')
    REPORT.write_text(text, encoding='utf-8')
    summary = {'status': 'COMPLETE', 'time': stamp, 'user_acceptance': True, 'runtime_tested': False, 'accepted_patch': str(patch), 'patch_bytes': acceptance['bytes'], 'patch_sha256': acceptance['sha256'], 'skill': str(SKILL), 'archive_assets_checked': len(immutable['files']), 'case_sources': 30, 'durable_audit_members': 118, 'recycled': receipt, 'protected_files_checked': len(protected['files']), 'source_game_size_and_mtime_unchanged': True, 'report': str(REPORT), 'case_report': str(HERE / '结项报告.md'), 'protected_release_files_unchanged': True, 'progress_logger_stop_requested': True}
    dump(summary_path, summary)
    dump(HERE / 'progress-state.json', {'stop': True, 'phase': '结项完成：技能与资料已归档，唯一工作区已回收并核验，成品及源资料保留'})
    line = f"\n- {stamp} 《ソラユメ》验收归档与清理完成：技能经验与本作资料分离归档；{receipt['files']}文件/{receipt['bytes']}字节已回收并核验；v1.1.1成品哈希未变。结项报告：{REPORT}。未永久删除或清空回收站，runtime_tested:false。\n"
    for path in (HERE / '进度.md', PROGRESS):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(line)
    closeout_files = {}
    for path in sorted(HERE.rglob('*')):
        if path.is_file() and path != seal_path:
            closeout_files[path.relative_to(HERE).as_posix()] = {'bytes': path.stat().st_size, 'sha256': sha(path)}
    references = [REPORT, CASE / 'archive-manifest.json', SKILL / 'SKILL.md', SKILL / 'references/reusable-assets.md', SKILL / 'references/soft-wrap-and-versioned-release.md']
    dump(seal_path, {'schema_version': 1, 'time': stamp, 'files': closeout_files, 'external_files': [{'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha(path)} for path in references]})
    seal = read(seal_path)
    for name, row in seal['files'].items():
        path = HERE / name
        assert path.stat().st_size == row['bytes'] and sha(path) == row['sha256']
    for row in seal['external_files']:
        assert sha(Path(row['path'])) == row['sha256']
    assert REPORT.read_bytes() == (HERE / '结项报告.md').read_bytes()
    print(json.dumps({'status': 'COMPLETE_AND_SEALED', 'report': str(REPORT), 'closeout_files_sealed': len(closeout_files), 'recycled_files': receipt['files'], 'recycled_bytes': receipt['bytes'], 'patch_sha256': acceptance['sha256']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
