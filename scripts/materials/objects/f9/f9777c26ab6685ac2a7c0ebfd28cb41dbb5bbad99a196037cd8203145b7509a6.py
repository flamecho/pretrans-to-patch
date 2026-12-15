"""Acceptance closeout: preserve sources/evidence before any OS recycling."""
import _ptp_source_config_af7950bb33 as _ptp_config
import ast
from datetime import datetime, timezone, timedelta
import gzip
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import sys
HERE = Path(__file__).resolve().parent
ROOT = Path(_ptp_config.value('input_5331f8cc24'))
SKILL = Path(_ptp_config.value('input_1856168ab0'))
CASE = SKILL / 'project-cases/beasts-princesses-ns-20261205'
WORKS = {'refresh_v101': ROOT / _ptp_config.value('input_1d2aa40cc1'), 'digits_v102': ROOT / _ptp_config.value('input_4e9f62a947')}
REPORTS = {'refresh_v101': ROOT / '解析报告/猛獣たちとお姫様_补译字体排版_20261205', 'digits_v102': ROOT / '解析报告/猛獣たちとお姫様_数字字库及语义换行修正_20261205_v102'}
OUTPUT = Path(_ptp_config.value('input_0fb84bb7fa'))

def sha(path):
    result = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            result.update(block)
    return result.hexdigest()

def load(path):
    return json.loads(Path(path).read_text('utf-8-sig'))

