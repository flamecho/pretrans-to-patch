from __future__ import annotations
import _ptp_source_config_50b437fb59 as _ptp_config
import ast
from datetime import datetime, timedelta, timezone
import gzip
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import sys
import time
import zipfile
ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / 'reports'
CLOSEOUT = REPORTS / 'closeout_2026-12-05'
SKILL = Path(_ptp_config.value('input_6faa3aec67'))
CASE = SKILL / 'project-cases/sins-of-kaleido-ns-20261205'
PROGRESS = Path(_ptp_config.value('input_210cb8fb0d'))
LAST_LOG = 0.0

def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def file_sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()

def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def read_json(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))

def progress(text: str, force: bool=False) -> None:
    global LAST_LOG
    print(text, flush=True)
    if force or time.monotonic() - LAST_LOG > 120:
        stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
        with PROGRESS.open('a', encoding='utf-8') as stream:
            stream.write(f'\n- {stamp}《sins of KALEIDO》结项：{text}\n')
        LAST_LOG = time.monotonic()

def inventory(path: Path) -> dict:
    path = path.resolve(strict=True)
    if not path.is_relative_to(ROOT) or path == ROOT:
        raise ValueError(f'Cleanup path escaped the intended project: {path}')
    for ancestor in (path, *path.parents):
        if getattr(ancestor.lstat(), 'st_file_attributes', 0) & 1024:
            raise ValueError(f'Reparse point in cleanup ancestry: {ancestor}')
    files = []
    directories = 0
    if path.is_file():
        files = [path]
    else:
        for current, dirs, names in os.walk(path, followlinks=False):
            directories += 1
            for name in dirs + names:
                candidate = Path(current) / name
                if getattr(candidate.lstat(), 'st_file_attributes', 0) & 1024:
                    raise ValueError(f'Linked cleanup entry: {candidate}')
            files.extend((Path(current) / name for name in names))
    return {'path': str(path), 'files': len(files), 'directories': directories, 'bytes': sum((p.stat().st_size for p in files))}

