"""Archive audited sources/evidence, then enumerate reversible cleanup targets."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
from pathlib import Path
from datetime import datetime
import hashlib
import json
import shutil
import sys
import zipfile
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from project_common import load, write, sha, progress, ANALYSIS, SKILL, FONTS
CLOSE = ROOT / 'closeout-20261207'
DURABLE = Path(_ptp_config.value('input_e89bd8aa7f'))
CASE = SKILL / 'project-cases/crownbearer-pc-20261207'

def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def zip_verified(destination, entries):
    assert not destination.exists(), 'Never overwrite an archive'
    members = []
    with zipfile.ZipFile(destination, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name, source in entries:
            assert not name.startswith('/') and '..' not in Path(name).parts
            members.append({'path': name, 'sha256': digest(source), 'size': source.stat().st_size})
            z.write(source, name)
    with zipfile.ZipFile(destination) as z:
        assert z.testzip() is None
        assert len(z.namelist()) == len(set(z.namelist())) == len(members)
        assert sorted(z.namelist()) == sorted((row['path'] for row in members))
        for row in members:
            h = hashlib.sha256()
            with z.open(row['path']) as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                    h.update(chunk)
            assert h.hexdigest() == row['sha256']
            assert z.getinfo(row['path']).file_size == row['size']
    result = {'path': str(destination), 'sha256': digest(destination), 'bytes': destination.stat().st_size, 'members': members, 'crc_and_all_member_hashes_verified': True}
    print('ARCHIVE VERIFIED', destination.name, len(members), destination.stat().st_size, flush=True)
    return result

def compact(value):
    if isinstance(value, dict):
        return {key: compact(item) for key, item in value.items() if key not in ('results', 'methods', 'helpers', 'source', 'broken', 'repaired', 'instructions', 'before', 'after', 'analysis_sha256', 'revision_files', 'repair_files')}
    if isinstance(value, list):
        return [compact(item) for item in value]
    return value

def main():
    acceptance = load(CLOSE / 'acceptance.json')
    assert acceptance['user_accepted'] and (not acceptance['runtime_tested'])
    assert digest(acceptance['patch_path']) == acceptance['patch_sha256']
    assert not CASE.exists(), 'Keep an existing case intact'
    (CASE / 'sources').mkdir(parents=True)
    (CASE / 'evidence').mkdir()
    (CASE / 'closeout').mkdir()
    copies = []

    def copy(source, relative):
        target = CASE / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        assert not target.exists()
        shutil.copy2(source, target)
        assert digest(source) == digest(target)
        copies.append({'path': relative, 'source': str(source), 'size': target.stat().st_size, 'sha256': digest(target)})
    for path in sorted(ROOT.iterdir()):
        if path.is_file() and path.suffix.lower() in ('.py', '.cs'):
            copy(path, 'sources/' + path.name)
    generated_cs = sorted((path for path in ANALYSIS.rglob('*.cs') if path.is_file()))
    for path in generated_cs:
        copy(path, 'sources/revision-verifiers/' + path.parent.name + '/' + path.name)
    for path in (ROOT / 'font_preview').iterdir():
        if path.suffix.lower() in ('.png', '.json'):
            copy(path, 'evidence/font-preview/' + path.name)
    for filename in ('LICENSE-ChillRound.txt', 'LICENSE-SourceHanSans.txt', 'LICENSE-SourceHanSerif.txt', 'font-sources.json'):
        copy(FONTS / filename, 'evidence/licenses/' + filename)
    for filename in ('translation_LICENSE', 'translation_说明.txt', 'font-approval.json', 'source-manifest.json', 'font-build-report.json', 'layout-report.json', 'layout-page-review.json', 'extraction-counts.json', 'display-identity-final-review.json', 'textasset-message-edits.json', 'font-late-symbol-correction.json'):
        copy(ANALYSIS / filename, 'evidence/' + filename)
    copy(ROOT / 'dependencies/mono-cecil-0.11.6/provenance.json', 'evidence/mono-cecil-provenance.json')
    copy(CLOSE / 'acceptance.json', 'evidence/acceptance.json')
    copy(CLOSE / 'skill-helper-validation.json', 'evidence/skill-helper-validation.json')
    for relative in ('regression-choice-loading-20261207/final-zip-choice-cpu-verification.v8.json', 'regression-name-menu-20261207/final-zip-default-name-cpu-verification.v10.json', 'revision-name-separator-20261207/final-zip-verification.json', 'revision-first-person-20261207/final-zip-verification.json', 'revision-first-person-20261207/sparse-glyph-fill.v14.json', 'revision-first-person-20261207/release-artifact.v5.json', 'revision-first-person-20261207/user-patched-copy-v5.json'):
        output = CASE / 'evidence' / (Path(relative).parent.name + '__' + Path(relative).name)
        write(output, compact(load(ANALYSIS / relative)))
        copies.append({'path': output.relative_to(CASE).as_posix(), 'source': str(ANALYSIS / relative), 'transformation': 'Compact summary; full original retained in private analysis ZIP', 'size': output.stat().st_size, 'sha256': digest(output)})
    notes = "# Historical source snapshots and recovery\n\nThese sources document the accepted Crownbearer PC v5 workflow. They contain\nhardcoded source/build/output paths, expected hashes, row counts and old revision\nordering. They are not generic patch installers. Do not execute them in place.\n\n## Useful entry points\n\n- `build_resources.py`, `verify_resources.py`: source-scoped Utage grids, raw\n  template/expanded-cache handling, UTF-16 sums, exact inverse-tree validation.\n- `PatchManaged.cs`, `VerifyManaged.cs`, `audit_managed.py`: static Mono.Cecil /\n  dnfile instruction inventory, display helpers, metadata/non-target IL/stack\n  checks. Runtime code is never loaded for execution.\n- `PatchChoiceFlow.cs`, `VerifyChoiceFlow.cs`, `verify_choice_cpu.py`: implicit\n  jump/assignment identities and original/broken/repaired saved-IL argument models.\n- `PatchDefaultName.cs`, `verify_default_name_cpu.py`: exact legacy default at\n  the real entry consumer, custom-name guards and unchanged confirmation flow.\n- `PatchNameSeparator.cs`, `verify_name_separator_fix.py`: translated alias\n  values vs raw keys, exact display-field punctuation changes and inverse trees.\n- `PatchFirstPerson.cs`, `verify_first_person_fix.py`: choice text/original\n  annotation/stored pronoun/display expansion separation, protected custom names.\n- `build_fonts.py`, `make_font_preview.py`, `fill_first_person_glyph.py`: actual\n  approved TMP/SDF preview identity and sparse append using the same outline.\n- `layout_story.py`, `refine_page_layout.py`: source-specific width/continuous\n  page review. Its constants and default wrapping policies are not universal.\n- `release_*`, `package_release.py`, copy/apply scripts: historical five-file\n  manual-overlay ZIP packaging/readback and isolated restore. Their live-copy\n  paths are historical; they must not run against the accepted installation.\n\n`PatchNameMenu.cs`, `build_name_menu_fix.py`, its verifier, and candidate-v9 were\nwithdrawn: original menu hiding was intentional. Earlier complete rebuilds and\npre-v5 pronoun policies are historical, not the accepted final behavior. Original\nv1 was statically checked but failed at choice transition; retain that distinction.\n\n## Dependencies and data not embedded here\n\nThe private archive indexed by `durable-evidence-index.json` retains every full\nanalysis/translation/layout/IL ledger and build audit. The working source directory,\nSQLite source, official Mono.Cecil0.11.6 package, compiled local helpers and source/\nrevision file backups are retained outside this skill. Python dependencies come\nfrom the skill/extraction environment (`UnityPy`, Pillow, NumPy/SciPy, fontTools,\ndnfile/dncil); `project_common.py` records the original configured search roots.\nThe original managed-source-directory resolver and target framework references\nmust match the source build, not the host's latest runtime.\n\nRestore full ledgers and any needed old baseline into a NEW isolated workspace,\nrebase hardcoded paths, and assert hashes before reusing a script. For new repairs,\nunpack the retained accepted v5 patch into a new candidate instead of rolling back\nthe active game. Do not rerun `project_common.py` as a main program: its historical\nmain branch creates early font-approval state, not this accepted closeout state.\n\nFull games, native DLL payloads, original game fonts/complete atlases, SQLite,\nrelease ZIPs and full translated scripts are deliberately absent from the skill.\nOnly compact evidence and tool sources live here. `archive-manifest.json` hashes\nsources/evidence; later acceptance/recycle receipts are under `closeout/`.\n"
    (CASE / 'SOURCE-NOTES.md').write_text(notes, encoding='utf-8')
    copies.append({'path': 'SOURCE-NOTES.md', 'size': (CASE / 'SOURCE-NOTES.md').stat().st_size, 'sha256': digest(CASE / 'SOURCE-NOTES.md')})
    analyses = zip_verified(DURABLE / '完整分析台账_20261207.zip', [('analysis/' + p.relative_to(ANALYSIS).as_posix(), p) for p in sorted(ANALYSIS.rglob('*')) if p.is_file()])
    tool_entries = [(p.relative_to(ROOT).as_posix(), p) for p in sorted(ROOT.iterdir()) if p.is_file() and p.suffix.lower() in ('.py', '.cs', '.json')]
    tools = zip_verified(DURABLE / '历史工具源码与修订输入_20261207.zip', tool_entries)
    audit_entries = [(p.relative_to(ROOT).as_posix(), p) for p in sorted((ROOT / 'build').rglob('*.json')) if '.audit.' in p.name or '.choice-audit.' in p.name]
    audits = zip_verified(DURABLE / '历史构建程序审计_20261207.zip', audit_entries)
    archive_index = {'title': acceptance['title'], 'user_accepted': True, 'runtime_tested': False, 'created': datetime.now().isoformat(), 'archives': [analyses, tools, audits]}
    write(DURABLE / 'archive-manifest.json', archive_index)
    pointer = {'private_archive': str(DURABLE), 'private_archive_manifest_sha256': digest(DURABLE / 'archive-manifest.json'), 'archives': [{key: row[key] for key in ('path', 'sha256', 'bytes', 'crc_and_all_member_hashes_verified')} for row in archive_index['archives']], 'runtime_tested': False}
    write(CASE / 'durable-evidence-index.json', pointer)
    copies.append({'path': 'durable-evidence-index.json', 'size': (CASE / 'durable-evidence-index.json').stat().st_size, 'sha256': digest(CASE / 'durable-evidence-index.json')})
    write(CASE / 'archive-manifest.json', {'case': acceptance['title'], 'user_accepted': True, 'runtime_tested': False, 'files': copies, 'later_closeout_receipts_not_in_this_source_manifest': True, 'no_native_game_payload_database_or_full_translated_corpus': True})
    assert all((digest(CASE / row['path']) == row['sha256'] for row in copies))
    targets = []
    for p in sorted((ROOT / 'build').iterdir()):
        if p.is_dir() and (p.name.startswith('candidate-') or p.name.startswith('release-') or p.name.startswith('final-zip-readback-')):
            targets.append((p, 'Regenerable candidate, duplicate packaging stage or isolated ZIP/overlay readback'))
    targets.append((ROOT / 'font_preview/font-sample.sharedassets0.assets', 'Disposable preview-only serialized asset; PNG/report preserved'))
    keep_analysis = {'translation.sqlite', 'translation_LICENSE', 'translation_说明.txt', 'source-manifest.json', 'current-status.json', 'user-patched-copy.json', 'font-approval.json', 'font-build-report.json', 'font-late-symbol-correction.json', 'layout-report.json', 'layout-page-review.json', 'resource-independent-verification.json', 'managed-independent-verification.v7.json', 'release-freeze.json', 'release-artifact.json', 'display-identity-final-review.json'}
    for p in sorted(ANALYSIS.iterdir()):
        if p.is_dir() or p.name not in keep_analysis:
            targets.append((p, 'Full generated analysis/cache/ledger copy preserved and hash-verified in private analysis ZIP'))
    archived_analysis = {row['path']: row for row in analyses['members']}
    plan = []
    for p, reason in targets:
        resolved = p.resolve(strict=True)
        assert resolved.is_relative_to(ROOT.resolve()) and resolved != ROOT.resolve()
        assert not resolved.is_relative_to((ROOT / 'source').resolve())
        assert 'user-' not in p.name and (not p.is_symlink())
        files = [p] if p.is_file() else [f for f in p.rglob('*') if f.is_file()]
        file_info = []
        for f in files:
            assert not f.is_symlink()
            record = {'path': f.relative_to(ROOT).as_posix(), 'size': f.stat().st_size, 'sha256': digest(f)}
            if f.is_relative_to(ANALYSIS):
                assert archived_analysis[record['path']]['sha256'] == record['sha256']
            file_info.append(record)
        plan.append({'path': str(resolved), 'kind': 'directory' if p.is_dir() else 'file', 'reason': reason, 'file_count': len(files), 'bytes': sum((row['size'] for row in file_info)), 'files': file_info})
    kept = {'source_inputs': str(ROOT / 'source'), 'standalone_translation_database': str(ANALYSIS / 'translation.sqlite'), 'translation_archive': _ptp_config.value('input_95b07b8e6f'), 'original_game_archive': _ptp_config.value('input_f5c4299172'), 'all_release_zips_and_reports': str(Path(acceptance['patch_path']).parent), 'accepted_patched_game_copy': acceptance['game_directory'], 'shared_fonts_and_notices': str(FONTS), 'tools_and_dependencies': [str(ROOT), str(ROOT / 'dependencies')], 'backup_directories': [str(p) for p in sorted((ROOT / 'build').iterdir()) if p.is_dir() and p.name.startswith('user-')], 'skill_case': str(CASE), 'private_archive': str(DURABLE), 'root_progress': str(ROOT / '进度记录.md')}
    cleanup = {'workspace_root': str(ROOT.resolve()), 'authorized_by': acceptance['user_message'], 'user_accepted': True, 'recycle_only': True, 'permanent_delete_allowed': False, 'protected': kept, 'targets': plan, 'target_count': len(plan), 'files': sum((row['file_count'] for row in plan)), 'bytes': sum((row['bytes'] for row in plan)), 'private_archive_index': str(DURABLE / 'archive-manifest.json'), 'private_archive_index_sha256': digest(DURABLE / 'archive-manifest.json')}
    write(CLOSE / 'cleanup-plan.json', cleanup)
    write(DURABLE / 'cleanup-plan.json', cleanup)
    write(DURABLE / 'retention-and-recovery.json', {'protected': kept, 'archive_pointer': pointer, 'historical_source_paths_may_be_recycled': True, 'restore_only_to_new_isolated_workspace': True, 'never_restore_originals_over_accepted_game': True, 'cleanup_plan': str(DURABLE / 'cleanup-plan.json')})
    write(CLOSE / 'archive-complete.json', {'private_archive': str(DURABLE), 'skill_case': str(CASE), 'all_archives_read_back_and_verified': True, 'skill_files_verified': len(copies), 'cleanup_targets': len(plan), 'cleanup_files': cleanup['files'], 'cleanup_bytes': cleanup['bytes']})
    progress('技能案例与完整台账已归档并逐成员校验', [f'精简技能案例：{CASE}；完整分析、源码输入和历史IL审计归档：{DURABLE}。', '三个私有ZIP已检查CRC、成员路径、大小及逐成员SHA256；技能源码/预览/许可/精简证据已逐文件核对。', f"仅回收清单内{len(plan)}项（含{cleanup['files']}文件，{cleanup['bytes']}字节），原版/成品/安装副本/源码/依赖/共享字体及独立备份保护。", '尚未执行回收，继续技能结构/链接检查和回收站保护校验。'])
    print(json.dumps(load(CLOSE / 'archive-complete.json'), ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
