"""Keep source, compact proofs and full ledgers before approved workspace recycling."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import ast
import gzip
import importlib.metadata
import shutil
import sys
import zipfile
from closeout_common import *

def main():
    CASE.mkdir(parents=True, exist_ok=True)
    archived = []

    def keep(source, destination):
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            assert sha(source) == sha(destination), ('Existing archive differs', str(destination))
        else:
            shutil.copyfile(source, destination)
        assert sha(source) == sha(destination)
        archived.append({'source': str(source), 'archived': destination.relative_to(CASE).as_posix(), 'bytes': source.stat().st_size, 'sha256': sha(source)})
    ledgers = CLOSEOUT / '完整台账与源码.zip'
    originals = CLOSEOUT / '保留原始资源缓存.zip'
    assert not ledgers.exists() and (not originals.exists())
    ledger_sources = [p for p in sorted(WORK.iterdir()) if p.is_file() and p.suffix.lower() in ('.py', '.json', '.jsonl', '.txt', '.md')]
    original_sources = [p for p in sorted((WORK / 'original').rglob('*')) if p.is_file()]
    durable = {}
    for target, sources, relative_root in ((ledgers, ledger_sources, WORK), (originals, original_sources, WORK / 'original')):
        entries = []
        with zipfile.ZipFile(target, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as output:
            for source in sources:
                member = source.relative_to(relative_root).as_posix()
                output.write(source, member)
                entries.append({'path': member, 'bytes': source.stat().st_size, 'sha256': sha(source)})
        with zipfile.ZipFile(target) as check:
            assert check.testzip() is None
            assert len(check.namelist()) == len(entries)
            for row in entries:
                content = check.read(row['path'])
                assert len(content) == row['bytes']
                assert hashlib.sha256(content).hexdigest() == row['sha256']
        durable[target.name] = {'path': str(target), 'bytes': target.stat().st_size, 'sha256': sha(target), 'files': len(entries), 'entries': entries}
        save(CLOSEOUT / (target.stem + '_清单.json'), durable[target.name])
        progress(f'持久归档已重开核验：{target.name}，{len(entries)}个文件；不会随临时目录清理。')
    workspace_sources = sorted(WORK.glob('*.py'))
    for source in workspace_sources:
        keep(source, CASE / 'sources/workspace' / source.name)
    previous = ROOT / _ptp_config.value('input_7c2b57638a')
    external_roots = [('workspace-tools', ROOT / 'tools'), ('extraction-skill', Path(_ptp_config.value('input_3bf9786ebd'))), ('historical-extractor', ROOT / 'dist/pretrans-extractor-v1.6.0/scripts'), ('patch-skill', SKILL / 'scripts'), ('previous-title', previous)]
    explicit = [ROOT / 'tools/build_tsukikage_patch.py', ROOT / 'tools/build_tsukikage_moratorium_patch.py', previous / 'supplement_text.py', SKILL / 'scripts/audit_frozen_soft_breaks.py', SKILL / 'scripts/verify_switch_patch_zip.py']
    queue = workspace_sources + explicit
    seen = set()
    dependency_map = []
    while queue:
        source = queue.pop(0)
        if source in seen:
            continue
        assert source.is_file(), str(source)
        seen.add(source)
        tree = ast.parse(source.read_text(encoding='utf-8-sig'), filename=str(source))
        if source not in workspace_sources:
            locations = [(label, root) for label, root in external_roots if source.is_relative_to(root)]
            assert locations, str(source)
            label, base = max(locations, key=lambda row: len(str(row[1])))
            destination = CASE / 'sources/dependencies' / label / source.relative_to(base)
            keep(source, destination)
            dependency_map.append({'source': str(source), 'snapshot': destination.relative_to(CASE).as_posix()})
        module_names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                module_names.update((alias.name for alias in node.names))
            elif isinstance(node, ast.ImportFrom) and node.module and (not node.level):
                module_names.add(node.module)
                module_names.update((node.module + '.' + alias.name for alias in node.names if alias.name != '*'))
        for name in module_names:
            relative = Path(*name.split('.'))
            for base in [source.parent, WORK] + [base for _, base in external_roots]:
                for candidate in (base / relative.with_suffix('.py'), base / relative / '__init__.py'):
                    if candidate.is_file() and candidate not in seen:
                        queue.append(candidate)
        assert len(seen) < 180, 'Unexpected dependency expansion requires inspection'
    save(CASE / 'sources/dependency-map.json', {'snapshots': dependency_map, 'limits': ['Historical paths/import order preserved, not a standalone build product.', 'Sibling original resources are not embedded; frozen current-title recovery ledgers are retained.', 'Only Python sources copied; no keysets, native libraries, game binaries or databases.']})
    compact = ['intake.json', 'alias-recovery-attempts.json', 'approved-font-sources.json', 'approved-fonts.json', 'baseline_aliases.json', 'candidate-han-preflight.json', 'font-build-records.json', 'final-encoding.json', 'frame-source-evidence.json', 'frame-resolved-source-evidence.json', 'instruction-size-preflight.json', 'layout-final-problems.json', 'layout-protected-span-audit.json', 'native-direct-unresolved.json', 'native-owned-slot-overflows.json', 'published-release.json', 'verified-release.json', 'eden-installation.json']
    for name in compact:
        source = WORK / name
        if source.stat().st_size > 400000:
            destination = CASE / 'evidence' / (name + '.gz')
            destination.parent.mkdir(parents=True, exist_ok=True)
            raw = source.read_bytes()
            destination.write_bytes(gzip.compress(raw, compresslevel=9, mtime=0))
            assert gzip.decompress(destination.read_bytes()) == raw
            archived.append({'source': str(source), 'archived': destination.relative_to(CASE).as_posix(), 'original_bytes': len(raw), 'original_sha256': sha(source), 'bytes': destination.stat().st_size, 'sha256': sha(destination)})
        else:
            keep(source, CASE / 'evidence' / name)
    report_evidence = ['软换行复核摘要.json', '原生软换行CPU验证.json', '完整字库制作核验.json', '字库编码分配核验.json', '原译文措辞保留_疑似标记.json', '压缩包清单与哈希核验.json', '隔离覆盖与备份恢复核验.json']
    for name in report_evidence:
        keep(REPORT / name, CASE / 'evidence' / name)
    for source in sorted(REPORT.glob('*.png')):
        keep(source, CASE / 'previews' / source.name)
    for source in sorted(FONT_DIR.iterdir()):
        if source.is_file() and source.suffix.lower() in ('.txt', '.json'):
            keep(source, CASE / 'notices/fonts' / source.name)
    for name in ('LICENSE', '说明.txt'):
        keep(WORK / 'database' / name, CASE / 'notices/translation' / name)
    dependencies = {'python': sys.version, 'packages': {}}
    for package in ('Pillow', 'numpy', 'scipy', 'fonttools', 'unicorn', 'capstone', 'jieba', 'lz4'):
        try:
            dependencies['packages'][package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            dependencies['packages'][package] = 'not-installed'
    save(CASE / 'dependency-record.json', dependencies)
    index = {'ledger_archive': {k: durable[ledgers.name][k] for k in ('path', 'bytes', 'sha256', 'files')}, 'original_cache_archive': {k: durable[originals.name][k] for k in ('path', 'bytes', 'sha256', 'files')}, 'report_directory': str(REPORT), 'no_full_game_resources_in_skill': True, 'reason_for_original_cache_preservation': 'Historical original XCI path absent; retain available original caches.'}
    save(CASE / 'durable-evidence-index.json', index)
    keep(CLOSEOUT / '用户验收.json', CASE / 'evidence/用户验收.json')
    save(CASE / 'release-identity.json', load(REPORT / '成品交付.json'))
    save(CLOSEOUT / '归档复制核验.json', {'status': 'PASS', 'files': archived, 'dependency_sources': len(dependency_map), 'workspace_sources': len(workspace_sources), 'durable_evidence': index})
    before = protected_state()
    save(CLOSEOUT / '保留对象_清理前.json', before)
    for source in sorted(CLOSEOUT.glob('*.py')):
        keep(source, CASE / 'closeout' / source.name)
    case_manifest()
    progress(f'源码和精简证据归档完成：{len(workspace_sources)}份本作脚本、{len(dependency_map)}份依赖源码；成品ZIP及Eden五个文件保持交付哈希。完整台账和原始缓存已另存持久报告。')
if __name__ == '__main__':
    main()