def archive_historical_text(stages: list[Path], scratch: list[Path]) -> dict:
    destination = CLOSEOUT / 'historical_stage_text_records.zip'
    if destination.exists():
        raise FileExistsError(destination)
    exts = {'.json', '.md', '.txt', '.csv', '.tsv', '.log', '.py', '.ps1', '.cs', '.toml', '.yaml', '.yml'}
    paths = [p for stage in stages for p in stage.rglob('*') if p.is_file() and (p.suffix.lower() in exts or p.name.lower().startswith(('license', 'ofl')))]
    paths.extend(scratch)
    records = []
    with zipfile.ZipFile(destination, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for i, path in enumerate(sorted(set(paths)), 1):
            relative = path.relative_to(ROOT).as_posix()
            data = path.read_bytes()
            archive.writestr(relative, data)
            records.append({'path': relative, 'bytes': len(data), 'sha256': sha_bytes(data)})
            if i % 100 == 0:
                progress(f'构建阶段的文字、清单和审计记录已归档 {i}/{len(paths)} 项。')
    with zipfile.ZipFile(destination) as archive:
        if archive.testzip() is not None or len(archive.namelist()) != len(records):
            raise ValueError('Durable historical text archive CRC/count failure')
        for record in records:
            if sha_bytes(archive.read(record['path'])) != record['sha256']:
                raise ValueError('Durable text record did not read back')
    result = {'path': str(destination), 'sha256': file_sha(destination), 'files': records, 'note': 'Historical diagnostic paths and old acceptance claims are not current build instructions. Binary game resources are intentionally excluded; original source and delivered ZIPs are retained separately.'}
    write_json(CLOSEOUT / 'historical_stage_text_manifest.json', result)
    return result

def source_closure() -> list[Path]:
    seeds = {'review_typography_v0_3_8', 'prepare_wraps_v0_3_8', 'build_typography_v0_3_8', 'preview_typography_v0_3_8', 'install_typography_v0_3_8_eden', 'finalize_typography_v0_3_8', 'build_font_geometry_v0_3_7', 'plan_v0_3_8_wraps_from_v0_3_7', 'calculate_ten_glyph_spacing_v0_3_6', 'verify_nameplate_romfs_only_2026_12_03', 'rebuild_switch_ips32_2026_12_03_v7'}
    found = set()
    todo = list(seeds)
    while todo:
        name = todo.pop()
        path = ROOT / 'scripts' / f'{name}.py'
        if path in found or not path.is_file():
            continue
        found.add(path)
        tree = ast.parse(path.read_text(encoding='utf-8-sig'))
        for node in ast.walk(tree):
            names = [a.name.split('.')[0] for a in node.names] if isinstance(node, ast.Import) else [node.module.split('.')[0]] if isinstance(node, ast.ImportFrom) and node.module else []
            todo.extend((n for n in names if (ROOT / 'scripts' / f'{n}.py').is_file()))
    return sorted(found)

def main() -> None:
    CLOSEOUT.mkdir(exist_ok=True)
    if CASE.exists() or (CLOSEOUT / 'archive-ready-for-recycle.json').exists():
        raise FileExistsError('Existing case archive/gate needs reconciliation, not overwrite')
    release = read_json(REPORTS / 'complete_release_2026-12-05_v0.3.8.json')
    package = Path(release['package'])
    if release['status'] != 'PASS' or file_sha(package) != release['sha256']:
        raise ValueError('Accepted release changed')
    accepted = {'date': '2026-12-05', 'user_accepted': True, 'user_statement': '已验收。', 'scope': 'Delivered v0.3.8 complete patch; subsequent skill archive and recycle-only cleanup authorized.', 'package': str(package), 'package_bytes': package.stat().st_size, 'package_sha256': release['sha256'], 'agent_runtime_tested': False, 'runtime_test_details_supplied': False}
    write_json(CLOSEOUT / 'user_acceptance.json', accepted)
    stage = Path(release['payload_root']).parent
    expected = {}
    with zipfile.ZipFile(package) as archive:
        if archive.testzip() is not None:
            raise ValueError('Accepted ZIP CRC failed')
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError('Duplicate accepted ZIP members')
        for name in names:
            data = archive.read(name)
            path = (stage / 'payload' if name.startswith(('romfs/', 'exefs/')) else stage / 'documents') / name
            if not path.is_file() or file_sha(path) != sha_bytes(data):
                raise ValueError(f'Unpacked final stage has unique/changed data: {name}')
            expected[name] = sha_bytes(data)
        actual = {p.relative_to(stage / 'payload').as_posix() for p in (stage / 'payload').rglob('*') if p.is_file()} | {p.name for p in (stage / 'documents').iterdir() if p.is_file()}
        if actual != set(expected):
            raise ValueError('Unpacked final file set differs from accepted ZIP')
        manifest = json.loads(archive.read('patch_manifest.json'))
    install = Path(release['installation']['installed_directory'])
    runtime = {r['path']: r['sha256'] for r in manifest['payloads']}
    installed = {p.relative_to(install).as_posix(): file_sha(p) for p in install.rglob('*') if p.is_file()}
    if installed != runtime:
        raise ValueError('Active accepted installation has unique/changed files')
    write_json(CLOSEOUT / 'accepted_stage_and_install_comparison.json', {'status': 'PASS', 'package_sha256': release['sha256'], 'stage_files_exactly_match_zip': len(expected), 'installation_files_exactly_match_zip': len(runtime), 'no_installation_mutation': True})
    progress('已核对已验收ZIP的112个条目与候选目录完全一致，当前Eden的90个运行文件一致；只整理重复工作副本。', True)
    for name in ('baseline_verified.json', 'soft_wrap_applied.json', 'catalog_audit.json', 'punctuation_font_checkpoint.json'):
        source = stage / name
        target = CLOSEOUT / 'accepted_stage_records' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        if file_sha(source) != file_sha(target):
            raise ValueError('Accepted phase record copy failed')
    stages = sorted((p for p in ROOT.iterdir() if p.is_dir() and p.name.startswith('stage_')))
    scratch = [p for p in ROOT.iterdir() if p.is_file() and p.suffix == '.tmp']
    historical = archive_historical_text(stages, scratch)
    progress(f"{len(historical['files'])}份阶段文字/清单/审计文件已压缩归档并逐项回读，候选二进制不复制到技能。", True)
    CASE.mkdir(parents=True)
    for source in source_closure():
        target = CASE / 'sources' / source.name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    for name in ('recycle_kaleido_intermediates_20261205.ps1', 'recycle_only_native.cs', 'prepare_kaleido_closeout_20261205.py'):
        target = CASE / 'sources/closeout' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / 'scripts' / name, target)
    evidence = CASE / 'evidence'
    evidence.mkdir()
    for name in ('punctuation_metrics_audit_2026-12-05_v0.3.8.json', 'independent_readback_2026-12-05_v0.3.8.json', 'generic_zip_verification_2026-12-05_v0.3.8.json', 'skill_tmp_sdf_helper_validation_2026-12-05.json', 'eden_install_2026-12-05_v0.3.8.json'):
        raw = (REPORTS / name).read_bytes()
        target = evidence / (name + '.gz')
        target.write_bytes(gzip.compress(raw, mtime=0))
        if gzip.decompress(target.read_bytes()) != raw:
            raise ValueError('Compressed skill evidence differs')
    shutil.copy2(REPORTS / 'punctuation_comparison_2026-12-05_v0.3.8.png', evidence / 'punctuation-comparison.png')
    ten = REPORTS / 'ten_glyph_spacing_2026-12-04_v0.3.6/ten_glyph_spacing_v0.3.6_116.png'
    if ten.is_file():
        shutil.copy2(ten, evidence / 'ten-glyph-1.16x-proposal.png')
    plan = read_json(stage / 'soft_wrap_applied.json')
    write_json(evidence / 'wrap-review-summary.json', {'title_bound': True, 'runtime_tested': False, 'counts': plan['counts'], 'profiles': plan['profiles'], 'style_evidence': plan['style_evidence'], 'reviewed_examples': [r for r in plan['changed_records'] if r['manual_review'] or r['source_key'] == '161_0011'], 'preserved_exceptions': plan['preserved_exceptions']})
    write_json(evidence / 'accepted-release-summary.json', {**accepted, 'installed_directory': str(install), 'independent_checks': release['independent_package_readback'], 'full_report_directory': str(REPORTS), 'protected_delivery_note': 'Accepted ZIP and install are not part of the cleanup targets.'})
    versions = {}
    for name in ('UnityPy', 'Pillow', 'numpy', 'scipy', 'fonttools', 'spookyhash', 'capstone', 'unicorn'):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = 'not installed'
    write_json(evidence / 'dependency-versions.json', {'python': sys.version, 'packages': versions, 'note': 'Historical environment, not a dependency/version mandate for another game.'})
    archive_files = [{'path': p.relative_to(CASE).as_posix(), 'bytes': p.stat().st_size, 'sha256': file_sha(p)} for p in sorted(CASE.rglob('*')) if p.is_file()]
    archive_manifest = {'schema_version': 1, 'title_bound': True, 'snapshot_execution_policy': 'Historical reference only; hardcoded title paths and superseded policy exist. Do not execute in place.', 'no_game_images_keys_databases_complete_font_atlases_or_release_zips': True, 'later_closeout_receipts': 'closeout/closeout-index.json records post-recycle receipts separately; this initial snapshot manifest is not rewritten.', 'files': archive_files}
    write_json(CASE / 'archive-manifest.json', archive_manifest)
    for entry in archive_files:
        if file_sha(CASE / entry['path']) != entry['sha256']:
            raise ValueError('Skill archive readback failed')
    targets = list(stages) + scratch
    pycache = ROOT / 'scripts/__pycache__'
    if pycache.is_dir():
        targets.append(pycache)
    for folder in ('runtime_check_2026-12-02_v0.3.2', 'runtime_repair_2026-12-02'):
        for name in ('user/load', 'baseline_case_fix', 'user/cache', 'user/shader'):
            path = ROOT / folder / name
            if path.is_dir():
                targets.append(path)
    target_rows = [inventory(p) for p in targets]
    protected_paths = [ROOT / 'reports', ROOT / 'source_unpack', ROOT / '.venv', ROOT.parent / 'work', ROOT.parent / 'README.md', Path(_ptp_config.value('input_25b46af816')), package.parent, install, Path(release['installation']['backup_root'])]
    protected_paths.extend((ROOT / 'scripts').glob('*.py'))
    protected_paths.extend((ROOT / 'scripts').glob('*.ps1'))
    protected_paths.extend((ROOT / 'scripts').glob('*.cs'))
    for folder in ('runtime_check_2026-12-02_v0.3.2', 'runtime_repair_2026-12-02'):
        for name in ('user/keys', 'user/nand', 'user/config', 'user/log', 'eden.exe'):
            path = ROOT / folder / name
            if path.exists():
                protected_paths.append(path)
    protected_hashes = [{'path': str(package), 'sha256': release['sha256']}]
    protected_hashes.extend(({'path': str(install / name), 'sha256': digest} for name, digest in runtime.items()))
    protected_inventory = []
    for path in sorted(package.parent.iterdir()):
        if path.is_file() and 'kaleido' in path.name.casefold():
            stat = path.stat()
            protected_inventory.append({'path': str(path), 'bytes': stat.st_size, 'last_write_ticks': stat.st_mtime_ns // 100 + 621355968000000000})
    gate_paths = [CASE / 'archive-manifest.json', CLOSEOUT / 'historical_stage_text_records.zip', CLOSEOUT / 'historical_stage_text_manifest.json', SKILL / 'references/unity-tmp-sdf-metrics.md', SKILL / 'references/cases/sins-of-kaleido-ns-20261205.md', SKILL / 'scripts/_lib/tmp_sdf_metrics.py', SKILL / 'scripts/test_tmp_sdf_metrics.py']
    gate_paths.extend((CASE / r['path'] for r in archive_files))
    gate_paths.extend((p for p in (CLOSEOUT / 'accepted_stage_records').iterdir() if p.is_file()))
    gate = {'status': 'PASS', 'archive': str(CASE), 'files': [{'path': str(p), 'sha256': file_sha(p)} for p in gate_paths], 'accepted_release_sha256': release['sha256'], 'recycle_permission': 'User explicitly authorized temporary artifact cleanup to the OS Recycle Bin on 2026-12-05.'}
    write_json(CLOSEOUT / 'archive-ready-for-recycle.json', gate)
    allowlist = {'schema_version': 1, 'action': 'os_recycle_only', 'allowed_root': str(ROOT), 'archive_gate': str(CLOSEOUT / 'archive-ready-for-recycle.json'), 'targets': target_rows, 'protected_paths': [str(p.resolve()) for p in protected_paths], 'protected_hashes': protected_hashes, 'protected_inventory': protected_inventory}
    write_json(CLOSEOUT / 'cleanup_allowlist.json', allowlist)
    retention = {'user_accepted_release': accepted, 'keep': [str(p) for p in protected_paths if p.is_dir()], 'retained_private_test_state': 'Old isolated keys, NAND/save state, configuration, logs and emulator binaries are intentionally retained; no secrets are copied into the skill.', 'recycle_targets': len(target_rows), 'recycle_files': sum((r['files'] for r in target_rows)), 'recycle_bytes': sum((r['bytes'] for r in target_rows)), 'historical_records_archive': historical['path'], 'skill_archive': str(CASE), 'unpacked_stage_recovery': 'Historical stages become stale paths after cleanup. Only a future authorized revision may restage retained ZIP resources in a new isolated directory; do not overwrite or restore the accepted installed mod.'}
    write_json(CLOSEOUT / 'retention-map.json', retention)
    progress(f"技能案例归档{len(archive_files)}项已逐项核对；待回收清单{len(target_rows)}个目标、{retention['recycle_files']}个文件、{retention['recycle_bytes']}字节。原始资料、源码、持久证据、成品、当前安装和回退均受保护。", True)
    print(json.dumps({'skill_archive': str(CASE), 'targets': len(target_rows), 'files': retention['recycle_files'], 'bytes': retention['recycle_bytes'], 'gib': retention['recycle_bytes'] / 2 ** 30, 'historical_text_records': len(historical['files']), 'allowlist': str(CLOSEOUT / 'cleanup_allowlist.json')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
