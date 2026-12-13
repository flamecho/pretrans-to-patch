"""Verify OS recycle payloads, archived evidence and unchanged accepted products."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2acd589aad as _ptp_config
from archive_closeout import *
from prepare_cleanup import file_sha

def main():
    plan = json.loads((REPORT / '回收计划.json').read_text('utf-8-sig'))
    receipts = json.loads((REPORT / '回收站回执.json').read_text('utf-8-sig'))
    result = json.loads((REPORT / '回收站操作结果.json').read_text('utf-8-sig'))
    assert result['status'] == 'recycled' and result['permanent_delete_used'] is False and (result['bin_emptied'] is False)
    assert len(receipts) == len(plan['targets']) == 6
    by_root = {row['original_path']: row for row in receipts}
    totals = {}
    with gzip.open(REPORT / '回收前逐文件清单.jsonl.gz', 'rt', encoding='utf-8') as source:
        for line in source:
            row = json.loads(line)
            receipt = by_root[row['root']]
            path = Path(receipt['recycle_payload']) / row['relative']
            assert path.is_file() and path.stat().st_size == row['bytes']
            assert file_sha(path) == row['sha256'], str(path)
            current = totals.setdefault(row['root'], dict(files=0, bytes=0))
            current['files'] += 1
            current['bytes'] += row['bytes']
    for scope in plan['targets']:
        assert not Path(scope['path']).exists()
        receipt = by_root[scope['path']]
        payload = Path(receipt['recycle_payload'])
        assert payload.is_dir()
        current = totals.get(scope['path'], dict(files=0, bytes=0))
        assert current == dict(files=scope['files'], bytes=scope['bytes'])
        assert len([p for p in payload.rglob('*') if p.is_file()]) == scope['files']
        assert Path(receipt['recycle_metadata']).is_file()
    acceptance = json.loads((ASSET / 'acceptance-and-preservation.json').read_text('utf-8'))
    preserved = []
    for row in acceptance['protected']:
        if row.get('exists_at_closeout', True):
            path = Path(row['path'])
            assert path.exists()
            if row.get('sha256'):
                assert file_sha(path) == row['sha256']
            preserved.append(row)
    for row in acceptance['installed']['files']:
        assert file_sha(Path(acceptance['installed']['mod_directory']) / row['path']) == row['sha256']
    install = acceptance['installed']
    for old in install['old_mods']:
        for row in old['files']:
            assert file_sha(Path(old['backup']) / row['path']) == row['sha256']
    manifest = json.loads((ASSET / 'archive-manifest.json').read_text('utf-8'))
    for row in manifest['source_snapshots_and_evidence']:
        path = Path(row['archived'])
        assert file_sha(path) == row.get('compressed_sha256', row['sha256'])
    assert file_sha(Path(manifest['durable_ledger_archive'])) == manifest['durable_ledger_sha256']
    receipt_result = dict(status='PASS', accepted=True, acceptance_date='2026-12-06', release=acceptance['archive']['archive'], release_sha256=acceptance['archive']['sha256'], installed_mod=install['mod_directory'], installed_files_verified=4, recovery_backup=install['backup_directory'], recycled_directories=len(receipts), recycled_files=plan['total_files'], recycled_bytes=plan['total_bytes'], every_recycled_file_hash_checked=True, permanent_delete_used=False, bin_emptied=False, original_game_recorded_path_missing=True, retained_original_inputs=str(REPORT / '保留输入'), archived_source_evidence_records=len(manifest['source_snapshots_and_evidence']), compressed_ledger_records=manifest['archived_ledger_records'], skill_folder=str(SKILL), asset_folder=str(ASSET), agent_runtime_tested=False, user_acceptance_recorded=True, protected_products_unchanged=True, existing_recycle_receipts_preserved=result['existing_receipts_preserved'])
    save(REPORT / '最终归档清理核验.json', receipt_result)
    sidecar = Path(receipt_result['release']).with_name(Path(receipt_result['release']).stem + '_验收归档记录.json')
    assert not sidecar.exists()
    save(sidecar, receipt_result)
    for source in REPORT.iterdir():
        if source.is_file() and (source.suffix in ('.py', '.ps1', '.cs', '.json') or source.name == '回收前逐文件清单.jsonl.gz'):
            destination = ASSET / 'closeout' / source.name
            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination.exists():
                assert destination.read_bytes() == source.read_bytes()
            else:
                shutil.copyfile(source, destination)
    hashes = []
    for path in sorted(ASSET.rglob('*')):
        if path.is_file():
            hashes.append(dict(path=path.relative_to(ASSET).as_posix(), bytes=path.stat().st_size, sha256=file_sha(path)))
    save(REPORT / '技能归档最终文件哈希.json', hashes)
    summary = f"# 忍び、恋うつつ 验收后归档与清理\n\n用户已验收v1.1.3。成品ZIP保持原字节、原位置：{receipt_result['release']}。\n\nSHA-256：{receipt_result['release_sha256']}。\n\nEden安装保留：{install['mod_directory']}。四个文件均与验收补丁一致。恢复备份保留：{install['backup_directory']}{_ptp_config.value('text_data_ebbfe42591')}{len(manifest['source_snapshots_and_evidence'])}{_ptp_config.value('text_data_9ba9c97c65')}{plan['total_files']}个文件、{plan['total_bytes']}字节（{plan['total_bytes'] / 1024 ** 3:.2f} GiB）。包括解包/回包副本、字库候选和失败试验、替代字体预览、中间脚本、封包暂存、隔离安装/恢复测试副本及重复台账。每项均有Windows回收站回执，所有{plan['total_files']}个文件在回收站逐一重新核对哈希。未永久删除，未清空回收站，原有{result['existing_receipts_preserved']}{_ptp_config.value('text_data_464ff83ea6')}"
    (REPORT / '归档清理完成说明.md').write_text(summary, encoding='utf-8')
    record(f"验收后归档清理完成：6目录、{plan['total_files']}文件已入回收站并逐文件哈希核对；原有回收站项目保留。技能归档与成品ZIP、Eden安装、恢复备份均复核通过，成品未改动。")
    print(json.dumps(receipt_result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
