"""Versioned manual overlay and independent ZIP/IL/resource readback."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
from project_common import *
from build_choice_flow_fix import BASE, STAGE, REGRESSION, FILES
from verify_resources import verify as verify_resources
from verify_choice_cpu import main as verify_choice_cpu
import shutil
import subprocess
import zipfile
GAME_DATA = 'The_Hand_of_the_Crownbearer_Data'
RELEASE = ROOT / 'build/release-20261207-v2'
READBACK = ROOT / 'build/final-zip-readback-20261207-v2'
OUTPUT = Path(_ptp_config.value('input_ed012ed7ae'))
ARCHIVE = OUTPUT / '冠を持つ神の手 Unity版_简体中文补丁_20261207_v2.zip'

def main():
    resource = load(REGRESSION / 'resource-independent-verification.v8.json')
    cpu = load(REGRESSION / 'choice-cpu-verification.v8.json')
    assert resource['all_checks_passed'] and cpu['all_checks_passed']
    assert not RELEASE.exists() and (not READBACK.exists()) and (not ARCHIVE.exists())
    previous = load(ANALYSIS / 'release-artifact.json')
    previous_archive = Path(previous['path'])
    assert sha(previous_archive) == previous['sha256']
    old_freeze = load(ANALYSIS / 'release-freeze.json')
    assert all((sha(ANALYSIS / name) == digest for name, digest in old_freeze['analysis_sha256'].items()))
    RELEASE.mkdir(parents=True)
    docs = RELEASE / '说明'
    shutil.copytree(ROOT / 'build/release-20261207/说明', docs)
    payload = []
    for filename in FILES:
        target = RELEASE / GAME_DATA / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(STAGE / filename, target)
        payload.append({'path': f'{GAME_DATA}/{filename}', 'source_sha256': sha(DATA / filename), 'sha256': sha(target), 'size': target.stat().st_size, 'original_size': (DATA / filename).stat().st_size})
    assert sum((sha(STAGE / filename) != sha(BASE / filename) for filename in FILES)) == 1
    shutil.copy2(REGRESSION / 'managed-independent-verification.v8.json', docs / '程序独立验证.json')
    shutil.copy2(REGRESSION / 'resource-independent-verification.v8.json', docs / '资源独立验证.json')
    summary = {key: value for key, value in cpu.items() if key != 'results'}
    summary.update(revision='20261207_v2', previous_release_sha256=previous['sha256'], root_cause='EXSelect uses displayed text as a default jump-label suffix and as an assignment fallback; translated labels changed internal values', repair='Recover original fallback strings by stable SelectTbl row identity, and exact original character names for dynamic choices; preserve visible Chinese and explicit fields', extra_log_issue='Relationship map Boolean.Parse exception observed in an unchanged native method; not diagnosed as a translation regression and not changed by this focused repair')
    write(docs / '选项跳转修复与CPU验证.json', summary)
    identity_review = load(docs / '显示文字与内部键核验.json')
    write(docs / '显示文字与内部键核验_旧静态记录.json', identity_review)
    write(docs / '显示文字与内部键核验.json', {'historical_record': '显示文字与内部键核验_旧静态记录.json', 'historical_runtime_acceptance_invalidated': True, 'runtime_tested': False, 'revision': '20261207_v2', 'choice_flow': summary, 'frozen_text_fonts_and_layout_resource_hashes': {filename: sha(STAGE / filename) for filename in FILES if filename != 'Managed/Assembly-CSharp.dll'}})
    report = load(docs / '制作与验证报告.json')
    report.update(revision='20261207_v2', files=payload, choice_transition_repair=summary, previous_release_status='User reported choice-transition failure; superseded by this revision', runtime_tested=False)
    report['limitations'].append('An unchanged native relationship-map Boolean.Parse exception was also found in the log; separate from the repaired choice targets, retained for user runtime review')
    write(docs / '制作与验证报告.json', report)
    (docs / '补丁文件校验.txt').write_text('\n'.join((f"{row['sha256']}  {row['path']}" for row in payload)) + '\n', encoding='utf-8-sig')
    freeze = {'revision': '20261207_v2', 'runtime_tested': False, 'payload': payload, 'baseline_release_freeze_sha256': sha(ANALYSIS / 'release-freeze.json'), 'repair_files': {str(path.relative_to(ROOT)): sha(path) for path in [ROOT / 'PatchChoiceFlow.cs', ROOT / 'VerifyChoiceFlow.cs', ROOT / 'verify_choice_cpu.py', ROOT / 'build_choice_flow_fix.py', ROOT / 'prepare_choice_verification.py', REGRESSION / 'choice-transform-config.v8.json', REGRESSION / 'actual-choice-il.v8.json', REGRESSION / 'choice-cpu-verification.v8.json', REGRESSION / 'managed-independent-verification.v8.json', REGRESSION / 'resource-independent-verification.v8.json']}}
    write(REGRESSION / 'release-freeze.v8.json', freeze)
    write(docs / '构建冻结清单.json', freeze)
    readme = (ROOT / 'build/release-20261207/使用说明.txt').read_text(encoding='utf-8-sig')
    readme = readme.replace(_ptp_config.value('original_text_9013cc482c'), _ptp_config.value('replacement_text_e1a3896a57'))
    addition = _ptp_config.value('text_data_6f7ca7e9df')
    readme = readme.replace('适用版本\n', addition + '适用版本\n', 1)
    readme += '\n日志附记：用户日志另有关系图页面的布尔值解析异常，发生于未改动的原生读取方法。本次修复保留该证据，未据此改写系统存档，也不将其声称已修复。\n'
    (RELEASE / '使用说明.txt').write_text(readme, encoding='utf-8-sig')
    members = [{'path': path.relative_to(RELEASE).as_posix(), 'sha256': sha(path), 'size': path.stat().st_size} for path in sorted(RELEASE.rglob('*')) if path.is_file()]
    manifest = {'game': report['title'], 'platform': 'PC', 'date': '2026-12-07', 'revision': 'v2', 'runtime_tested': False, 'files': members, 'runtime_payload': [r['path'] for r in payload], 'supported_originals': payload, 'original_dependencies': report['original_dependencies'], 'previous_patch_sha256': previous['sha256']}
    write(RELEASE / 'manifest.json', manifest)
    with zipfile.ZipFile(ARCHIVE, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=7) as archive:
        for path in sorted(RELEASE.rglob('*')):
            if path.is_file():
                archive.write(path, path.relative_to(RELEASE).as_posix())
    archive_sha = sha(ARCHIVE)
    sys.path.insert(0, str(SKILL / 'scripts'))
    from verify_patch_zip import verify as verify_zip
    zip_report = verify_zip(ARCHIVE, 'manifest.json', [])
    with zipfile.ZipFile(ARCHIVE) as archive:
        names = archive.namelist()
        assert sorted((n for n in names if n.startswith(GAME_DATA + '/'))) == sorted(manifest['runtime_payload'])
        assert not any((n.lower().endswith(('.exe', '.bat', '.cmd', '.ps1', '.py')) for n in names))
        archive.extractall(READBACK)
    actual = READBACK / GAME_DATA
    actual_resource_report = verify_resources(actual, REGRESSION / 'final-zip-resource-verification.v8.json')
    helpers = ROOT / 'dependencies/mono-cecil-0.11.6/lib/net40'
    subprocess.run([str(helpers / 'VerifyManagedV8.exe'), str(DATA / 'Managed'), str(actual / 'Managed'), str(REGRESSION / 'final-zip-managed-verification.v8.json'), str(ANALYSIS / 'managed-transform-config.v7.json')], check=True)
    evidence = REGRESSION / 'final-zip-actual-choice-il.v8.json'
    subprocess.run([str(helpers / 'VerifyChoiceFlowV8.exe'), str(DATA / 'Managed/Assembly-CSharp.dll'), str(BASE / 'Managed/Assembly-CSharp.dll'), str(actual / 'Managed/Assembly-CSharp.dll'), str(evidence)], check=True)
    verify_choice_cpu(actual, evidence, REGRESSION / 'final-zip-choice-cpu-verification.v8.json')
    game, backup = (READBACK / 'manual-simulation/game', READBACK / 'manual-simulation/backup')
    sentinel = game / 'untouched.txt'
    sentinel.parent.mkdir(parents=True)
    sentinel.write_text('outside patch whitelist', encoding='utf-8')
    sentinel_sha = sha(sentinel)
    for row in payload:
        destination, save = (game / row['path'], backup / row['path'])
        destination.parent.mkdir(parents=True, exist_ok=True)
        save.parent.mkdir(parents=True, exist_ok=True)
        original = DATA / Path(row['path']).relative_to(GAME_DATA)
        shutil.copy2(original, destination)
        shutil.copy2(destination, save)
        assert sha(save) == row['source_sha256']
        shutil.copy2(READBACK / row['path'], destination)
        assert sha(destination) == row['sha256']
        shutil.copy2(save, destination)
        assert sha(destination) == sha(save) == row['source_sha256']
    assert sha(sentinel) == sentinel_sha
    assert all((sha(ANALYSIS / name) == digest for name, digest in old_freeze['analysis_sha256'].items()))
    assert all((sha(ROOT / name) == digest for name, digest in freeze['repair_files'].items()))
    originals = load(ANALYSIS / 'source-manifest.json')
    assert all((sha(ROOT / r['local']) == r['sha256'] for r in originals))
    assert sha(ANALYSIS / 'translation.sqlite') == '1336b885819dd21ba220632e56b75b58bedc532f652dcf975bb8491c45c967c2'
    assert sha(previous_archive) == previous['sha256'] and sha(ARCHIVE) == archive_sha
    result = {'path': str(ARCHIVE), 'sha256': archive_sha, 'size': ARCHIVE.stat().st_size, 'revision': 'v2', 'verification_complete': True, 'runtime_tested': False, 'source_code_executed': False, 'supersedes': previous['path'], 'previous_release_preserved': True, 'zip_integrity': zip_report, 'runtime_payload': payload, 'choice_flow': summary, 'final_zip_resources_reparsed': actual_resource_report['all_checks_passed'], 'final_zip_managed_and_choice_il_verified': True, 'manual_backup_overlay_restore_simulation': 'PASS; five original files restored exactly, independent backup retained, outside file unchanged', 'source_manifest_files_unchanged': len(originals), 'original_database_unchanged': True, 'durable_evidence': str(REGRESSION)}
    write(REGRESSION / 'release-artifact.v8.json', result)
    write(ARCHIVE.with_name(ARCHIVE.stem + '_验证报告.json'), result)
    ARCHIVE.with_name(ARCHIVE.name + '.sha256.txt').write_text(f'{archive_sha}  {ARCHIVE.name}\n', encoding='utf-8')
    status = load(ANALYSIS / 'current-status.json')
    status.update(phase='repair_packaged_waiting_for_local_copy_update', patch_path=str(ARCHIVE), patch_sha256=archive_sha, patch_bytes=ARCHIVE.stat().st_size, release_accepted=False, choice_transition_fix='Static original/broken/repaired actual-IL paths verified; user runtime retest pending', runtime_tested=False)
    write(ANALYSIS / 'current-status.json', status)
    progress('选项跳转修正版已封包并回读通过', [f'修正版：{ARCHIVE}；SHA256：{archive_sha}。', '实际ZIP内资源重新解析，DLL指令/栈检查和3812个上下文对照通过；隔离备份覆盖还原通过。', '原版、译库、首版成品与全部字体/译文/排版冻结记录保持；继续更新用户测试副本，未启动游戏。'])
    print(json.dumps({k: result[k] for k in ('path', 'sha256', 'size', 'verification_complete', 'runtime_tested')}, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
