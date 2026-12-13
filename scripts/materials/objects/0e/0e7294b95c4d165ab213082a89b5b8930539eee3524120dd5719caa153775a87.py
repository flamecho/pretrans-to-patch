"""Exercise the documented four-file manual overlay and restore in isolation."""
from job import *
import shutil
import zipfile

def main():
    proof = json.loads((TASK / 'final_zip_verification.json').read_text('utf-8'))
    assert proof['status'] == 'PASS' and proof['archive_sha256'] == sha(OUT.read_bytes())
    fixture = TASK / 'manual_overlay_check'
    assert fixture.resolve().is_relative_to(TASK.resolve()) and (not fixture.exists())
    fixture.mkdir()
    current, backups, revised = (fixture / name for name in ('installed', 'prior_backup', 'new_payload_retained'))
    for folder in (current, backups, revised):
        folder.mkdir()
    with zipfile.ZipFile(BASELINE) as baseline, zipfile.ZipFile(OUT) as candidate:
        before = json.loads(baseline.read('PATCH_MANIFEST.json'))['payloads']
        after = json.loads(candidate.read('PATCH_MANIFEST.json'))['payloads']
        assert {row['path'] for row in before} == {row['path'] for row in after}
        for row in before:
            path = current / row['path']
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(baseline.read(row['path']))
            assert sha(path.read_bytes()) == row['sha256']
        for row in after:
            path = current / row['path']
            backup = backups / row['path']
            assert path.resolve().is_relative_to(fixture.resolve()) and backup.resolve().is_relative_to(fixture.resolve())
            backup.parent.mkdir(parents=True, exist_ok=True)
            path.rename(backup)
            path.write_bytes(candidate.read(row['path']))
            assert sha(path.read_bytes()) == row['sha256']
        for row in before:
            path = current / row['path']
            retained = revised / row['path']
            backup = backups / row['path']
            assert all((p.resolve().is_relative_to(fixture.resolve()) for p in (path, retained, backup)))
            retained.parent.mkdir(parents=True, exist_ok=True)
            path.rename(retained)
            backup.rename(path)
            assert sha(path.read_bytes()) == row['sha256']
        for row in after:
            assert sha((revised / row['path']).read_bytes()) == row['sha256']
    result = {'status': 'PASS', 'fixture': str(fixture), 'runtime_files': 4, 'manual_overlay_hashes_checked': True, 'manual_restore_baseline_hashes_checked': True, 'all_baseline_and_candidate_fixture_bytes_retained': True, 'live_game_modified': False, 'archive_sha256': proof['archive_sha256'], 'runtime_tested': False}
    save('manual_overlay_verification.json', result)
    dump('隔离手动覆盖恢复核验.json', result, REPORT_DIR)
    record('在隔离副本中完成四文件手动覆盖与恢复测试：新版及旧版哈希均匹配，所有测试副本保留，未修改实际游戏目录。')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