def save(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def progress(message):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    line = f'\n- {stamp}：《猛獣たちとお姫様》验收归档：{message}\n'
    for path in (HERE / '进度.md', Path(_ptp_config.value('input_4b6a5d9056'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(line)
    print(message, flush=True)

def checked_copy(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    assert sha(src) == sha(dst), dst
    return {'path': str(dst), 'source': str(src), 'bytes': dst.stat().st_size, 'sha256': sha(dst)}

def inventory(path):
    path = Path(path)
    assert path.resolve() == path and path.is_dir(), path
    result = {'path': str(path), 'files': 0, 'directories': 0, 'bytes': 0}
    for folder, dirs, files in os.walk(path, followlinks=False):
        result['directories'] += 1
        for name in dirs + files:
            item = Path(folder) / name
            stat = item.lstat()
            assert not stat.st_file_attributes & 1024, ('reparse', item)
            if item.is_file():
                assert stat.st_nlink == 1, ('hardlink', item)
                result['files'] += 1
                result['bytes'] += stat.st_size
    return result

def main():
    assert not (HERE / 'archive_preparation.json').exists(), 'Inspect prior completed archive instead of rerunning.'
    accepted = WORKS['digits_v102'] / 'completed.json'
    receipt = load(accepted)
    release = Path(receipt['archive'])
    assert sha(release) == receipt['sha256'] == 'c1d7b806b3628735412e74d360ce64179cfd9b2eb60a8cccf31c66b47195a5db'
    acceptance = {'game': '猛獣たちとお姫様 for Nintendo Switch', 'patch_version': '1.0.2', 'archive': str(release), 'archive_sha256': sha(release), 'archive_bytes': release.stat().st_size, 'user_accepted': True, 'acceptance_date': '2026-12-05', 'evidence': '用户：已验收。请完善 Pretrans to Patch 技能，并归档后移入回收站。', 'runtime_tested_by_agent': False, 'original_static_status_preserved': True, 'final_release_modified': False}
    save(HERE / '用户验收与成品保护.json', acceptance)
    save(CASE / 'acceptance.json', acceptance)
    shutil.copy2(HERE / '用户验收与成品保护.json', REPORTS['digits_v102'] / '用户验收记录.json')
    copies = []
    for label, work in WORKS.items():
        for file in sorted(work.iterdir()):
            if file.is_file() and file.suffix.lower() in ('.py', '.s', '.ps1'):
                copies.append(checked_copy(file, CASE / 'sources' / label / file.name))
    pending = list((CASE / 'sources').rglob('*.py'))
    modules, seen = (set(), set())
    while pending:
        file = pending.pop()
        if file in seen:
            continue
        seen.add(file)
        tree = ast.parse(file.read_text('utf-8-sig'))
        for node in ast.walk(tree):
            names = [alias.name for alias in node.names] if isinstance(node, ast.Import) else [node.module] if isinstance(node, ast.ImportFrom) and node.module else []
            for module in names:
                stem = module.split('.')[0]
                src = ROOT / 'tools' / (stem + '.py')
                if src.is_file() and stem not in modules:
                    modules.add(stem)
                    dst = CASE / 'sources/tools_dependency_snapshots' / src.name
                    copies.append(checked_copy(src, dst))
                    pending.append(dst)
    for stem in ('beasts_native_wrap.S', 'ghp_native_wrap.S'):
        src = ROOT / 'tools' / stem
        if src.is_file():
            copies.append(checked_copy(src, CASE / 'sources/tools_dependency_snapshots' / stem))
    durable = []
    excluded = {'iterations', 'overlay_simulation', 'readback', 'baseline', 'candidate', 'candidate_v2', 'candidate_v102'}
    for label, work in WORKS.items():
        for file in sorted(work.rglob('*')):
            if not file.is_file() or file.suffix.lower() not in ('.json', '.jsonl', '.log', '.txt', '.md'):
                continue
            rel = file.relative_to(work)
            if rel.parts[0] in excluded:
                continue
            if 'key' in file.name.lower() or file.name.lower() in (_ptp_config.value('credentials_27c53864bc'), _ptp_config.value('credentials_41dfec016f')):
                raise ValueError(('private input needs separate retention', file))
            destination = REPORTS[label] / '补充原始审计归档' / (rel.as_posix() + '.gz')
            destination.parent.mkdir(parents=True, exist_ok=True)
            with file.open('rb') as source, gzip.open(destination, 'wb', compresslevel=6) as out:
                shutil.copyfileobj(source, out)
            with gzip.open(destination, 'rb') as restored:
                check = hashlib.sha256()
                for block in iter(lambda: restored.read(4 * 1024 * 1024), b''):
                    check.update(block)
            assert check.hexdigest() == sha(file)
            durable.append({'source': str(file), 'path': str(destination), 'bytes': destination.stat().st_size, 'sha256': sha(destination), 'uncompressed_sha256': sha(file)})
        for relative in ('baseline_audit/pages.json', 'baseline_audit/all_strings.json', 'layout/applied_pages.json'):
            file = work / relative
            if not file.is_file() or any((r['source'] == str(file) for r in durable)):
                continue
            destination = REPORTS[label] / '补充原始审计归档' / (relative + '.gz')
            destination.parent.mkdir(parents=True, exist_ok=True)
            with file.open('rb') as source, gzip.open(destination, 'wb') as out:
                shutil.copyfileobj(source, out)
            with gzip.open(destination, 'rb') as restored:
                assert hashlib.sha256(restored.read()).hexdigest() == sha(file)
            durable.append({'source': str(file), 'path': str(destination), 'bytes': destination.stat().st_size, 'sha256': sha(destination), 'uncompressed_sha256': sha(file)})
    compact = ('intake.json', 'font_diagnosis.json', 'font_repair_proof.json', 'generic_zip_verification.json', 'release_verification.json', 'final_native/font_native_proof.json', 'final_native/layout_native_proof.json', 'layout/proof.json', 'layout/semantic_audit.json', 'layout/manual_semantic_review.json', 'font_preview_v2/approval.json', 'font_preview_v2/preview_proof.json', 'previews/digits_before_after.png', 'surface_checks/widest_name_stress.json', 'candidate_v102/cpk_proof.json')
    for relative in compact:
        copies.append(checked_copy(WORKS['digits_v102'] / relative, CASE / 'evidence/v102' / relative))
    for relative in ('font_preview_v2/字体十字对照_v2.png', 'font_preview_v2/approval.json', 'font_preview_v2/preview_proof.json', 'native_v101/proof.json', 'layout/table_layout_proof.json'):
        copies.append(checked_copy(WORKS['refresh_v101'] / relative, CASE / 'evidence/v101_history' / relative))
    screenshot = Path(_ptp_config.value('input_60464ee909'))
    if screenshot.is_file():
        copies.append(checked_copy(screenshot, CASE / 'evidence/user_reported_small_digit.png'))
    versions = {}
    for name in ('Pillow', 'numpy', 'scipy', 'fonttools', 'jieba', 'unicorn', 'capstone'):
        versions[name] = importlib.metadata.version(name)
    save(CASE / 'dependencies.json', {'python': sys.version, 'packages': versions, 'font_sources_retained': str(ROOT / 'resources/fonts'), 'source_snapshots_are_title_bound_not_standalone_builders': True, 'native_source_resources_external': True})
    for file in (ROOT / 'resources/fonts/BeastsPrincesses_candidates_20261205').iterdir():
        if file.is_file() and file.suffix.lower() in ('.txt', '.json', '.md'):
            copies.append(checked_copy(file, CASE / 'font_provenance' / file.name))
    save(HERE / 'source_and_compact_archive_manifest.json', copies)
    save(HERE / 'durable_supplement_manifest.json', durable)
    inventories = [inventory(root) for root in WORKS.values()]
    save(HERE / 'workspace_inventory.json', inventories)
    originals = [Path(_ptp_config.value('input_2a92bd34e4')), Path(_ptp_config.value('input_367a426dac'))]
    preserved = []
    for p in originals:
        s = p.stat()
        preserved.append({'path': str(p), 'bytes': s.st_size, 'mtime_ns': s.st_mtime_ns})
    releases = []
    for p in sorted(OUTPUT.iterdir()):
        if p.is_file() and '猛獣たちとお姫様' in p.name:
            releases.append({'path': str(p), 'bytes': p.stat().st_size, 'sha256': sha(p)})
    save(HERE / 'protected_originals_before.json', preserved)
    save(HERE / 'protected_releases_before.json', releases)
    save(HERE / 'archive_preparation.json', {'status': 'sources_and_evidence_preserved', 'source_and_compact_files': len(copies), 'durable_supplements': len(durable), 'recycle_targets': inventories, 'local_dependency_snapshots': sorted(modules)})
    progress(f"源码及紧凑证据{len(copies)}项已复制并校验，完整审计账本{len(durable)}项压缩保留在长期报告。两工作区共{sum((x['files'] for x in inventories)):,}文件、{sum((x['bytes'] for x in inventories)):,}字节，待技能验证后移入回收站。")
if __name__ == '__main__':
    main()
