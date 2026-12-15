"""Freeze and independently inventory the two authorized temporary workspaces."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from datetime import datetime, timedelta, timezone
from pathlib import Path
import gzip
import hashlib
import json
import os
import stat
import subprocess
import zipfile
ROOT = Path(_ptp_config.value('input_0defd18b6b')).resolve()
REPORT = Path(__file__).resolve().parent
WORKS = [ROOT / _ptp_config.value('input_ecfe9102e6'), ROOT / _ptp_config.value('input_3f65f65311')]
SKILL = Path(_ptp_config.value('input_925660989d'))
CASE = SKILL / 'project-cases/souten-pc-20261206'
PLAN = REPORT / '回收计划.json'
LISTING = REPORT / '回收前逐文件清单.jsonl.gz'
PATCHES = [(Path(_ptp_config.value('input_f024c60273')), '575194c55cb8b01a86726ec19fc78801399ec12f68a47c625a241ac4051d8558'), (Path(_ptp_config.value('input_bd76d1f2a3')), 'f0d4e61d436112303b20cfea2677867fe78808ba8a100a5edf6e3fefbee254f0')]
ORIGINAL = Path(_ptp_config.value('input_41dd2ce29b'))
DONOR = Path(_ptp_config.value('input_e07d913f2d'))
PATCHED_COPY = Path(_ptp_config.value('input_15a21d5b79'))
LOCAL_TZ = timezone(timedelta(hours=8))

def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()

def progress(message):
    line = '\n- ' + datetime.now(LOCAL_TZ).isoformat(timespec='seconds') + ' 《蒼天の彼方》收尾：' + message + '\n'
    for path in (REPORT / '进度.md', REPORT.parent / '进度.md', Path(_ptp_config.value('input_8a37188ccc'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(line)
    print(message, flush=True)

def main():
    acceptance_path = CASE / 'acceptance-and-preservation.json'
    acceptance = json.loads(acceptance_path.read_text(encoding='utf-8'))
    assert acceptance['user_accepted'] is True and acceptance['agent_runtime_tested'] is False
    assert acceptance['cleanup_targets'] == [str(path) for path in WORKS]
    assert all((path.exists() and path.is_dir() and (path.resolve() == path) for path in WORKS))
    assert all((not path.is_symlink() and (not path.stat().st_file_attributes & 1024) for path in WORKS))
    assert ROOT.resolve() == ROOT and all((path.is_relative_to(ROOT) and path != ROOT for path in WORKS))
    assert not PATCHED_COPY.exists(), 'Do not recreate or restore the accepted game copy during closeout.'
    for archive, expected in PATCHES:
        assert archive.is_file() and sha(archive) == expected
        with zipfile.ZipFile(archive) as opened:
            assert opened.testzip() is None
    assert DONOR.is_file()
    donor_hash = acceptance['translation_donor']['sha256']
    assert donor_hash and sha(DONOR) == donor_hash
    process_query = subprocess.run(['powershell', '-NoProfile', '-Command', "@(Get-Process -Name 'souten','nnnConfig2' -ErrorAction SilentlyContinue).Count"], capture_output=True, text=True, check=True)
    assert process_query.stdout.strip() == '0', 'Game/settings process is still open.'
    protected = [Path(value).resolve() for value in acceptance['protected_paths']]
    protected.extend([archive.resolve() for archive, _ in PATCHES])
    protected.extend([ORIGINAL.resolve(), DONOR.resolve(), ROOT / '提取结果', Path(_ptp_config.value('input_8a37188ccc')).resolve()])
    entries = []
    scopes = []
    target_path_set = {str(path) for path in WORKS}
    assert set(acceptance['cleanup_targets']) == target_path_set
    for target in WORKS:
        for keeper in protected:
            assert not target == keeper and (not target in keeper.parents) and (not keeper in target.parents), (target, keeper)
        files = 0
        total_bytes = 0
        dirs = []
        for current, folder_names, file_names in os.walk(target, followlinks=False):
            directory = Path(current)
            for name in folder_names:
                path = directory / name
                mode = path.lstat().st_mode
                assert not stat.S_ISLNK(mode) and (not path.lstat().st_file_attributes & 1024), path
                dirs.append(path.relative_to(target).as_posix())
            for name in file_names:
                path = directory / name
                meta = path.lstat()
                assert stat.S_ISREG(meta.st_mode) and (not meta.st_file_attributes & 1024), path
                assert meta.st_nlink == 1, (path, meta.st_nlink)
                record = {'root': str(target), 'relative': path.relative_to(target).as_posix(), 'bytes': meta.st_size, 'sha256': sha(path)}
                entries.append(record)
                files += 1
                total_bytes += meta.st_size
        scopes.append({'path': str(target), 'files': files, 'bytes': total_bytes, 'directories': len(dirs), 'directory_paths': sorted(dirs)})
    assert LISTING.exists() is False and PLAN.exists() is False
    with gzip.open(LISTING, 'xb', compresslevel=6) as stream:
        for record in entries:
            stream.write((json.dumps(record, ensure_ascii=False, separators=(',', ':')) + '\n').encode('utf-8'))
    listing_digest = sha(LISTING)
    check = []
    with gzip.open(LISTING, 'rt', encoding='utf-8') as stream:
        for line in stream:
            check.append(json.loads(line))
    assert check == entries
    plan = {'status': 'authorized_inventory_frozen', 'user_accepted_revision': acceptance['accepted_revision'], 'user_authorized_recycle_bin_cleanup': True, 'agent_runtime_tested': False, 'plan_created_at': datetime.now(LOCAL_TZ).isoformat(timespec='seconds'), 'targets': scopes, 'total_files': len(entries), 'total_bytes': sum((row['bytes'] for row in entries)), 'per_file_manifest': str(LISTING), 'per_file_manifest_sha256': listing_digest, 'archive_manifest': str(CASE / 'archive-manifest.json'), 'archive_manifest_sha256': sha(CASE / 'archive-manifest.json'), 'skill_validation': 'quick_validate PASS; annotation removal helper: 7/7 tests pass', 'accepted_releases': [{'path': str(path), 'sha256': expected} for path, expected in PATCHES], 'original_game_path_at_closeout': {'path': str(ORIGINAL), 'exists': ORIGINAL.is_dir(), 'note': 'Exact recorded original path is absent; no search, restore or recreation was attempted.'}, 'protected_user_data': [str(ORIGINAL), str(DONOR), str(ROOT / '提取结果'), str(ROOT / 'resources/fonts'), str(ROOT / _ptp_config.value('input_ca2abae329')), str(Path(_ptp_config.value('input_8a37188ccc'))), str(acceptance['historical_patched_copy']['recorded_path'])], 'patched_copy_is_currently_absent_and_will_not_be_recreated': True, 'method': 'Windows IFileOperation RECYCLEONDELETE only; abort if Recycle Bin is bypassed or validation fails', 'permanent_delete_or_bin_empty': False}
    PLAN.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    closeout = CASE / 'closeout' / '回收计划.json'
    closeout.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    progress(f"归档内容与技能验证通过；已冻结仅含两个临时工作区的回收清单：{len(entries)}个文件，{plan['total_bytes']}字节。")
    print(json.dumps(plan, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
