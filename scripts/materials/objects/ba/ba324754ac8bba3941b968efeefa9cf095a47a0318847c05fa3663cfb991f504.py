"""Verify the Recycle Bin receipts and retain a durable accepted closeout record."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from datetime import datetime, timedelta, timezone
from pathlib import Path
import gzip
import hashlib
import json
import shutil
import zipfile
ROOT = Path(_ptp_config.value('input_95888009f1'))
REPORT = Path(_ptp_config.value('input_90aac2a9db'))
CLOSEOUT = REPORT / '收尾归档_20261206'
SKILL = Path(_ptp_config.value('input_099d95d834'))
CASE = SKILL / 'project-cases/souten-pc-20261206'
PLAN = json.loads((CLOSEOUT / '回收计划.json').read_text(encoding='utf-8'))
RESULT = json.loads((CLOSEOUT / '回收站操作结果.json').read_text(encoding='utf-8-sig'))
RECEIPTS = json.loads((CLOSEOUT / '回收站回执.json').read_text(encoding='utf-8-sig'))
LOCAL_TZ = timezone(timedelta(hours=8))

def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()

def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main():
    expected_targets = [_ptp_config.value('input_262a842d57'), _ptp_config.value('input_3fe6ca4185')]
    assert RESULT['status'] == 'recycled_and_verified'
    assert RESULT['permanent_delete_used'] is False and RESULT['bin_emptied'] is False
    assert RESULT['agent_runtime_tested'] is False
    assert [row['original_path'] for row in RECEIPTS] == expected_targets
    assert [row['path'] for row in PLAN['targets']] == expected_targets
    assert [row['original_path'] for row in RESULT['targets']] == expected_targets
    assert PLAN['total_files'] == 511 and PLAN['total_bytes'] == 529953572
    assert len(RECEIPTS) == 2
    assert all((not Path(path).exists() for path in expected_targets))
    assert PLAN['original_game_path_at_closeout']['exists'] is False
    assert PLAN['patched_copy_is_currently_absent_and_will_not_be_recreated'] is True
    listing_path = Path(PLAN['per_file_manifest'])
    assert sha(listing_path) == PLAN['per_file_manifest_sha256']
    frozen = []
    with gzip.open(listing_path, 'rt', encoding='utf-8') as stream:
        for line in stream:
            frozen.append(json.loads(line))
    assert len(frozen) == PLAN['total_files']
    retained_receipts = []
    bin_root = None
    for receipt, scope in zip(RECEIPTS, PLAN['targets']):
        assert receipt['files'] == scope['files'] and receipt['bytes'] == scope['bytes']
        assert receipt['whole_tree_sha256_manifest_verified'] is True
        payload = Path(receipt['recycle_payload'])
        metadata = Path(receipt['recycle_metadata'])
        assert payload.is_dir() and metadata.is_file()
        bin_root = payload.parent
        expected_files = [row for row in frozen if row['root'] == receipt['original_path']]
        actual_files = {}
        actual_directories = []
        for path in payload.rglob('*'):
            assert not path.is_symlink() and (not path.stat().st_file_attributes & 1024)
            if path.is_dir():
                actual_directories.append(path.relative_to(payload).as_posix())
            elif path.is_file():
                rel = path.relative_to(payload).as_posix()
                actual_files[rel] = {'bytes': path.stat().st_size, 'sha256': sha(path)}
        expected_map = {row['relative']: {'bytes': row['bytes'], 'sha256': row['sha256']} for row in expected_files}
        assert actual_files == expected_map, receipt['original_path']
        expected_dirs = scope['directory_paths'] or []
        assert sorted(actual_directories) == expected_dirs
        retained_receipts.append({'original_path': receipt['original_path'], 'metadata': str(metadata), 'metadata_sha256': sha(metadata), 'recycle_payload': str(payload), 'files': len(actual_files), 'bytes': sum((item['bytes'] for item in actual_files.values())), 'directories': len(actual_directories), 'native_flags': receipt['native_flags'], 'full_file_manifest_sha256': PLAN['per_file_manifest_sha256'], 'payload_tree_verified': True})
    if RESULT['original_game_exact_path_absent_and_not_restored']:
        assert not Path(PLAN['original_game_path_at_closeout']['path']).exists()
    if RESULT['patched_game_copy_exact_path_absent_and_not_restored']:
        copy_path = next((item for item in PLAN['protected_user_data'] if '[PC-CN]蒼天の彼方' in item))
        assert not Path(copy_path).exists()
    patch_rows = []
    for item in PLAN['accepted_releases']:
        path = Path(item['path'])
        assert path.is_file() and sha(path) == item['sha256']
        with zipfile.ZipFile(path) as archive:
            assert archive.testzip() is None
        patch_rows.append({'path': str(path), 'sha256': item['sha256'], 'bytes': path.stat().st_size})
    donor = Path(_ptp_config.value('input_03effb4691'))
    assert donor.is_file()
    assert sha(donor) == json.loads((CASE / 'acceptance-and-preservation.json').read_text(encoding='utf-8'))['translation_donor']['sha256']
    copied = []
    copy_sources = [(CLOSEOUT / '回收计划.json', CASE / 'closeout' / '回收计划.json'), (listing_path, CASE / 'closeout' / '回收前逐文件清单.jsonl.gz'), (CLOSEOUT / '回收站预检查.json', CASE / 'closeout' / '回收站预检查.json'), (CLOSEOUT / '回收站回执.json', CASE / 'closeout' / '回收站回执.json'), (CLOSEOUT / '回收站操作结果.json', CASE / 'closeout' / '回收站操作结果.json')]
    for source, target in copy_sources:
        source_hash = sha(source)
        if target.exists():
            assert sha(target) == source_hash
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            assert sha(target) == source_hash
        copied.append({'source': str(source), 'archived': str(target), 'bytes': target.stat().st_size, 'sha256': source_hash})
    acceptance_path = CASE / 'acceptance-and-preservation.json'
    acceptance = json.loads(acceptance_path.read_text(encoding='utf-8'))
    acceptance['user_accepted'] = True
    acceptance['accepted_revision'] = '0.3.1 no ruby'
    acceptance['cleanup'] = {'status': 'recycled_and_verified', 'date': datetime.now(LOCAL_TZ).date().isoformat(), 'targets': retained_receipts, 'total_files': 511, 'total_bytes': 529953572, 'permanent_delete_used': False, 'recycle_bin_emptied': False, 'previous_recycle_receipts_preserved': True}
    acceptance['original_game']['exists_at_closeout'] = PLAN['original_game_path_at_closeout']['exists']
    acceptance['historical_patched_copy']['exists_at_closeout'] = False
    acceptance['agent_runtime_tested'] = False
    save(acceptance_path, acceptance)
    manifest_path = CASE / 'archive-manifest.json'
    archive_manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    archive_manifest['cleanup_receipts'] = copied
    archive_manifest['cleanup_totals'] = {'targets': len(retained_receipts), 'files': 511, 'bytes': 529953572, 'method': 'Windows Recycle Bin only', 'permanent_delete_used': False, 'bin_emptied': False, 'runtime_tested': False}
    archive_manifest['acceptance_and_preservation_sha256'] = sha(acceptance_path)
    save(manifest_path, archive_manifest)
    report = f"{_ptp_config.value('text_data_5c3b6d8e18')}{patch_rows[1]['path']}`，SHA-256 `{patch_rows[1]['sha256']}`。\n- v0.3.0历史补丁保留：`{patch_rows[0]['path']}`，SHA-256 `{patch_rows[0]['sha256']}{_ptp_config.value('text_data_1b1446ffd0')}" + '\n'.join((f"- `{row['original_path']}`：{row['files']}个文件、{row['bytes']:,}字节；回收站副本SHA-256逐文件核对通过。" for row in retained_receipts)) + _ptp_config.value('text_data_c671a58b6b')
    report_path = CLOSEOUT / '归档清理完成报告.md'
    report_path.write_text(report, encoding='utf-8')
    status = REPORT / '当前状态.md'
    append = f"{_ptp_config.value('text_data_ef78939082')}{report_path}`。\n"
    with status.open('a', encoding='utf-8') as stream:
        stream.write(append)
    progress = CLOSEOUT / '进度.md'
    with progress.open('a', encoding='utf-8') as stream:
        stream.write('\n- ' + datetime.now(LOCAL_TZ).isoformat(timespec='seconds') + ' 两个临时目录已送回收站并逐文件核验；成品及原始输入保留。验收与收尾报告已归档。\n')
    print(json.dumps({'status': 'complete', 'accepted_v031': patch_rows[1], 'preserved_v030': patch_rows[0], 'recycled_targets': retained_receipts, 'archive_manifest_sha256': sha(manifest_path), 'completion_report': str(report_path)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
