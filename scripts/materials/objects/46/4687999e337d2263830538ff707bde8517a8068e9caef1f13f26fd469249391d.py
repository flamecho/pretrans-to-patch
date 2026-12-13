"""Deliver v5 first-person display revision, verify ZIP, then update the closed copy."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e88f288efb as _ptp_config
from project_common import *
from build_first_person_fix import BASE, REVISION, FILES, LABELS
from fill_first_person_glyph import STAGE
from verify_first_person_fix import verify
import os
import shutil
import subprocess
import zipfile
GAME_DATA = 'The_Hand_of_the_Crownbearer_Data'
RELEASE = ROOT / 'build/release-20261207-v5'
READBACK = ROOT / 'build/final-zip-readback-20261207-v5'
ARCHIVE = Path(_ptp_config.value('input_a969a18245'))
BACKUP = ROOT / 'build/user-first-person-backup-20261207-v5'

def apply_copy(release):
    process = subprocess.run(['powershell.exe', '-NoProfile', '-Command', "Get-Process -Name 'The_Hand_of_the_Crownbearer' -ErrorAction SilentlyContinue | Select-Object Id,Path | ConvertTo-Json -Compress"], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if process.stdout.strip():
        return {'updated': False, 'reason': 'game_is_running', 'runtime_tested': False}
    previous = load(ANALYSIS / 'user-patched-copy.json')
    game = Path(previous['game_directory'])
    assert game.resolve() == Path(_ptp_config.value('input_c580316b72')).resolve()
    assert not BACKUP.exists()
    data = game / GAME_DATA
    before = {filename: sha(data / filename) for filename in FILES}
    assert all((before[filename] == sha(BASE / filename) for filename in FILES)), 'Expected delivered v4 copy'
    changed = [filename for filename in FILES if sha(STAGE / filename) != before[filename]]
    assert set(changed) == {'sharedassets0.assets', 'resources.assets', 'Managed/Utage.dll', 'Managed/Assembly-CSharp.dll'}
    changed_paths = {data / filename for filename in changed}
    other_files = {str(path): sha(path) for path in game.rglob('*') if path.is_file() and path not in changed_paths}
    saves_root = Path(_ptp_config.value('input_2c1f0ac8ea'))
    saves = {str(path): sha(path) for path in saves_root.rglob('*') if path.is_file()}
    prepared = []
    for filename in changed:
        destination = data / filename
        backup = BACKUP / GAME_DATA / filename
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(destination, backup)
        assert sha(backup) == before[filename]
        temporary = destination.with_name(destination.name + '.first-person-v5.tmp')
        assert not temporary.exists()
        shutil.copy2(READBACK / GAME_DATA / filename, temporary)
        assert sha(temporary) == sha(STAGE / filename)
        prepared.append((temporary, destination))
    for temporary, destination in prepared:
        os.replace(temporary, destination)
    after = {filename: sha(data / filename) for filename in FILES}
    assert all((after[filename] == sha(STAGE / filename) for filename in FILES))
    assert all((sha(path) == digest for path, digest in saves.items()))
    assert all((sha(path) == digest for path, digest in other_files.items()))
    write(REVISION / 'user-patched-copy-before-v5.json', previous)
    report = {'updated': True, 'game_directory': str(game), 'changed_files': changed, 'previous_files_backup': str(BACKUP), 'before': before, 'after': after, 'save_files_untouched': saves, 'other_game_files_unchanged': len(other_files), 'runtime_tested': False}
    previous.update(patch_archive=release['path'], patch_archive_sha256=release['sha256'], repair_revision='v5', repair_report=str(REVISION / 'user-patched-copy-v5.json'), previous_patch_file_backup=str(BACKUP), runtime_tested=False)
    write(ANALYSIS / 'user-patched-copy.json', previous)
    return report

def main():
    validated = load(REVISION / 'candidate-verification.json')
    assert validated['all_checks_passed'] and Path(validated['stage']).resolve() == STAGE.resolve()
    previous = load(ANALYSIS / 'revision-name-separator-20261207/release-artifact.v4.json')
    assert sha(previous['path']) == previous['sha256']
    assert not RELEASE.exists() and (not READBACK.exists()) and (not ARCHIVE.exists())
    shutil.copytree(ROOT / 'build/release-20261207-v4', RELEASE)
    docs = RELEASE / '说明'
    payload = []
    for filename in FILES:
        destination = RELEASE / GAME_DATA / filename
        if sha(destination) != sha(STAGE / filename):
            shutil.copy2(STAGE / filename, destination)
        payload.append({'path': f'{GAME_DATA}/{filename}', 'sha256': sha(destination), 'source_sha256': sha(DATA / filename), 'size': destination.stat().st_size, 'original_size': (DATA / filename).stat().st_size})
    shutil.copy2(REVISION / 'candidate-verification.json', docs / '自称修订验证.json')
    shutil.copy2(REVISION / 'candidate-verification.json', docs / '资源独立验证.json')
    shutil.copy2(REVISION / 'candidate-managed-verification.json', docs / '程序独立验证.json')
    shutil.copy2(REVISION / 'first-person-choices.v13.json', docs / '自称选项与内部值对应.json')
    shutil.copy2(REVISION / 'sparse-glyph-fill.v14.json', docs / '原文标注僕字补齐记录.json')
    report = load(docs / '制作与验证报告.json')
    report.update(revision='20261207_v5', files=payload, first_person_revision=validated, all_three_first_person_displays='我', choice_annotation='Original 僕/私/俺 in fullwidth parentheses', runtime_tested=False)
    write(docs / '制作与验证报告.json', report)
    identity = load(docs / '显示文字与内部键核验.json')
    identity.update(revision='20261207_v5', first_person_internal_values=['僕', '私', '俺'], visible_pronouns=['我', '我', '我'], first_person_verification=validated)
    write(docs / '显示文字与内部键核验.json', identity)
    (docs / '补丁文件校验.txt').write_text('\n'.join((f"{row['sha256']}  {row['path']}" for row in payload)) + '\n', encoding='utf-8-sig')
    readme = (RELEASE / '使用说明.txt').read_text(encoding='utf-8-sig')
    readme = readme.replace(_ptp_config.value('original_text_3c1a6a7512'), _ptp_config.value('replacement_text_48e5b06042'))
    readme = readme.replace(_ptp_config.value('original_text_4e3dc84966'), _ptp_config.value('replacement_text_0f81026da1'), 1)
    addition = _ptp_config.value('text_data_9d9579317d')
    readme = readme.replace('此前v4修订（继续保留）\n', addition + '此前v4修订（继续保留）\n', 1)
    (RELEASE / '使用说明.txt').write_text(readme, encoding='utf-8-sig')
    freeze = {'revision': '20261207_v5', 'runtime_tested': False, 'payload': payload, 'baseline_v4_patch_sha256': previous['sha256'], 'revision_files': {str(path.relative_to(ROOT)): sha(path) for path in (ROOT / 'PatchFirstPerson.cs', ROOT / 'build_first_person_fix.py', ROOT / 'fill_first_person_glyph.py', ROOT / 'verify_first_person_fix.py', ROOT / 'release_first_person_fix.py', REVISION / 'first-person-transform.v13.json', REVISION / 'managed-transform-config.v13.json', REVISION / 'resource-edits.v13.json', REVISION / 'first-person-choices.v13.json', REVISION / 'sparse-glyph-fill.v14.json', REVISION / 'candidate-verification.json', REVISION / 'candidate-managed-verification.json', REVISION / 'candidate-first-person-il.json')}}
    write(REVISION / 'release-freeze.v5.json', freeze)
    write(docs / '构建冻结清单.json', freeze)
    old_manifest = load(RELEASE / 'manifest.json')
    manifest = {**old_manifest, 'revision': 'v5', 'previous_patch_sha256': previous['sha256'], 'supported_originals': payload, 'files': [{'path': path.relative_to(RELEASE).as_posix(), 'sha256': sha(path), 'size': path.stat().st_size} for path in sorted(RELEASE.rglob('*')) if path.is_file() and path != RELEASE / 'manifest.json']}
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
    sentinel = game / 'untouched.txt'
    sentinel.parent.mkdir(parents=True)
    sentinel.write_text('outside overlay whitelist', encoding='utf-8')
    sentinel_hash = sha(sentinel)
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
    assert sha(sentinel) == sentinel_hash
    assert all((sha(ROOT / name) == digest for name, digest in freeze['revision_files'].items()))
    assert sha(previous['path']) == previous['sha256']
    assert sha(ANALYSIS / 'translation.sqlite') == '1336b885819dd21ba220632e56b75b58bedc532f652dcf975bb8491c45c967c2'
    result = {'path': str(ARCHIVE), 'sha256': sha(ARCHIVE), 'size': ARCHIVE.stat().st_size, 'revision': 'v5', 'verification_complete': True, 'runtime_tested': False, 'zip_integrity': integrity, 'runtime_payload': payload, 'choice_rows_updated': 9, 'all_three_body_pronouns': '我', 'raw_pronoun_identities': ['僕', '私', '俺'], 'first_person_labels': LABELS, 'sparse_missing_character_added': '僕', 'all_old_font_pixels_and_metrics_preserved': True, 'final_zip_verification': final_report, 'isolated_overlay_and_restore': 'PASS', 'previous_v4_preserved': True, 'durable_evidence': str(REVISION)}
    write(REVISION / 'release-artifact.v5.json', result)
    write(ARCHIVE.with_name(ARCHIVE.stem + '_验证报告.json'), result)
    ARCHIVE.with_name(ARCHIVE.name + '.sha256.txt').write_text(f"{result['sha256']}  {ARCHIVE.name}\n", encoding='utf-8')
    progress('自称统一v5补丁实际ZIP回读通过', [f"成品：{ARCHIVE}；SHA256：{result['sha256']}。", '9项标注原文，三种正文自称均为我；实际ZIP的资源/指令/字形覆盖、追加矩形外像素、3812个选项上下文和隔离覆盖还原通过。', '检查游戏进程后更新用户副本，旧版、原版与全部存档保留。'])
    copy_report = apply_copy(result)
    write(REVISION / 'user-patched-copy-v5.json', copy_report)
    status = load(ANALYSIS / 'current-status.json')
    status.update(phase='first_person_revision_delivered_waiting_for_user_retest', patch_path=str(ARCHIVE), patch_sha256=result['sha256'], patch_bytes=result['size'], current_release_revision='v5', user_copy_updated=copy_report['updated'], latest_text_revision='All three first-person pronouns display 我; nine choice labels retain original 僕/私/俺 annotations', first_person_revision_report=str(REVISION / 'release-artifact.v5.json'), release_accepted=False, runtime_tested=False)
    write(ANALYSIS / 'current-status.json', status)
    progress('自称统一v5已交付', [f"补丁：{ARCHIVE}；用户测试副本更新：{copy_report['updated']}。", '默认名、姓名中点、选项跳转及原版菜单规则保留；此前各版与修订前文件均有备份，未改写存档，未启动游戏。'])
    print(json.dumps({**{key: result[key] for key in ('path', 'sha256', 'size', 'verification_complete', 'runtime_tested')}, 'copy_update': copy_report}, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
