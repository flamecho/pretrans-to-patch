"""Apply verified v2 to the user's already requested separate Chinese copy."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e88f288efb as _ptp_config
from project_common import *
from build_choice_flow_fix import BASE, REGRESSION, FILES
from release_choice_flow_fix import READBACK, GAME_DATA
import os
import shutil
import subprocess
GAME = Path(_ptp_config.value('input_35a14f2240'))
BACKUP = ROOT / 'build/user-choice-fix-backup-20261207-v2'

def main():
    release = load(REGRESSION / 'release-artifact.v8.json')
    assert release['verification_complete']
    assert sha(release['path']) == release['sha256']
    original_copy = load(ANALYSIS / 'user-patched-copy.json')
    assert GAME.resolve() == Path(original_copy['game_directory']).resolve()
    assert not BACKUP.exists(), 'Preserve existing backup'
    processes = subprocess.run(['powershell.exe', '-NoProfile', '-Command', "Get-Process -Name 'The_Hand_of_the_Crownbearer' -ErrorAction SilentlyContinue | Select-Object Id,Path | ConvertTo-Json -Compress"], capture_output=True, text=True, encoding='utf-8', errors='replace')
    assert not processes.stdout.strip(), 'Game is running; close it before applying this repair'
    target_data = GAME / GAME_DATA
    before = {filename: sha(target_data / filename) for filename in FILES}
    assert all((before[filename] == sha(BASE / filename) for filename in FILES)), 'Current copy differs from frozen reported v7'
    executable = GAME / 'The_Hand_of_the_Crownbearer.exe'
    executable_before = sha(executable)
    save_dir = Path(_ptp_config.value('input_69bd675701'))
    save_hashes = {str(p): sha(p) for p in save_dir.rglob('*') if p.is_file()}
    write(REGRESSION / 'user-patched-copy-before-v2.json', original_copy)
    changed = [filename for filename in FILES if before[filename] != sha(READBACK / GAME_DATA / filename)]
    assert changed == ['Managed/Assembly-CSharp.dll']
    path = changed[0]
    destination = target_data / path
    saved = BACKUP / GAME_DATA / path
    saved.parent.mkdir(parents=True)
    shutil.copy2(destination, saved)
    assert sha(saved) == before[path]
    temporary = destination.with_name(destination.name + '.choice-fix-v2.tmp')
    assert not temporary.exists()
    shutil.copy2(READBACK / GAME_DATA / path, temporary)
    expected = next((row['sha256'] for row in release['runtime_payload'] if row['path'] == f'{GAME_DATA}/{path}'))
    assert sha(temporary) == expected
    os.replace(temporary, destination)
    after = {filename: sha(target_data / filename) for filename in FILES}
    assert {filename for filename in FILES if before[filename] != after[filename]} == set(changed)
    assert all((after[Path(row['path']).relative_to(GAME_DATA).as_posix()] == row['sha256'] for row in release['runtime_payload']))
    assert sha(executable) == executable_before
    assert all((sha(p) == digest for p, digest in save_hashes.items()))
    result = {'game_directory': str(GAME), 'executable': str(executable), 'patch_path': release['path'], 'patch_sha256': release['sha256'], 'changed_files': changed, 'previous_files_backup': str(BACKUP), 'original_vanilla_backup': original_copy['original_file_backup'], 'before': before, 'after': after, 'executable_unchanged': True, 'save_files_untouched': save_hashes, 'game_process_was_closed': True, 'runtime_tested': False, 'user_retest_required': True}
    write(REGRESSION / 'user-patched-copy-v2.json', result)
    original_copy.update(patch_archive=release['path'], patch_archive_sha256=release['sha256'], repair_revision='v2', repair_report=str(REGRESSION / 'user-patched-copy-v2.json'), previous_patch_file_backup=str(BACKUP), runtime_tested=False)
    write(ANALYSIS / 'user-patched-copy.json', original_copy)
    status = load(ANALYSIS / 'current-status.json')
    status.update(phase='choice_transition_fix_delivered_waiting_for_user_runtime_retest', user_copy_updated=True, user_copy_directory=str(GAME), current_release_revision='v2', runtime_tested=False, release_accepted=False, next_steps=['User launches the patched copy and retries the reported choice from before that menu was generated', 'Keep all earlier releases, source inputs and backups; no cleanup before user acceptance'])
    write(ANALYSIS / 'current-status.json', status)
    progress('选项跳转修正版已交付并更新独立汉化副本', [f"成品：{release['path']}；SHA256：{release['sha256']}。", f'测试副本：{GAME}；游戏进程关闭后，仅更新Managed/Assembly-CSharp.dll，其余四个补丁文件与游戏主程序未变。', f'旧DLL另存：{saved}；原版五文件备份、旧补丁ZIP与所有源文件均保留。', f'{len(save_hashes)}个用户存档/系统数据文件哈希保持，没有改写存档或启动游戏。', '修正目标已通过实际ZIP、资源回读、原版/故障版/修正版IL片段CPU验证，runtime_tested:false；等待用户从选项生成前重新进入复测。'])
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
