"""Release v3, validate actual ZIP contents, and apply only when the game is closed."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
from project_common import *
from build_default_name_fix import BASE, STAGE, REGRESSION, FILES
from verify_default_name_cpu import main as verify_name_cpu
import os
import shutil
import subprocess
import zipfile
GAME_DATA = 'The_Hand_of_the_Crownbearer_Data'
RELEASE = ROOT / 'build/release-20261207-v3'
READBACK = ROOT / 'build/final-zip-readback-20261207-v3'
ARCHIVE = Path(_ptp_config.value('input_fbc533ca3b'))
BACKUP = ROOT / 'build/user-default-name-backup-20261207-v3'

def apply_copy(release):
    processes = subprocess.run(['powershell.exe', '-NoProfile', '-Command', "Get-Process -Name 'The_Hand_of_the_Crownbearer' -ErrorAction SilentlyContinue | Select-Object Id,Path | ConvertTo-Json -Compress"], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if processes.stdout.strip():
        return {'updated': False, 'reason': 'game_is_running', 'runtime_tested': False}
    previous_copy = load(ANALYSIS / 'user-patched-copy.json')
    game = Path(previous_copy['game_directory'])
    expected_game = Path(_ptp_config.value('input_884238ef25'))
    assert game.resolve() == expected_game.resolve() and (not BACKUP.exists())
    target_data = game / GAME_DATA
    before = {filename: sha(target_data / filename) for filename in FILES}
    assert all((before[filename] == sha(BASE / filename) for filename in FILES)), 'Expected reported v2 copy'
    executable = game / 'The_Hand_of_the_Crownbearer.exe'
    executable_hash = sha(executable)
    save_dir = Path(_ptp_config.value('input_025c5bd33c'))
    saves = {str(path): sha(path) for path in save_dir.rglob('*') if path.is_file()}
    filename = 'Managed/Assembly-CSharp.dll'
    target, saved = (target_data / filename, BACKUP / GAME_DATA / filename)
    saved.parent.mkdir(parents=True)
    shutil.copy2(target, saved)
    assert sha(saved) == before[filename]
    temporary = target.with_name(target.name + '.default-name-v3.tmp')
    assert not temporary.exists()
    shutil.copy2(READBACK / GAME_DATA / filename, temporary)
    expected = sha(STAGE / filename)
    assert sha(temporary) == expected
    os.replace(temporary, target)
    after = {filename: sha(target_data / filename) for filename in FILES}
    assert {filename for filename in FILES if before[filename] != after[filename]} == {'Managed/Assembly-CSharp.dll'}
    assert all((after[filename] == sha(STAGE / filename) for filename in FILES))
    assert sha(executable) == executable_hash and all((sha(path) == digest for path, digest in saves.items()))
    write(REGRESSION / 'user-patched-copy-before-v3.json', previous_copy)
    report = {'updated': True, 'game_directory': str(game), 'executable': str(executable), 'changed_files': ['Managed/Assembly-CSharp.dll'], 'previous_dll_backup': str(saved), 'before': before, 'after': after, 'save_files_untouched': saves, 'executable_unchanged': True, 'menu_original_behavior_preserved': True, 'runtime_tested': False}
    previous_copy.update(patch_archive=release['path'], patch_archive_sha256=release['sha256'], repair_revision='v3', repair_report=str(REGRESSION / 'user-patched-copy-v3.json'), previous_patch_file_backup=str(BACKUP), runtime_tested=False)
    write(ANALYSIS / 'user-patched-copy.json', previous_copy)
    return report

def main():
    name_report = load(REGRESSION / 'default-name-cpu-verification.v10.json')
    assert name_report['all_checks_passed']
    previous = load(ANALYSIS / 'regression-choice-loading-20261207/release-artifact.v8.json')
    assert sha(previous['path']) == previous['sha256']
    assert not RELEASE.exists() and (not READBACK.exists()) and (not ARCHIVE.exists())
    shutil.copytree(ROOT / 'build/release-20261207-v2', RELEASE)
    docs = RELEASE / '说明'
    payload = []
    for filename in FILES:
        destination = RELEASE / GAME_DATA / filename
        if sha(destination) != sha(STAGE / filename):
            shutil.copy2(STAGE / filename, destination)
        payload.append({'path': f'{GAME_DATA}/{filename}', 'sha256': sha(destination), 'source_sha256': sha(DATA / filename), 'size': destination.stat().st_size, 'original_size': (DATA / filename).stat().st_size})
    shutil.copy2(REGRESSION / 'managed-independent-verification.v10.json', docs / '程序独立验证.json')
    write(docs / '默认名修正与菜单说明.json', name_report)
    production = load(docs / '制作与验证报告.json')
    production.update(revision='20261207_v3', files=payload, default_name_repair=name_report, menu_behavior='Original hide at Op122 / show at Op480 retained; screenshot is Op176', runtime_tested=False)
    write(docs / '制作与验证报告.json', production)
    identity = load(docs / '显示文字与内部键核验.json')
    identity.update(revision='20261207_v3', default_name_repair=name_report, choice_flow_il_unchanged_from_v2=True, menu_methods_unchanged_from_v2=True)
    write(docs / '显示文字与内部键核验.json', identity)
    (docs / '补丁文件校验.txt').write_text('\n'.join((f"{p['sha256']}  {p['path']}" for p in payload)) + '\n', encoding='utf-8-sig')
    readme = (RELEASE / '使用说明.txt').read_text(encoding='utf-8-sig')
    readme = readme.replace(_ptp_config.value('original_text_a18a1d17b3'), _ptp_config.value('replacement_text_445693e875'))
    readme = readme.replace(_ptp_config.value('original_text_9f503bc378'), _ptp_config.value('replacement_text_4a13efb4c0'), 1)
    readme = readme.replace(_ptp_config.value('original_text_27c62a6e2f'), _ptp_config.value('replacement_text_3bc9e4ac6a'))
    addition = _ptp_config.value('text_data_b432bab550')
    readme = readme.replace('此前v2修正（继续保留）\n', addition + '此前v2修正（继续保留）\n', 1)
    (RELEASE / '使用说明.txt').write_text(readme, encoding='utf-8-sig')
    freeze = {'revision': '20261207_v3', 'runtime_tested': False, 'payload': payload, 'baseline_v2_patch_sha256': previous['sha256'], 'repair_files': {str(path.relative_to(ROOT)): sha(path) for path in (ROOT / 'PatchDefaultName.cs', ROOT / 'build_default_name_fix.py', ROOT / 'verify_default_name_cpu.py', REGRESSION / 'VerifyDefaultName.cs', REGRESSION / 'VerifyManagedV10.cs', REGRESSION / 'actual-default-name-il.v10.json', REGRESSION / 'default-name-cpu-verification.v10.json', REGRESSION / 'managed-independent-verification.v10.json')}}
    write(REGRESSION / 'release-freeze.v10.json', freeze)
    write(docs / '构建冻结清单.json', freeze)
    original_manifest = load(RELEASE / 'manifest.json')
    manifest = {**original_manifest, 'revision': 'v3', 'previous_patch_sha256': previous['sha256'], 'supported_originals': payload, 'files': [{'path': path.relative_to(RELEASE).as_posix(), 'sha256': sha(path), 'size': path.stat().st_size} for path in sorted(RELEASE.rglob('*')) if path.is_file() and path != RELEASE / 'manifest.json']}
    write(RELEASE / 'manifest.json', manifest)
    with zipfile.ZipFile(ARCHIVE, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=7) as archive:
        for path in sorted(RELEASE.rglob('*')):
            if path.is_file():
                archive.write(path, path.relative_to(RELEASE).as_posix())
    sys.path.insert(0, str(SKILL / 'scripts'))
    from verify_patch_zip import verify as verify_zip
    integrity = verify_zip(ARCHIVE, 'manifest.json', [])
    with zipfile.ZipFile(ARCHIVE) as archive:
        assert sorted((n for n in archive.namelist() if n.startswith(GAME_DATA + '/'))) == sorted((row['path'] for row in payload))
        archive.extractall(READBACK)
    actual = READBACK / GAME_DATA
    assert all((sha(actual / filename) == sha(STAGE / filename) for filename in FILES))
    helpers = ROOT / 'dependencies/mono-cecil-0.11.6/lib/net40'
    subprocess.run([str(helpers / 'VerifyManagedV10.exe'), str(DATA / 'Managed'), str(actual / 'Managed'), str(REGRESSION / 'final-zip-managed-verification.v10.json'), str(ANALYSIS / 'managed-transform-config.v7.json')], check=True)
    evidence = REGRESSION / 'final-zip-default-name-il.v10.json'
    subprocess.run([str(helpers / 'VerifyDefaultNameV10.exe'), str(BASE / 'Managed/Assembly-CSharp.dll'), str(actual / 'Managed/Assembly-CSharp.dll'), str(actual / 'Managed/Utage.dll'), str(evidence)], check=True)
    final_cpu = verify_name_cpu(actual, evidence, REGRESSION / 'final-zip-default-name-cpu-verification.v10.json')
    v2_evidence = load(ANALYSIS / 'regression-choice-loading-20261207/final-zip-resource-verification.v8.json')
    assert v2_evidence['all_checks_passed']
    assert all((sha(actual / filename) == sha(BASE / filename) for filename in FILES if filename != 'Managed/Assembly-CSharp.dll'))
    simulation, backup = (READBACK / 'manual-simulation/game', READBACK / 'manual-simulation/backup')
    for row in payload:
        destination, saved = (simulation / row['path'], backup / row['path'])
        destination.parent.mkdir(parents=True, exist_ok=True)
        saved.parent.mkdir(parents=True, exist_ok=True)
        original = DATA / Path(row['path']).relative_to(GAME_DATA)
        shutil.copy2(original, destination)
        shutil.copy2(destination, saved)
        shutil.copy2(READBACK / row['path'], destination)
        assert sha(destination) == row['sha256']
        shutil.copy2(saved, destination)
        assert sha(destination) == sha(saved) == row['source_sha256']
    source_manifest = load(ANALYSIS / 'source-manifest.json')
    assert all((sha(ROOT / row['local']) == row['sha256'] for row in source_manifest))
    old_freeze = load(ANALYSIS / 'release-freeze.json')
    assert all((sha(ANALYSIS / name) == digest for name, digest in old_freeze['analysis_sha256'].items()))
    assert all((sha(ROOT / name) == digest for name, digest in freeze['repair_files'].items()))
    assert sha(previous['path']) == previous['sha256']
    result = {'path': str(ARCHIVE), 'sha256': sha(ARCHIVE), 'size': ARCHIVE.stat().st_size, 'revision': 'v3', 'runtime_tested': False, 'verification_complete': True, 'zip_integrity': integrity, 'runtime_payload': payload, 'default_name_cpu_checks': len(final_cpu['cases']), 'only_changed_v2_method': 'inputPanelSet.OnEnable', 'menu_original_behavior_preserved': True, 'choice_flow_il_unchanged_from_v2': True, 'unchanged_resource_validation_reused_by_exact_sha256': True, 'source_manifest_files_unchanged': len(source_manifest), 'isolated_overlay_restore': 'PASS', 'durable_evidence': str(REGRESSION)}
    write(REGRESSION / 'release-artifact.v10.json', result)
    write(ARCHIVE.with_name(ARCHIVE.stem + '_验证报告.json'), result)
    ARCHIVE.with_name(ARCHIVE.name + '.sha256.txt').write_text(f"{result['sha256']}  {ARCHIVE.name}\n", encoding='utf-8')
    copy_report = apply_copy(result)
    write(REGRESSION / 'user-patched-copy-v3.json', copy_report)
    status = load(ANALYSIS / 'current-status.json')
    status.update(phase='default_name_fix_delivered_waiting_for_user_retest', patch_path=str(ARCHIVE), patch_sha256=result['sha256'], patch_bytes=result['size'], current_release_revision='v3', user_copy_updated=copy_report['updated'], menu_behavior='Original hide/restore timing preserved', release_accepted=False, runtime_tested=False, next_steps=['User re-enters the name input screen to check the default name', 'Keep original menu behavior and all prior releases; no cleanup'])
    write(ANALYSIS / 'current-status.json', status)
    progress('默认名修正版v3已交付，菜单保留原版规则', [f"成品：{ARCHIVE}；SHA256：{result['sha256']}。", '实际ZIP的路径/清单/CRC/哈希、DLL元数据与指令栈、默认名与自定义姓名检查均通过。', '仅姓名输入OnEnable变化，其他1133个v2方法保持；字体/正文/排版资源及v2选项跳转修正保持。', f"测试副本更新状态：{copy_report['updated']}；旧DLL另存备份，用户存档保持，不启动游戏。"])
    print(json.dumps({**{key: result[key] for key in ('path', 'sha256', 'size', 'verification_complete', 'runtime_tested')}, 'copy_update': copy_report}, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
