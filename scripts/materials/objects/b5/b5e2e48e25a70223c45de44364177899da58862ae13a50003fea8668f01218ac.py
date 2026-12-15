"""Archive title-bound sources/evidence and durable ledgers before any recycling."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_7959bc26cb as _ptp_config
from pathlib import Path
import ast
import gzip
import importlib.metadata
import json
import platform
import shutil
from closeout_common import CASE, CLOSE, EXTRACTION, PROJECTS, ROOT, SKILL, identity, now, progress, save, sha

def copy_verified(source, target, rows):
    source, target = (Path(source), Path(target))
    assert source.is_file() and (not source.is_symlink())
    expected = sha(source)
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        with source.open('rb') as left, target.open('xb') as right:
            shutil.copyfileobj(left, right)
    assert sha(target) == expected, target
    rows.append({'source': str(source), 'archived': str(target), 'bytes': source.stat().st_size, 'sha256': expected})

def dependency_closure():
    pending = {'_lib/bezel_voltage.py', '_lib/lua52.py', '_lib/hoshioji_romfs.py', 'bktr_romfs.py', 'nsp_plainromfs.py', 'nso_x.py'}
    visited = set()

    def module_files(module):
        path = Path(*module.split('.'))
        for candidate in [path.with_suffix('.py'), path / '__init__.py']:
            if (EXTRACTION / candidate).is_file():
                yield candidate.as_posix()
    while pending:
        relative = pending.pop()
        if relative in visited:
            continue
        visited.add(relative)
        tree = ast.parse((EXTRACTION / relative).read_text('utf-8-sig'))
        for node in ast.walk(tree):
            modules = []
            if isinstance(node, ast.Import):
                modules.extend((alias.name for alias in node.names))
            elif isinstance(node, ast.ImportFrom):
                package = list(Path(relative).parent.parts)
                if node.level:
                    base = package[:len(package) - node.level + 1]
                    if node.module:
                        base.extend(node.module.split('.'))
                    stem = '.'.join(base)
                else:
                    stem = node.module or ''
                if stem:
                    modules.append(stem)
                modules.extend(('.'.join(filter(None, [stem, alias.name])) for alias in node.names if alias.name != '*'))
            for module in modules:
                pending.update(set(module_files(module)) - visited)
    return sorted(visited)

def main():
    progress('开始归档：每册历史脚本、许可证和精简核验写入技能案例；完整补译/换行/显示记录压缩保存在各自报告目录。未执行任何构建或安装。')
    CASE.mkdir(parents=True, exist_ok=True)
    rows, ledgers = ([], [])
    evidence_names = _ptp_config.value('evidence_names_84981dc44d')
    root_ledger_names = {'all_static_strings.json', 'current_display_records.jsonl', 'font_required_current_upper_bound.txt', 'kana_review_candidates.json', 'static_table_review.json', 'ui_donor_candidates.json', 'ui_text_inventory.json', 'lua_constant_inventory.json', 'native_text_xrefs.json', 'native_character_name_xrefs.json', 'extra_wrap_review_candidates.json', 'simplified_character_review.json', 'translation_supplement_plan.json', 'wrap_review_plan.json', 'helper_provenance.json', 'gameplay_native_disassembly.txt', 'lua_baseline_disassembly.txt', 'native_text_xrefs_disassembly.txt', 'text_component_native_disassembly.txt'}
    for project in PROJECTS:
        key = project['key']
        work, report = (Path(project['work']), Path(project['report']))
        for source in sorted(work.glob('*.py')):
            copy_verified(source, CASE / 'sources' / key / source.name, rows)
        for source in sorted((work / 'reference_sources').rglob('*')):
            if source.is_file() and source.suffix != '.pyc' and ('__pycache__' not in source.parts):
                copy_verified(source, CASE / 'sources' / key / 'reference_sources' / source.relative_to(work / 'reference_sources'), rows)
        for name in ['translation_supplement_plan.json', 'wrap_review_plan.json', 'helper_provenance.json']:
            source = work / name
            if source.is_file():
                copy_verified(source, CASE / 'sources' / key / name, rows)
        for name in sorted(evidence_names):
            source = report / name
            if source.is_file():
                copy_verified(source, CASE / 'evidence' / key / name, rows)
        for source in report.rglob('成品姓名输入分支与字形核验.json'):
            copy_verified(source, CASE / 'evidence' / key / '成品姓名输入分支与字形核验.json', rows)
        for name in ['说明.txt', 'LICENSE']:
            copy_verified(work / 'donor' / name, CASE / 'evidence' / key / 'donor-provenance' / name, rows)
        selected = [work / name for name in root_ledger_names if (work / name).is_file()]
        selected.extend((p for p in (work / 'source_audit').iterdir() if p.is_file()))
        for prefix in ['text_revision_v1', 'text_revision_v2_reviewed', 'text_revision_v3_final', 'dynamic_prompt_revision_v1']:
            directory = work / prefix
            if directory.is_dir():
                selected.extend((p for p in directory.iterdir() if p.is_file() and p.suffix == '.json'))
        metrics = work / ('font_full_v3' if key == 'seigan' else 'font_full_v3r2') / 'metrics.json'
        selected.append(metrics)
        project_ledgers = []
        for source in sorted(set(selected)):
            target = report / '归档台账' / (source.relative_to(work).as_posix() + '.gz')
            target.parent.mkdir(parents=True, exist_ok=True)
            raw = source.read_bytes()
            if not target.exists():
                with target.open('xb') as stream:
                    with gzip.GzipFile(filename='', fileobj=stream, mode='wb', mtime=0) as output:
                        output.write(raw)
            assert gzip.decompress(target.read_bytes()) == raw, target
            entry = {'source': str(source), 'archived': str(target), 'uncompressed_bytes': len(raw), 'uncompressed_sha256': sha(source), 'compressed_bytes': target.stat().st_size, 'compressed_sha256': sha(target)}
            project_ledgers.append(entry)
        save(report / '归档台账/索引.json', {'archived_at': now(), 'project': key, 'files': project_ledgers})
        ledgers.extend(project_ledgers)
        copy_verified(report / '归档台账/索引.json', CASE / 'evidence' / key / 'durable-ledger-index.json', rows)
    dependencies = dependency_closure()
    for relative in dependencies:
        copy_verified(EXTRACTION / relative, CASE / 'dependencies/extraction-skill' / relative, rows)
    versions = {}
    for package in ['Pillow', 'fonttools', 'numpy', 'zstandard', 'jieba', 'pycryptodome']:
        try:
            versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            versions[package] = 'not-installed'
    save(CASE / 'dependency-record.json', {'python': platform.python_version(), 'packages': versions, 'extraction_source_root': str(EXTRACTION), 'archived_local_import_closure': dependencies, 'third_party_bffnt_commit': '2911dca6635dd210893a148dfb86be684bcf58c6', 'third_party_license': 'MIT; per-snapshot reference_sources/LICENSE and provenance.json', 'font_source': str(ROOT / 'resources/fonts/source-han-serif'), 'font_license': 'SIL OFL, preserved in shared folder and source snapshots; no full font binaries in skill', 'use_boundary': 'Historical snapshots. Do not run builders/intake/installers in place. Adapt copied scripts and paths in a new isolated workspace. No key material is archived.'})
    save(CASE / 'archive-manifest.json', {'archived_at': now(), 'files': rows, 'skill_archived_source_evidence_files': len(rows), 'skill_archived_bytes': sum((r['bytes'] for r in rows)), 'durable_ledgers': ledgers, 'no_game_packages_keys_tickets_or_native_binaries_in_skill': True})
    save(CLOSE / 'archive-summary.json', {'archived_at': now(), 'case_folder': str(CASE), 'archive_manifest': identity(CASE / 'archive-manifest.json'), 'source_and_evidence_files': len(rows), 'source_and_evidence_bytes': sum((r['bytes'] for r in rows)), 'durable_ledger_files': len(ledgers), 'durable_ledger_compressed_bytes': sum((r['compressed_bytes'] for r in ledgers)), 'dependencies': dependencies, 'cleanup_started': False})
    progress(f'归档已逐文件验证：技能案例{len(rows)}份来源/精简证据；完整台账{len(ledgers)}份已压缩并反解比对，报告外链已有新路径索引。下一步验证新增检查工具与技能链接，尚未回收。')
if __name__ == '__main__':
    main()
