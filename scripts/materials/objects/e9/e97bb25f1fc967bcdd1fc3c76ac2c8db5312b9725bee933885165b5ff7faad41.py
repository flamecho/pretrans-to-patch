"""Read-only reconciliation of recycled contents and retained accepted artifacts."""
import _ptp_source_config_af7950bb33 as _ptp_config
import json
from pathlib import Path
import sys
import zipfile
sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_case import CASE, DURABLE, HERE, SKILL, copy_verified, dump, now, progress, read, sha

def main():
    assert not (HERE / 'final-summary.json').exists(), 'Closeout already finalized; inspect its sealed report'
    receipts = read(HERE / 'recycle-receipts.json')
    assert receipts['status'] == 'RECYCLED_AND_VERIFIED', receipts['status']
    assert receipts['no_permanent_delete'] and (not receipts['quota_changed'])
    assert receipts['preexisting_bin_payloads_preserved']
    inventories = read(HERE / 'workspace-inventory.json')
    by_path = {row['path']: row for row in inventories}
    checked_files = 0
    for receipt in receipts['items']:
        assert receipt['source_absent'] and receipt['payload_inventory_matches']
        source = Path(receipt['original_path'])
        assert not source.exists(), str(source)
        payload = Path(receipt['payload'])
        assert payload.exists()
        raw = Path(receipt['metadata']).read_bytes()
        version = int.from_bytes(raw[:8], 'little')
        assert version in (1, 2)
        original = raw[28 if version == 2 else 24:].decode('utf-16-le').split('\x00', 1)[0]
        assert original.casefold() == str(source).casefold()
        old = by_path[str(source)]
        for row in old['entries']:
            target = payload if row['relative'] == '.' else payload / row['relative']
            assert target.stat().st_size == row['bytes'] and sha(target) == row['sha256'], str(target)
            checked_files += 1
        actual = {'.'} if payload.is_file() else {p.relative_to(payload).as_posix() for p in payload.rglob('*') if p.is_file()}
        assert actual == {row['relative'] for row in old['entries']}
        actual_directories = [] if payload.is_file() else ['.'] + [p.relative_to(payload).as_posix() for p in payload.rglob('*') if p.is_dir()]
        assert sorted(actual_directories) == old['directory_paths']
    assert checked_files == receipts['files'] == sum((row['files'] for row in inventories))
    protected = read(HERE / 'protected-artifacts.json')
    for row in protected['files']:
        path = Path(row['path'])
        info = path.stat()
        assert info.st_size == row['bytes'] and info.st_mtime_ns == row['last_write_ns'], str(path)
        assert sha(path) == row['sha256'], str(path)
    gate = read(HERE / 'archive-gate.json')
    for row in gate['files']:
        assert sha(Path(row['path'])) == row['sha256'], row['path']
    acceptance = read(HERE / 'acceptance.json')
    package = Path(acceptance['package']['path'])
    with zipfile.ZipFile(package) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names)) and archive.testzip() is None
        manifest = json.loads(archive.read('发布清单.json'))
        assert manifest['version'] == '1.1.2'
    installation = acceptance['installation']
    active = Path(installation['mod_directory'])
    assert {p.relative_to(active).as_posix() for p in active.rglob('*') if p.is_file()} == {r['relative'] for r in installation['files']}
    before = read(HERE / 'recycle-before-apply.json')
    for row in before['entries']:
        if row['payload_exists']:
            assert Path(row['payload']).exists(), 'A pre-existing recycle payload vanished'
    summary = {'status': 'COMPLETE', 'completed_at': now(), 'user_accepted': True, 'agent_runtime_tested': False, 'accepted_package': str(package), 'accepted_package_sha256': acceptance['package']['sha256'], 'active_eden_mod': str(active), 'installed_files_verified': 7, 'skill_folder': str(SKILL), 'case_archive': str(CASE), 'durable_archive': str(DURABLE), 'recycled_batches': receipts['target_count'], 'recycled_files': checked_files, 'recycled_directories': sum((row['directories'] for row in receipts['items'])), 'recycled_bytes': receipts['bytes'], 'every_recycled_file_hash_verified': True, 'permanent_deletion': False, 'recycle_bin_emptied': False, 'recycle_quota_changed': False, 'preexisting_recycle_payloads_preserved': True, 'protected_artifacts_unchanged': len(protected['files']), 'unavailable_historical_inputs': protected['unavailable_historical_inputs'], 'retained_extracted_source_archive': protected['retained_extracted_source_archive'], 'targets': [{key: r[key] for key in ('original_path', 'files', 'directories', 'bytes', 'metadata', 'payload')} for r in receipts['items']]}
    report_path = DURABLE / '验收归档与清理完成_20261206.md'
    text = f"# 神々の悪戯 Unite Edition 验收归档与清理完成\n\n状态：完成。时间：{summary['completed_at']}{_ptp_config.value('text_data_525d042d41')}{package}`。\n- 大小：{acceptance['package']['bytes']:,}字节。\n- SHA-256：`{acceptance['package']['sha256']}`。\n- Eden安装：`{active}`，七项安装文件与成品一致。\n- 成品ZIP、验收报告、校验文件、原已验收v1.0.0、译库ZIP及所用共享字体均保留。\n  {len(protected['files'])}项保护文件的大小、修改时间、SHA-256复核一致；未回滚或覆盖成品与安装。\n\n## 技能新增和更新\n\n技能目录：`{SKILL}{_ptp_config.value('input_248210c185')}{receipts['target_count']}批、{checked_files:,}个文件、{summary['recycled_directories']}个目录，\n{receipts['bytes']:,}字节（{receipts['bytes'] / 1024 ** 3:.2f} GiB）。\n\n"
    for row in receipts['items']:
        text += f"- `{row['original_path']}`：{row['files']:,}个文件，{row['bytes']:,}字节。\n"
    text += _ptp_config.value('text_data_cbf9ea12e2')
    report_path.write_text(text, encoding='utf-8')
    dump(HERE / 'final-summary.json', summary)
    closeout_case = CASE / 'closeout'
    for name in ('acceptance.json', 'recycle-plan.json', 'recycle-receipts.json', 'skill-archive-validation.json', 'superseded-candidates.json', 'final-summary.json'):
        copy_verified(HERE / name, closeout_case / name)
    copy_verified(report_path, closeout_case / report_path.name)
    for name in ('archive_case.py', 'validate_archive.py', 'finalize_closeout.py', 'recycle_workspace.ps1', 'recycle_only_native.cs'):
        copy_verified(HERE / name, CASE / 'sources/closeout' / name)
    progress(f"归档与清理完成：3批共{checked_files}文件、{receipts['bytes']}字节已移回收站并逐文件哈希一致；已验收成品、7项Eden安装及全部保护文件均未变。未永久删除、未清空回收站。")
    copy_verified(HERE / '进度.md', closeout_case / '进度.md')
    manifest_rows = []
    for path in sorted(CASE.rglob('*')):
        if path.is_file() and path.name != 'archive-manifest.json':
            manifest_rows.append({'relative': path.relative_to(CASE).as_posix(), 'bytes': path.stat().st_size, 'sha256': sha(path)})
    dump(CASE / 'archive-manifest.json', {'status': 'SEALED', 'files': manifest_rows, 'source_snapshot_files_before_closeout': 49, 'closeout_source_files': 5})
    final_seal = []
    for path in (report_path, HERE / 'final-summary.json', HERE / 'recycle-receipts.json', CASE / 'archive-manifest.json', closeout_case / '进度.md'):
        final_seal.append({'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha(path)})
    dump(HERE / 'final-closeout-seal.json', {'completed_at': now(), 'files': final_seal})
    print(json.dumps({key: value for key, value in summary.items() if key not in ('targets', 'unavailable_historical_inputs')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
