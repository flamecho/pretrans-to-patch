"""Versioned v4 text-only separator revision and exact local-copy update."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
from project_common import *
from build_name_separator_fix import BASE, STAGE, REVISION, FILES
from verify_name_separator_fix import verify
import os
import shutil
import subprocess
import zipfile
GAME_DATA = 'The_Hand_of_the_Crownbearer_Data'
RELEASE = ROOT / 'build/release-20261207-v4'
READBACK = ROOT / 'build/final-zip-readback-20261207-v4'
ARCHIVE = Path(_ptp_config.value('input_e3184fd5ef'))
BACKUP = ROOT / 'build/user-name-separator-backup-20261207-v4'

def apply_copy(release):
    processes = subprocess.run(['powershell.exe', '-NoProfile', '-Command', "Get-Process -Name 'The_Hand_of_the_Crownbearer' -ErrorAction SilentlyContinue | Select-Object Id,Path | ConvertTo-Json -Compress"], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if processes.stdout.strip():
        return {'updated': False, 'reason': 'game_is_running', 'runtime_tested': False}
    previous = load(ANALYSIS / 'user-patched-copy.json')
    game = Path(previous['game_directory'])
    assert game.resolve() == Path(_ptp_config.value('input_53f0e82ff5')).resolve()
    assert not BACKUP.exists()
    target_data = game / GAME_DATA
    before = {filename: sha(target_data / filename) for filename in FILES}
    assert all((before[filename] == sha(BASE / filename) for filename in FILES)), 'Expected delivered v3 copy'
    changed = [filename for filename in FILES if before[filename] != sha(STAGE / filename)]
    assert changed == ['sharedassets0.assets', 'level0', 'Managed/Utage.dll']
    save_dir = Path(_ptp_config.value('input_822a7d11bc'))
    saves = {str(path): sha(path) for path in save_dir.rglob('*') if path.is_file()}
    other_hashes = {str(path): sha(path) for path in game.rglob('*') if path.is_file() and path not in {target_data / filename for filename in changed}}
    pending = []
    for filename in changed:
        target, saved = (target_data / filename, BACKUP / GAME_DATA / filename)
        saved.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, saved)
        assert sha(saved) == before[filename]
        temporary = target.with_name(target.name + '.name-separator-v4.tmp')
        assert not temporary.exists()
        shutil.copy2(READBACK / GAME_DATA / filename, temporary)
        assert sha(temporary) == sha(STAGE / filename)
        pending.append((temporary, target))
    for temporary, target in pending:
        os.replace(temporary, target)
    after = {filename: sha(target_data / filename) for filename in FILES}
    assert all((after[filename] == sha(STAGE / filename) for filename in FILES))
    assert all((sha(path) == digest for path, digest in saves.items()))
    assert all((sha(path) == digest for path, digest in other_hashes.items()))
    write(REVISION / 'user-patched-copy-before-v4.json', previous)
    report = {'updated': True, 'game_directory': str(game), 'changed_files': changed, 'before': before, 'after': after, 'previous_files_backup': str(BACKUP), 'save_files_untouched': saves, 'other_game_files_unchanged': len(other_hashes), 'runtime_tested': False}
    previous.update(patch_archive=release['path'], patch_archive_sha256=release['sha256'], repair_revision='v4', repair_report=str(REVISION / 'user-patched-copy-v4.json'), previous_patch_file_backup=str(BACKUP), runtime_tested=False)
    write(ANALYSIS / 'user-patched-copy.json', previous)
    return report

def main():
    validated = load(REVISION / 'candidate-verification.json')
    assert validated['all_checks_passed']
    previous = load(ANALYSIS / 'regression-name-menu-20261207/release-artifact.v10.json')
    assert sha(previous['path']) == previous['sha256']
    assert not RELEASE.exists() and (not READBACK.exists()) and (not ARCHIVE.exists())
    shutil.copytree(ROOT / 'build/release-20261207-v3', RELEASE)
    docs = RELEASE / '说明'
    payload = []
    for filename in FILES:
        target = RELEASE / GAME_DATA / filename
        if sha(target) != sha(STAGE / filename):
            shutil.copy2(STAGE / filename, target)
        payload.append({'path': f'{GAME_DATA}/{filename}', 'source_sha256': sha(DATA / filename), 'sha256': sha(target), 'size': target.stat().st_size, 'original_size': (DATA / filename).stat().st_size})
    shutil.copy2(REVISION / 'candidate-verification.json', docs / '姓名连接符修订验证.json')
    shutil.copy2(REVISION / 'candidate-verification.json', docs / '资源独立验证.json')
    shutil.copy2(REVISION / 'candidate-managed-verification.json', docs / '程序独立验证.json')
    shutil.copy2(REVISION / 'candidate-alias-il-verification.json', docs / '姓名显示映射核验.json')
    edits = load(REVISION / 'resource-edits.v11.json')
    write(docs / '姓名连接符修改记录.json', [{key: value for key, value in row.items() if key != 'nodes'} for row in edits])
    report = load(docs / '制作与验证报告.json')
    report.update(revision='20261207_v4', files=payload, name_separator_revision=validated, previous_v3_preserved=True, runtime_tested=False)
    write(docs / '制作与验证报告.json', report)
    identity = load(docs / '显示文字与内部键核验.json')
    identity.update(revision='20261207_v4', name_separator_revision=validated, raw_localization_keys_and_branch_values_preserved=True)
    write(docs / '显示文字与内部键核验.json', identity)
    (docs / '补丁文件校验.txt').write_text('\n'.join((f"{row['sha256']}  {row['path']}" for row in payload)) + '\n', encoding='utf-8-sig')
    readme = (RELEASE / '使用说明.txt').read_text(encoding='utf-8-sig')
    readme = readme.replace(_ptp_config.value('original_text_69f0684122'), _ptp_config.value('replacement_text_e419453016'))
    readme = readme.replace(_ptp_config.value('original_text_cb834629a0'), _ptp_config.value('replacement_text_b278b93ab8'), 1)
    addition = _ptp_config.value('text_data_fb4647a28b')
    readme = readme.replace('此前v3修正（继续保留）\n', addition + '此前v3修正（继续保留）\n', 1)
    (RELEASE / '使用说明.txt').write_text(readme, encoding='utf-8-sig')
    freeze = {'revision': '20261207_v4', 'runtime_tested': False, 'payload': payload, 'baseline_v3_patch_sha256': previous['sha256'], 'revision_files': {str(path.relative_to(ROOT)): sha(path) for path in (ROOT / 'PatchNameSeparator.cs', ROOT / 'build_name_separator_fix.py', ROOT / 'verify_name_separator_fix.py', ROOT / 'release_name_separator_fix.py', REVISION / 'resource-edits.v11.json', REVISION / 'managed-transform-config.v11.json', REVISION / 'candidate-verification.json', REVISION / 'candidate-alias-il-verification.json', REVISION / 'story-cells.layout.json', REVISION / 'supplementary-cells.prepared.json', REVISION / 'ui-cells.prepared.json')}}
    write(REVISION / 'release-freeze.v4.json', freeze)
    write(docs / '构建冻结清单.json', freeze)
    old_manifest = load(RELEASE / 'manifest.json')
    manifest = {**old_manifest, 'revision': 'v4', 'previous_patch_sha256': previous['sha256'], 'supported_originals': payload, 'files': [{'path': path.relative_to(RELEASE).as_posix(), 'sha256': sha(path), 'size': path.stat().st_size} for path in sorted(RELEASE.rglob('*')) if path.is_file() and path != RELEASE / 'manifest.json']}
    write(RELEASE / 'manifest.json', manifest)
    with zipfile.ZipFile(ARCHIVE, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=7) as archive:
        for path in sorted(RELEASE.rglob('*')):
            if path.is_file():
                archive.write(path, path.relative_to(RELEASE).as_posix())
    sys.path.insert(0, str(SKILL / 'scripts'))
    from verify_patch_zip import verify as verify_zip
    integrity = verify_zip(ARCHIVE, 'manifest.json', [])
    with zipfile.ZipFile(ARCHIVE) as archive:
        names = archive.namelist()
        assert sorted((name for name in names if name.startswith(GAME_DATA + '/'))) == sorted((row['path'] for row in payload))
        assert not any((name.lower().endswith(('.exe', '.py', '.cmd', '.bat', '.ps1')) for name in names))
        archive.extractall(READBACK)
    actual = READBACK / GAME_DATA
    assert all((sha(actual / filename) == sha(STAGE / filename) for filename in FILES))
    final_report = verify(actual, 'final-zip')
    game, backup = (READBACK / 'manual-simulation/game', READBACK / 'manual-simulation/backup')
    for row in payload:
        destination, saved = (game / row['path'], backup / row['path'])
        destination.parent.mkdir(parents=True, exist_ok=True)
        saved.parent.mkdir(parents=True, exist_ok=True)
        original = DATA / Path(row['path']).relative_to(GAME_DATA)
        shutil.copy2(original, destination)
        shutil.copy2(destination, saved)
        assert sha(saved) == row['source_sha256']
        shutil.copy2(READBACK / row['path'], destination)
        assert sha(destination) == row['sha256']
        shutil.copy2(saved, destination)
        assert sha(destination) == sha(saved) == row['source_sha256']
    assert all((sha(ROOT / name) == digest for name, digest in freeze['revision_files'].items()))
    assert sha(previous['path']) == previous['sha256']
    result = {'path': str(ARCHIVE), 'sha256': sha(ARCHIVE), 'size': ARCHIVE.stat().st_size, 'revision': 'v4', 'verification_complete': True, 'runtime_tested': False, 'zip_integrity': integrity, 'runtime_payload': payload, 'display_rows_changed': 75, 'logical_name_separators_replaced': 103, 'glyphs_present_in_all_five_fonts': True, 'source_keys_controls_branches_and_line_breaks_preserved': True, 'final_zip_resource_and_managed_verification': final_report, 'isolated_overlay_and_restore': 'PASS', 'previous_v3_release_preserved': True, 'durable_evidence': str(REVISION)}
    write(REVISION / 'release-artifact.v4.json', result)
    write(ARCHIVE.with_name(ARCHIVE.stem + '_验证报告.json'), result)
    ARCHIVE.with_name(ARCHIVE.name + '.sha256.txt').write_text(f"{result['sha256']}  {ARCHIVE.name}\n", encoding='utf-8')
    progress('姓名连接符v4补丁封包与独立回读通过', [f"成品：{ARCHIVE}；SHA256：{result['sha256']}。", '75条相关译文的103个姓名全角等号已替换为·；实际ZIP回读的非目标对象、控制码、内部键、换行和字体保持。', '12个显示映射值按键值对仅修改值，其余Utage方法与Assembly-CSharp全文件保持v3；隔离覆盖还原通过。', '继续核对游戏进程并更新测试副本，旧版成品与用户存档保留。'])
    copy_report = apply_copy(result)
    write(REVISION / 'user-patched-copy-v4.json', copy_report)
    status = load(ANALYSIS / 'current-status.json')
    status.update(phase='name_separator_revision_delivered_waiting_for_user_retest', patch_path=str(ARCHIVE), patch_sha256=result['sha256'], patch_bytes=result['size'], current_release_revision='v4', user_copy_updated=copy_report['updated'], latest_text_revision='103 fullwidth name equals replaced by user-specified U+00B7 in 75 display rows', name_separator_revision_report=str(REVISION / 'release-artifact.v4.json'), release_accepted=False, runtime_tested=False)
    write(ANALYSIS / 'current-status.json', status)
    progress('姓名连接符v4已交付', [f"补丁：{ARCHIVE}；测试副本更新：{copy_report['updated']}。", '保留v3及更早版本、原版、译库与修订前文件备份；未改写存档，未启动游戏。'])
    print(json.dumps({**{key: result[key] for key in ('path', 'sha256', 'size', 'verification_complete', 'runtime_tested')}, 'copy_update': copy_report}, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
