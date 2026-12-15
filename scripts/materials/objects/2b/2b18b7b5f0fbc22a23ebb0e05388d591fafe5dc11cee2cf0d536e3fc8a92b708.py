"""Archive this accepted title and prepare a strictly scoped recycle allowlist."""
import _ptp_source_config_2fa65da9ae as _ptp_config
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import zipfile
WORK = Path(_ptp_config.value('input_e79a598f23'))
SKILL = Path(_ptp_config.value('input_827e0fac9a'))
CASE = SKILL / 'project-cases/kamigami-unite-ns-20261206'
DURABLE = Path(_ptp_config.value('input_9cbde0f3a9'))
HERE = Path(__file__).resolve().parent
PROGRESS = Path(_ptp_config.value('input_b9584ebf24'))
SHARED_FONT = Path(_ptp_config.value('input_31f90b8a78'))

def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')

def sha(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()

def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def progress(text):
    message = f'\n- {now()} 神々の悪戯 Unite Edition验收归档：{text}\n'
    for path in (HERE / '进度.md', PROGRESS):
        with path.open('a', encoding='utf-8') as target:
            target.write(message)
    print(text, flush=True)

def copy_verified(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        assert sha(source) == sha(destination), destination
    else:
        shutil.copy2(source, destination)
    assert sha(source) == sha(destination)
    return {'path': str(destination), 'bytes': destination.stat().st_size, 'sha256': sha(destination)}

def file_record(path):
    info = path.stat()
    return {'path': str(path), 'bytes': info.st_size, 'sha256': sha(path), 'last_write_ns': info.st_mtime_ns}

def inventory(path):
    path = path.resolve(strict=True)
    for ancestor in (path, *path.parents):
        assert not ancestor.lstat().st_file_attributes & 1024, ancestor
    files, directories = ([], [])
    if path.is_file():
        assert path.stat().st_nlink == 1, path
        files.append({'relative': '.', **file_record(path)})
    else:
        for root, children, names in os.walk(path, followlinks=False):
            folder = Path(root)
            directories.append(folder.relative_to(path).as_posix())
            for name in children + names:
                item = folder / name
                info = item.lstat()
                assert not info.st_file_attributes & 1024, item
                if item.is_file():
                    assert info.st_nlink == 1, item
                    assert stat.S_ISREG(info.st_mode), item
            for name in sorted(names):
                item = folder / name
                files.append({'relative': item.relative_to(path).as_posix(), **file_record(item)})
    return {'path': str(path), 'files': len(files), 'directories': len(directories), 'bytes': sum((r['bytes'] for r in files)), 'entries': files, 'directory_paths': sorted(directories)}

def main():
    assert not (HERE / 'archive-gate.json').exists(), 'Archive is already sealed; inspect it instead'
    release = read(WORK / 'reports/release_identity.json')
    verification = read(WORK / 'reports/final_package_verification.json')
    install = read(WORK / 'reports/eden_installation_v1.1.2.json')
    package = Path(release['path'])
    assert sha(package) == release['sha256'] == verification['package_sha256']
    assert all(verification['checks'].values())
    CASE.mkdir(parents=True, exist_ok=True)
    acceptance = {'accepted_at': now(), 'user_accepted': True, 'agent_runtime_tested': False, 'acceptance_evidence': '用户明确表示“已验收”并要求先归档后回收；未推断设备或测试画面', 'package': file_record(package), 'installation': install}
    if (CASE / 'evidence/acceptance.json').exists():
        acceptance = read(CASE / 'evidence/acceptance.json')
        assert acceptance['package']['sha256'] == release['sha256']
    dump(HERE / 'acceptance.json', acceptance)
    copy_verified(HERE / 'acceptance.json', CASE / 'evidence/acceptance.json')
    for name in ('release_identity.json', 'final_package_verification.json', 'final_delivery_documents.json', 'eden_installation_v1.1.2.json', 'source_identity.json', 'program_identity.json', 'font_production.json', 'font_stream_contracts.json', 'final_font_repertoire_audit.json', 'font_user_neo_zhisong_bold_20261206.json', 'wrap_stats_final.json', 'wrap_unresolved_final.json', 'late_layout_review.json', 'late_phrase_overrides.json', 'late_wording_corrections.json', 'late_translation_merge.json', 'late_controller_audit.json', 'late_monologue_components.json', 'dynamic_font_readback_diagnosis.json', 'v1.1.1_package_verification.json'):
        copy_verified(WORK / 'reports' / name, CASE / 'evidence' / name)
    preview_root = WORK / 'preview/user_neo_zhisong_bold_20261206_v2'
    copy_verified(preview_root / '原版_常规_加粗_实际字库十字对比.png', CASE / 'preview/原版_常规_加粗_实际字库十字对比.png')
    fonts = []
    for source in sorted((preview_root / 'font').iterdir()):
        if source.is_file():
            fonts.append(copy_verified(source, SHARED_FONT / source.name))
            if source.suffix.lower() != '.ttf':
                copy_verified(source, CASE / 'font-notices' / source.name)
    assert sha(SHARED_FONT / 'KamigamiSerif-Medium.ttf') == '1d3d5733bf48cdcf6693f520367f29029c4aff9733d9e21f41d5263ab50c6c25'
    for name in ('说明.txt', 'LICENSE'):
        copy_verified(WORK / 'database' / name, CASE / 'translation-notices' / name)
    sources = []
    for source in sorted((WORK / 'scripts').glob('*.py')):
        sources.append(copy_verified(source, CASE / 'sources/revision' / source.name))
    root_tools = WORK.parent / 'tools'
    for source in sorted(root_tools.glob('*kamigami*.py')):
        sources.append(copy_verified(source, CASE / 'sources/prior-tools' / source.name))
    extraction = Path(_ptp_config.value('input_387d46c33a'))
    for name in ('kamigami_scr_extract.py', 'nsp_nca_romfs.py'):
        sources.append(copy_verified(extraction / name, CASE / 'sources/imports' / name))
    statuses = {'warning': 'Historical snapshots, not directly runnable universal builders; no automatic rebuild/install on closeout.', 'retained_shared_font': str(SHARED_FONT), 'native_recovery': 'Generated DummyDll schemas are reproducible from original metadata/NSO with the retained dump tooling; game DLLs/NSO are not embedded in the skill.', 'current': ['reflow_release.py plus wrap_review_decisions.py (v5 terminal-punctuation fix)', 'finish_han_supplements.py then finish_latin_supplements.py (field ledger v2)', 'build_packaged_fonts.py (release_payload_v2 to v3,8038 static chars)', 'package_release.py and verify_release.py (v1.1.2)', 'install_eden_release.py (authorization-specific installation snapshot)'], 'obsolete': ['build_final_fonts.py (only8035-character earlier corpus)', 'font_built/frozen/final_text/reflowed_v1-v4/release_payload_v1-v2 as final build inputs', 'prior-tools/build_kamigami_patch.py full build path; only its SDF helper was reused'], 'source_files': sources}
    dump(CASE / 'sources/source-status.json', statuses)
    versions = {'python': sys.version, 'packages': {}, 'local_dependencies': {}}
    for name in ('UnityPy', 'Pillow', 'fonttools', 'numpy', 'scipy', 'capstone'):
        try:
            versions['packages'][name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions['packages'][name] = 'not present in base environment'
    for directory in sorted((WORK / 'dependencies').glob('*.dist-info')):
        metadata = directory / 'METADATA'
        versions['local_dependencies'][directory.name] = metadata.read_text(encoding='utf-8').split('\n\n', 1)[0] if metadata.exists() else 'metadata unavailable'
    dump(CASE / 'evidence/dependency-versions.json', versions)
    copy_verified(WORK / '进度.md', DURABLE / '制作与安装进度_验收存档.md')
    progress(f'批准字体及IPA许可已保存到共享字体；已归档{len(sources)}份历史源码，开始封存完整译文/排版台账与原生分析。')
    bundle = DURABLE / '完整文本与构建审计_验收归档.zip'
    members = []
    inputs = [(p, 'reports/' + p.relative_to(WORK / 'reports').as_posix()) for p in sorted((WORK / 'reports').rglob('*')) if p.is_file()]
    inputs += [(p, 'sources/' + p.relative_to(CASE / 'sources').as_posix()) for p in sorted((CASE / 'sources').rglob('*')) if p.is_file()]
    inputs += [(p, 'native-analysis/' + p.relative_to(WORK / 'native').as_posix()) for p in sorted((WORK / 'native').rglob('*')) if p.is_file() and p.suffix.lower() in ('.cs', '.h', '.json', '.txt')]
    inputs += [(p, 'preview/' + p.relative_to(WORK / 'preview').as_posix()) for p in sorted((WORK / 'preview').rglob('*')) if p.is_file() and p.suffix.lower() in ('.json', '.md', '.txt', '.png')]
    inputs.append((WORK / '进度.md', '制作与安装进度.md'))
    if not bundle.exists():
        with zipfile.ZipFile(bundle, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for source, name in inputs:
                raw = source.read_bytes()
                archive.writestr(name, raw)
                members.append({'member': name, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
    else:
        for source, name in inputs:
            members.append({'member': name, 'bytes': source.stat().st_size, 'sha256': sha(source)})
    with zipfile.ZipFile(bundle) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == len(set(archive.namelist())) == len(members)
        for row in members:
            raw = archive.read(row['member'])
            assert len(raw) == row['bytes'] and hashlib.sha256(raw).hexdigest() == row['sha256']
    archive_record = {**file_record(bundle), 'members': members, 'crc_and_every_member_hash_verified': True}
    dump(DURABLE / '完整文本与构建审计_成员清单.json', archive_record)
    compact = {'fields': 6753, 'unclassified_kana': 0, 'fixed_width_overflow': 0, 'same_form_han_preserved': 316, 'final_field_ledger': 3517, 'direct_monologue_entries': 96, 'credit_assets': 52, 'final_static_glyphs': 8038, 'visible_character_kinds': 3854, 'full_archive': {key: archive_record[key] for key in ('path', 'bytes', 'sha256')}, 'final_proof': str(DURABLE / 'v1.1.2_交付证据')}
    dump(CASE / 'evidence/final-scope-summary.json', compact)
    identities = read(WORK / 'reports/source_identity.json')
    protected = []
    unavailable_inputs = []
    for label in ('original_nsp', 'baseline_patch', 'translation_archive'):
        row = identities[label]
        path = Path(row['path'])
        if not path.is_file():
            unavailable_inputs.append({'label': label, **row, 'status': 'not_present_at_recorded_path; no search or restoration performed'})
            continue
        record = file_record(path)
        assert record['sha256'] == row['sha256'], label
        protected.append(record)
    for path in (package, package.with_suffix('.验收报告.md'), package.with_suffix('.zip.sha256')):
        protected.append(file_record(path))
    active_root = Path(install['mod_directory'])
    for row in install['files']:
        path = active_root / row['relative']
        record = file_record(path)
        assert record['sha256'] == row['sha256'] and record['bytes'] == row['bytes']
        protected.append(record)
    source_font = SHARED_FONT.parent / 'LXGWNeoZhiSong-v1.071.ttf'
    protected.append(file_record(source_font))
    protected.extend((file_record(Path(row['path'])) for row in fonts))
    retained_source = None
    if unavailable_inputs:
        retained_source = DURABLE / '原版取证与重建输入_保留.zip'
        raw_inputs = [(p, 'original/' + p.relative_to(WORK / 'original').as_posix()) for p in sorted((WORK / 'original').rglob('*')) if p.is_file()]
        raw_inputs += [(p, 'native/' + p.relative_to(WORK / 'native').as_posix()) for p in sorted((WORK / 'native').rglob('*')) if p.is_file() and p.suffix.lower() not in ('.cs', '.h', '.json', '.txt')]
        source_members = []
        if not retained_source.exists():
            with zipfile.ZipFile(retained_source, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
                for path, name in raw_inputs:
                    raw = path.read_bytes()
                    archive.writestr(name, raw)
                    source_members.append({'member': name, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
        else:
            source_members = [{'member': name, 'bytes': path.stat().st_size, 'sha256': sha(path)} for path, name in raw_inputs]
        with zipfile.ZipFile(retained_source) as archive:
            assert archive.testzip() is None and len(archive.namelist()) == len(set(archive.namelist())) == len(source_members)
            for row in source_members:
                raw = archive.read(row['member'])
                assert len(raw) == row['bytes'] and hashlib.sha256(raw).hexdigest() == row['sha256']
        dump(DURABLE / '原版取证与重建输入_成员清单.json', {**file_record(retained_source), 'members': source_members, 'reason': 'Original NSP not present at historical path; preserve unique extracted source evidence before recycling work copies.', 'scope': 'Private project evidence only; never embed this archive in the skill or distribute as a patch.'})
        progress('原始NSP不在历史路径；原版七项资源与原生分析/类型恢复输入已独立封存并逐成员核验，不重建或搜索用户已移走的NSP。')
    dump(HERE / 'protected-artifacts.json', {'files': protected, 'user_accepted': True, 'agent_runtime_tested': False, 'unavailable_historical_inputs': unavailable_inputs, 'retained_extracted_source_archive': str(retained_source) if retained_source else None})
    candidates = [package.parent / f'神々の悪戯_Unite_Edition_NS_v{version}_补译排版_霞鹜新致宋加粗_20261206.zip' for version in ('1.1.0', '1.1.1')]
    candidate_records = [file_record(path) for path in candidates]
    dump(HERE / 'superseded-candidates.json', {'v1.1.0': {'status': 'failed lone terminal exclamation check; fixed by v5', **candidate_records[0]}, 'v1.1.1': {'status': 'payload checks passed; superseded documentation/verifier by v1.1.2', **candidate_records[1]}})
    inventories = [inventory(WORK)] + [inventory(p) for p in candidates]
    dump(HERE / 'workspace-inventory.json', inventories)
    roots = [str(WORK), *(str(p) for p in candidates)]
    targets = [{key: row[key] for key in ('path', 'files', 'directories', 'bytes')} for row in inventories]
    protected_paths = [str(WORK.parent / '提取结果'), str(WORK.parent / '_shared'), str(WORK.parent / 'tools'), str(WORK.parent / '_tmp_digit_py'), str(DURABLE), str(SKILL), str(active_root)]
    protected_paths.extend((row['path'] for row in protected))
    gates = []
    for path in sorted(CASE.rglob('*')):
        if path.is_file():
            gates.append({'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha(path)})
    for path in (bundle, DURABLE / '完整文本与构建审计_成员清单.json', HERE / 'protected-artifacts.json', HERE / 'workspace-inventory.json', HERE / 'acceptance.json'):
        gates.append({'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha(path)})
    if retained_source:
        for path in (retained_source, DURABLE / '原版取证与重建输入_成员清单.json'):
            gates.append({'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha(path)})
    dump(HERE / 'archive-gate.json', {'status': 'PASS', 'time': now(), 'files': gates, 'complete_member_readback': True})
    dump(HERE / 'cleanup-manifest.json', {'schema_version': 1, 'action': 'os_recycle_only', 'allowed_roots': roots, 'archive_gate': str(HERE / 'archive-gate.json'), 'protected_hashes': protected, 'protected_inventory': [], 'protected_paths': protected_paths, 'targets': targets, 'workspace_inventory': str(HERE / 'workspace-inventory.json'), 'workspace_inventory_sha256': sha(HERE / 'workspace-inventory.json'), 'note': 'Only the accepted title workspace and two superseded candidates; accepted release and Eden install retained.'})
    progress(f"完整审计ZIP已逐成员CRC/哈希回读；待回收{len(targets)}批、{sum((r['files'] for r in targets))}个文件、{sum((r['bytes'] for r in targets))}字节。成品、安装文件、原始输入及归档哈希已冻结，尚未执行回收。")
    print(json.dumps({'case': str(CASE), 'archive': str(bundle), 'targets': targets}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
