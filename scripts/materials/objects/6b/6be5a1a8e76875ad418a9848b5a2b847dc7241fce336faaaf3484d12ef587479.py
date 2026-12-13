"""Verify final ZIP, parse its actual payload, simulate manual overlay and restore."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project_common import *
from package_release import FILES, GAME_DATA, STAGE
from verify_resources import verify as verify_resources
import shutil
import zipfile
import subprocess

def main():
    artifact = load(ANALYSIS / 'release-artifact.pending-verification.json')
    archive = Path(artifact['path'])
    assert sha(archive) == artifact['sha256']
    sys.path.insert(0, str(SKILL / 'scripts'))
    from verify_patch_zip import verify as zip_verify
    zip_report = zip_verify(archive, 'manifest.json', [])
    write(ANALYSIS / 'final-zip-integrity.json', zip_report)
    scratch = ROOT / 'build/final-zip-readback-20261207'
    assert not scratch.exists()
    scratch.mkdir(parents=True)
    with zipfile.ZipFile(archive) as z:
        manifest = load_manifest = z.read('manifest.json')
        manifest = json.loads(manifest.decode('utf8'))
        runtime = [name for name in z.namelist() if name.startswith(GAME_DATA + '/') and (not name.endswith('/'))]
        assert sorted(runtime) == sorted((f'{GAME_DATA}/{f}' for f in FILES))
        assert not any((name.lower().endswith(('.exe', '.ps1', '.bat', '.cmd', '.py')) for name in z.namelist()))
        z.extractall(scratch)
    actual = scratch / GAME_DATA
    resource_report = verify_resources(actual, ANALYSIS / 'final-zip-resource-verification.json')
    helper = ROOT / 'dependencies/mono-cecil-0.11.6/lib/net40/VerifyManagedV7.exe'
    subprocess.run([str(helper), str(DATA / 'Managed'), str(actual / 'Managed'), str(ANALYSIS / 'final-zip-managed-verification.json'), str(ANALYSIS / 'managed-transform-config.v7.json')], check=True)
    game = scratch / 'manual-simulation/game'
    backup = scratch / 'manual-simulation/backup'
    game.mkdir(parents=True)
    backup.mkdir(parents=True)
    sentinel = game / '原有其他文件_核验用.txt'
    sentinel.write_text('outside the patch whitelist; must remain untouched', encoding='utf8')
    sentinel_hash = sha(sentinel)
    for f in FILES:
        destination = game / GAME_DATA / f
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(DATA / f, destination)
    before = {p.relative_to(game).as_posix(): sha(p) for p in game.rglob('*') if p.is_file()}
    for entry in manifest['supported_originals']:
        destination = game / entry['path']
        assert sha(destination) == entry['source_sha256']
        save = backup / entry['path']
        save.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(destination, save)
    for entry in manifest['supported_originals']:
        destination = game / entry['path']
        shutil.copy2(scratch / entry['path'], destination)
        assert sha(destination) == entry['sha256']
    assert sha(sentinel) == sentinel_hash
    after_patch = {p.relative_to(game).as_posix(): sha(p) for p in game.rglob('*') if p.is_file()}
    assert set(before) == set(after_patch)
    assert {name for name in before if before[name] != after_patch[name]} == set(manifest['runtime_payload'])
    for entry in manifest['supported_originals']:
        shutil.copy2(backup / entry['path'], game / entry['path'])
        assert sha(game / entry['path']) == entry['source_sha256']
        assert sha(backup / entry['path']) == entry['source_sha256']
    restored = {p.relative_to(game).as_posix(): sha(p) for p in game.rglob('*') if p.is_file()}
    assert restored == before
    freeze = load(ANALYSIS / 'release-freeze.json')
    assert all((sha(ANALYSIS / name) == digest for name, digest in freeze['analysis_sha256'].items()))
    originals = load(ANALYSIS / 'source-manifest.json')
    assert all((sha(ROOT / r['local']) == r['sha256'] for r in originals))
    assert sha(ANALYSIS / 'translation.sqlite') == '1336b885819dd21ba220632e56b75b58bedc532f652dcf975bb8491c45c967c2'
    assert sha(archive) == artifact['sha256']
    report = {**artifact, 'verification_complete': True, 'zip_integrity': zip_report, 'exact_runtime_payload_files': manifest['runtime_payload'], 'final_resources_reparsed': True, 'final_managed_metadata_and_stack_verified': True, 'manual_backup_overlay_restore_simulation': 'PASS; all five originals exactly restored; backup retained; outside file unchanged', 'frozen_analysis_unchanged': True, 'source_manifest_files_unchanged': len(originals), 'translation_sqlite_unchanged': True, 'runtime_tested': False, 'resource_report': str(ANALYSIS / 'final-zip-resource-verification.json'), 'managed_report': str(ANALYSIS / 'final-zip-managed-verification.json'), 'limits': ['No game launch or GPU test', 'Provided database is unproofread machine translation; not full independent proofreading', 'Image lettering excluded']}
    write(ANALYSIS / 'release-artifact.json', report)
    output_report = archive.with_name(archive.stem + '_验证报告.json')
    assert not output_report.exists()
    write(output_report, report)
    checksum = archive.with_name(archive.name + '.sha256.txt')
    assert not checksum.exists()
    checksum.write_text(f"{artifact['sha256']}  {archive.name}\n", encoding='utf8')
    status = load(ANALYSIS / 'current-status.json')
    status.update(phase='delivered_waiting_for_user_runtime_acceptance', patch_built=True, patch_path=str(archive), patch_sha256=artifact['sha256'], patch_bytes=artifact['size'], current_translation_required_non_whitespace_characters=resource_report['font_coverage'][0]['required'], current_translation_font_missing=0, full_game_coverage_final=True, runtime_tested=False, translation_context_review_complete=False, next_steps=['User installs backed-up exact-version manual overlay and checks game behavior', 'Address user feedback if any; cleanup only after acceptance and explicit request'])
    write(ANALYSIS / 'current-status.json', status)
    progress('PC简体中文补丁已交付，等待用户运行验收', [f'成品：{archive}', f"大小：{artifact['size']}字节；SHA256：{artifact['sha256']}", '实际ZIP的CRC、路径、清单与全部文件哈希通过；包内三份资源再次独立解析，两份DLL再次通过元数据与指令栈检查。', '隔离目录手工备份→覆盖→还原模拟通过，五份原文件哈希完全恢复，备份保留且其他文件未变化。', f'{len(originals)}份源文件与SQLite哈希保持；未启动游戏，runtime_tested:false。', '保留已批准字体方案、原游戏与译库、全部候选和审计资料；未经最终验收不清理。'])
    print(json.dumps({'artifact': str(archive), 'bytes': artifact['size'], 'sha256': artifact['sha256'], 'verification_complete': True, 'runtime_tested': False}, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
