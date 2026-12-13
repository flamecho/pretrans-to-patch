"""Preserve extant accepted bytes; never reconstruct missing delivery ZIPs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import hashlib
import json
from pathlib import Path
import shutil
import sys
from closeout_support import CLOSEOUT, REPORT, WORK, save, stage

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def copy_checked(source, target):
    assert source.is_file() and (not source.is_symlink()) and (not target.exists())
    target.parent.mkdir(parents=True, exist_ok=True)
    expected = sha(source)
    shutil.copy2(source, target)
    assert sha(target) == expected
    return {'path': str(target), 'size': target.stat().st_size, 'sha256': expected}

def main():
    stage('已确认旧AAA路径的新ZIP与输入ISO当前缺失；将现存同散列成品文件原样保留到平台目录，并保留一份内部文件完全一致的未汉化输入副本，不恢复缺失ZIP。')
    destination = Path(_ptp_config.value('input_cd6024e621'))
    assert not destination.exists()
    destination.mkdir()
    sys.path.insert(0, str(WORK))
    from verify_compat import assert_inventory
    summary = json.loads((REPORT / '最终交付汇总.json').read_text('utf-8'))
    protected, titles = ([], {})
    for key, name in (('chronostasia', 'クロノスタシア'), ('miyako', '雅恋_あわゆきのうたげ')):
        baseline = json.loads((REPORT / f'{key}_基线与载荷.json').read_text('utf-8'))
        delivery = summary['releases'][key]
        original_zip = Path(delivery['path'])
        source_iso = Path(baseline['source'])
        assert not original_zip.exists() and (not source_iso.exists()), 'Reconcile newly reappearing input/delivery paths'
        release_source = WORK / key / 'release'
        files = []
        for relative, expected in delivery['members'].items():
            source = release_source / relative
            assert source.stat().st_size == expected['size'] and sha(source) == expected['sha256']
            item = copy_checked(source, destination / name / relative)
            files.append(item)
            protected.append(item)
        accepted_exe = next((item for item in files if item['path'].lower().endswith('.exe')))
        assert accepted_exe['sha256'] == delivery['sealed_exe_sha256']
        layouts = json.loads((REPORT / f'{key}_测试输入.json').read_text('utf-8'))
        representative = next((row for row in layouts if row['label'] == 'metadata_tail'))
        source = Path(representative['path'])
        assert sha(source) == representative['sha256']
        assert_inventory(source, baseline['original_files'])
        retained_iso = copy_checked(source, CLOSEOUT / '保留的同内容未汉化输入' / (key + '_metadata_tail.iso'))
        protected.append(retained_iso)
        old_zip = Path(baseline['old_zip'])
        assert sha(old_zip) == baseline['old_zip_sha256']
        protected.append({'path': str(old_zip), 'size': old_zip.stat().st_size, 'sha256': sha(old_zip)})
        titles[key] = {'user_accepted': True, 'accepted_date': '2026-12-07', 'runtime_tested': False, 'accepted_files_directory': str(destination / name), 'accepted_exe': accepted_exe, 'old_zip_expected_path': str(original_zip), 'old_zip_expected_sha256': delivery['sha256'], 'old_zip_path_currently_missing': True, 'missing_zip_reconstructed': False, 'original_iso_expected_path': str(source_iso), 'original_iso_expected_sha256': baseline['source_iso_sha256_audit_only'], 'original_iso_path_currently_missing': True, 'retained_same_internal_file_content_source': retained_iso, 'retained_source_is_byte_identical_to_historical_whole_iso': False, 'retained_source_all_internal_file_sizes_sha256_match_original': True, 'accepted_exe_and_release_files_unchanged': True}
    for source in (Path(_ptp_config.value('input_e42b9a8885')), Path(_ptp_config.value('input_b0fb1f45f1')), Path(_ptp_config.value('input_f021e81984'))):
        assert source.is_file()
        protected.append({'path': str(source), 'size': source.stat().st_size, 'sha256': sha(source)})
    save(CLOSEOUT / '成品与输入保留记录.json', {'status': 'PRESERVED_EXISTING_ACCEPTED_BYTES', 'titles': titles, 'missing_historical_paths_not_restored': True, 'no_native_resource_reversion_or_rebuild': True})
    save(CLOSEOUT / 'protected-files.json', {'files': protected})
    (CLOSEOUT / '输入与成品位置说明.md').write_text(f"{_ptp_config.value('text_data_6578bd9ffe')}{destination}{_ptp_config.value('text_data_208082b6cb')}", 'utf-8')
    stage('两作同校验值的已验收EXE及全部配套文件已保留到PSP平台目录；两份内部内容一致的未汉化输入已保留到私人报告，未重建旧ZIP或还原汉化内容。')
    print(json.dumps({key: value['accepted_files_directory'] for key, value in titles.items()}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
