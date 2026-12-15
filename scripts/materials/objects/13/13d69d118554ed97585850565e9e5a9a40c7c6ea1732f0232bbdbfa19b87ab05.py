"""Archive accepted v0.3.10 evidence before explicit recycle-only cleanup.

Does not modify release packages, source inputs or a live game installation.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_50b437fb59 as _ptp_config
import ast
from datetime import datetime, timezone, timedelta
import gzip
import hashlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile
ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / 'reports'
CLOSEOUT = REPORTS / 'closeout_2026-12-05_v0.3.10'
SKILL = Path(_ptp_config.value('input_eb0a479585'))
CASE = SKILL / 'project-cases/sins-of-kaleido-ns-20261205/revision-v0.3.10'
PROGRESS = Path(_ptp_config.value('input_738a45d20e'))
TARGET_NAMES = ['repack_atmosphere_2026-12-05_v0.3.8', 'hardware_startup_audit_2026-12-05', 'nameplate_voice_revision_20261205', 'scripts/__pycache__']

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def digest(data):
    return hashlib.sha256(data).hexdigest()

def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')

def progress(message):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    with PROGRESS.open('a', encoding='utf-8') as stream:
        stream.write(f'\n- {stamp}《sins of KALEIDO》v0.3.10结项：{message}\n')
    print(message, flush=True)

def inventory(path):
    canonical = path.resolve(strict=True)
    assert canonical == path and path != ROOT and path.is_relative_to(ROOT)
    for ancestor in [path, *path.parents]:
        assert not ancestor.lstat().st_file_attributes & 1024, ancestor
    files, directories = ([], 0)
    if path.is_file():
        files = [path]
    else:
        for current, dirs, names in os.walk(path, followlinks=False):
            directories += 1
            for name in dirs + names:
                assert not (Path(current) / name).lstat().st_file_attributes & 1024
            files.extend((Path(current) / name for name in names))
    assert all((p.stat().st_nlink == 1 for p in files))
    return {'path': str(path), 'files': len(files), 'directories': directories, 'bytes': sum((p.stat().st_size for p in files))}

def source_closure():
    names = ['repack_atmosphere_v0_3_8_20261205', 'audit_hardware_resources_20261205', 'probe_and_fix_literal_initialization_20261205', 'package_hardware_init_candidate_v0_3_9_20261205', 'inspect_voice_methods_20261205', 'audit_voice_route_revision_20261205', 'build_voice_native_hooks_20261205', 'probe_voice_routing_20261205', 'build_voice_nameplate_resources_20261205', 'package_voice_nameplate_v0_3_10_20261205']
    found = set()
    while names:
        path = ROOT / 'scripts' / f'{names.pop()}.py'
        if path in found or not path.is_file():
            continue
        found.add(path)
        for node in ast.walk(ast.parse(path.read_text('utf-8-sig'))):
            if isinstance(node, ast.Import):
                candidates = [a.name.split('.')[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                candidates = [node.module.split('.')[0]]
            else:
                continue
            names.extend((n for n in candidates if (ROOT / 'scripts' / f'{n}.py').is_file()))
    return sorted(found)

def main():
    sys.stdout.reconfigure(encoding='utf-8')
    assert not CLOSEOUT.exists() and (not CASE.exists()), 'Reconcile existing closeout instead of blind overwrite.'
    CLOSEOUT.mkdir()
    CASE.mkdir(parents=True)
    release = json.loads((REPORTS / 'voice_nameplate_candidate_2026-12-05_v0.3.10.json').read_text('utf-8'))
    packages = release['packages']
    for item in packages:
        path = Path(item['path'])
        assert path.stat().st_size == item['bytes'] and sha(path) == item['sha256']
    accepted = {'date': '2026-12-05', 'user_statement': '已验收。', 'user_accepted': True, 'agent_runtime_tested': False, 'runtime_test_details_supplied': False, 'scope': 'Delivered v0.3.10 full Atmosphere patch and matching v0.3.9 update; user requested skill archive and OS Recycle Bin cleanup.', 'packages': [{key: p[key] for key in ('path', 'bytes', 'sha256', 'runtime_files', 'update_only')} for p in packages], 'no_release_rename_rebuild_or_install_mutation': True}
    dump(CLOSEOUT / 'user_acceptance.json', accepted)
    delivery = Path(packages[0]['path']).parent
    protected_files = []
    for item in sorted(delivery.iterdir()):
        if 'kaleido' not in item.name.casefold():
            continue
        for path in [item] if item.is_file() else sorted((p for p in item.rglob('*') if p.is_file())):
            st = path.stat()
            protected_files.append({'path': str(path), 'bytes': st.st_size, 'last_write_ticks': st.st_mtime_ns // 100 + 621355968000000000, 'sha256': sha(path)})
    dump(CLOSEOUT / 'protected_delivery_inventory.json', {'files': protected_files, 'no_mutation': True})
    progress(f'已核验两个v0.3.10成品哈希，并记录{len(protected_files)}份历次成品/说明及用户解压副本的保护清单；未改成品。')
    validations = {}
    for script, args in [('test_ips32_patch.py', []), ('test_ips_patch.py', []), ('test_tmp_sdf_metrics.py', [])]:
        completed = subprocess.run([sys.executable, '-X', 'utf8', '-B', str(SKILL / 'scripts' / script), *args], capture_output=True, text=True, encoding='utf-8')
        assert completed.returncode == 0, completed.stderr
        validations[script] = {'status': 'PASS', 'output': completed.stdout + completed.stderr}
    check = subprocess.run([sys.executable, '-X', 'utf8', '-B', str(SKILL.parent / '.system/skill-creator/scripts/quick_validate.py'), str(SKILL)], capture_output=True, text=True, encoding='utf-8')
    assert check.returncode == 0, check.stdout + check.stderr
    validations['skill_frontmatter'] = {'status': 'PASS', 'output': check.stdout, 'windows_encoding_note': 'Use -X utf8: validator reads UTF-8 files with its process-default text encoding.'}
    generic = []
    for filename, manifest, prefixes in [('verify_patch_zip.py', 'patch_manifest.json', []), ('verify_switch_patch_zip.py', 'SHA256SUMS.txt', ['atmosphere/'])]:
        spec = importlib.util.spec_from_file_location(filename[:-3], SKILL / 'scripts' / filename)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for item in packages:
            generic.append(module.verify(Path(item['path']), manifest, prefixes))
    validations['accepted_zip_checks'] = generic
    sys.path.insert(0, str(SKILL / 'scripts'))
    from _lib.ips32_patch import parse_ips32, apply_ips32
    from probe_and_fix_literal_initialization_20261205 import original_image, IPS_MEMBER
    _, image = original_image()
    full = next((Path(item['path']) for item in packages if not item['update_only']))
    with zipfile.ZipFile(full) as archive:
        rebuilt = apply_ips32(bytes(image), parse_ips32(archive.read(IPS_MEMBER)), source_offset_bias=256)
    expected_image_hash = json.loads((ROOT / 'nameplate_voice_revision_20261205/voice_native_build.json').read_text('utf-8'))['candidate_mapped_sha256']
    assert digest(rebuilt) == expected_image_hash
    validations['real_ips32_readback'] = {'status': 'PASS', 'mapped_sha256': digest(rebuilt), 'bias': '0x100, title-loader-specific', 'source_executable_not_copied_to_skill': True}
    dump(CLOSEOUT / 'skill-validation.json', validations)
    progress('新增IPS32工具8项合成测试、原IPS/TMP工具回归、技能格式及两个成品ZIP校验通过；新工具重建实际v0.3.10映像与原报告哈希相同。')
    targets = [ROOT / name for name in TARGET_NAMES if (ROOT / name).exists()]
    target_rows = [inventory(path) for path in targets]
    duplicate_checks = []
    archives = {Path(item['path']).name: Path(item['path']) for item in packages}
    for name in ['sins_of_KALEIDO_简体中文补丁_v0.3.8_2026-12-05_大气层版.zip', 'sins_of_KALEIDO_简体中文补丁_v0.3.9_2026-12-05_大气层启动修复候选.zip', 'sins_of_KALEIDO_简体中文补丁_v0.3.9_2026-12-05_仅IPS启动修复候选.zip']:
        archives[name] = delivery / name
    for target in targets[:3]:
        for staged in target.rglob('*.zip'):
            assert staged.name in archives and sha(staged) == sha(archives[staged.name])
            duplicate_checks.append({'stage': str(staged), 'retained': str(archives[staged.name]), 'sha256': sha(staged)})
    old_full = delivery / 'sins_of_KALEIDO_简体中文补丁_v0.3.9_2026-12-05_大气层启动修复候选.zip'
    with zipfile.ZipFile(old_full) as old_archive, zipfile.ZipFile(full) as archive:
        for stage_root, source_archive in [(ROOT / 'hardware_startup_audit_2026-12-05/payload', old_archive), (ROOT / 'nameplate_voice_revision_20261205/candidate_v0.3.10/romfs', archive)]:
            count = 0
            for path in sorted((p for p in stage_root.rglob('*') if p.is_file())):
                member = 'atmosphere/contents/010090802801A000/romfs/' + path.relative_to(stage_root).as_posix()
                assert sha(path) == digest(source_archive.read(member)), path
                count += 1
            duplicate_checks.append({'stage': str(stage_root), 'retained': str(source_archive.filename), 'exact_members': count})
        for path, source_archive in [(ROOT / 'hardware_startup_audit_2026-12-05/candidate_literal_initialization_fix.ips', old_archive), (ROOT / 'nameplate_voice_revision_20261205/voice_route_candidate.ips', archive)]:
            assert sha(path) == digest(source_archive.read(IPS_MEMBER))
    dump(CLOSEOUT / 'redundant-stage-verification.json', {'status': 'PASS', 'checks': duplicate_checks})
    text_exts = {'.json', '.md', '.txt', '.csv', '.tsv', '.log', '.s', '.py', '.ps1', '.cs', '.toml', '.yaml', '.yml'}
    paths = sorted({p for folder in targets[:3] for p in folder.rglob('*') if p.is_file() and p.suffix.lower() in text_exts})
    text_records = []
    historical = CLOSEOUT / 'historical-native-voice-records.zip'
    with zipfile.ZipFile(historical, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in paths:
            data = path.read_bytes()
            member = path.relative_to(ROOT).as_posix()
            archive.writestr(member, data)
            text_records.append({'path': member, 'bytes': len(data), 'sha256': digest(data)})
    with zipfile.ZipFile(historical) as archive:
        assert archive.testzip() is None and len(archive.namelist()) == len(text_records)
        for item in text_records:
            assert digest(archive.read(item['path'])) == item['sha256']
    dump(CLOSEOUT / 'historical-native-voice-manifest.json', {'path': str(historical), 'sha256': sha(historical), 'files': text_records, 'scope': 'Full dialogue route plan, method maps, disassembly, catalogs/voice inventory and intermediate textual audits; project-private evidence, not generic skill instructions.'})
    archive_records = []

    def snapshot(source, relative, compress=False):
        target = CASE / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        data = source.read_bytes()
        output = gzip.compress(data, mtime=0) if compress else data
        with target.open('xb') as stream:
            stream.write(output)
        assert (gzip.decompress(target.read_bytes()) if compress else target.read_bytes()) == data
        archive_records.append({'source': str(source), 'source_sha256': digest(data), 'path': relative, 'bytes': len(output), 'sha256': digest(output)})
    for path in source_closure():
        snapshot(path, 'sources/' + path.name)
    snapshot(Path(_ptp_config.value('input_70bcfb7428')), 'sources/dependencies/kaleido_native_tables.py')
    for name in ['prepare_native_voice_closeout_20261205.py', 'recycle_native_voice_closeout_20261205.ps1', 'recycle_only_native.cs']:
        snapshot(ROOT / 'scripts' / name, 'sources/closeout/' + name)
    for name in ['voice_route_plan_summary.json', 'voice_native_build.json', 'voice_cpu_probe.json', 'final_zip_voice_cpu_probe.json', 'nameplate_small_revision.json', 'final_zip_resource_readback.json', 'voice_resource_build.json', 'voice_method_inventory.json']:
        snapshot(ROOT / 'nameplate_voice_revision_20261205' / name, 'evidence/' + name + '.gz', True)
    for name in ['literal_initialization_cpu_probe.json', 'literal_pool_reference_gate.json', 'native_loader_audit.json', 'literal_initializer_hook.S', 'literal_initializer_hook_disassembly.txt']:
        snapshot(ROOT / 'hardware_startup_audit_2026-12-05' / name, 'evidence/' + name)
    for name in ['original_field_count_hook.S', 'localized_display_only_hook.S', 'original_field_count_hook_disassembly.txt', 'localized_display_only_hook_disassembly.txt']:
        snapshot(ROOT / 'nameplate_voice_revision_20261205' / name, 'evidence/' + name)
    for name in ['voice_nameplate_candidate_2026-12-05_v0.3.10.json', '缺陷修复台账_2026-12-05_v0.3.10.json']:
        snapshot(REPORTS / name, 'evidence/' + name)
    snapshot(CLOSEOUT / 'user_acceptance.json', 'evidence/user_acceptance.json')
    snapshot(CLOSEOUT / 'skill-validation.json', 'evidence/skill-validation.json')
    resource = json.loads((ROOT / 'hardware_startup_audit_2026-12-05/unity_resource_comparison.json').read_text('utf-8'))
    dump(CASE / 'evidence/resource-comparison-summary.json', {'summary': resource['summary'], 'aggregate_texture_bytes_are_not_peak_memory': True, 'full_evidence_project_archive': str(historical), 'font_resources_preserved_in_native_voice_revisions': True})
    versions = {}
    for package in ['UnityPy', 'capstone', 'unicorn', 'keystone-engine', 'lz4', 'spookyhash', 'Pillow', 'numpy', 'fonttools']:
        try:
            versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            versions[package] = 'not installed'
    dump(CASE / 'evidence/dependency-versions.json', {'python': sys.version, 'packages': versions, 'not_a_universal_version_requirement': True})
    for path in [CASE / 'evidence/resource-comparison-summary.json', CASE / 'evidence/dependency-versions.json']:
        archive_records.append({'path': path.relative_to(CASE).as_posix(), 'bytes': path.stat().st_size, 'sha256': sha(path)})
    dump(CASE / 'archive-manifest.json', {'schema_version': 1, 'title_bound': True, 'historical_source_snapshots_do_not_execute_in_place': True, 'original_inputs_releases_full_dialogue_plans_not_copied': True, 'closeout_receipts_indexed_separately': 'closeout/closeout-index.json', 'files': archive_records})
    for entry in archive_records:
        assert sha(CASE / entry['path']) == entry['sha256']
    progress(f'已逐项回读归档：{len(archive_records)}份技能源码/证据；{len(text_records)}份完整计划/映射/审计文字留在持久项目压缩档。临时二进制已与保留成品逐项核对。')
    import re
    checked_links = 0
    link_sources = [SKILL / 'SKILL.md', *[SKILL / 'references' / name for name in ['dialogue-voice-key-separation.md', 'il2cpp-native-literal-initialization.md', 'native-system-text.md', 'shared-text-pools-and-atlas-mapping.md', 'executable-patches-and-rendered-metrics.md', 'unity-tmp-sdf-metrics.md', 'reusable-assets.md', 'cases/sins-of-kaleido-ns-20261205.md']]]
    for path in link_sources:
        for target in re.findall('\\]\\(([^)]+)\\)', path.read_text('utf-8')):
            if '://' in target or target.startswith('#'):
                continue
            relative = target.split('#')[0]
            assert (path.parent / relative).exists(), (path, target)
            checked_links += 1
    dump(CLOSEOUT / 'reference-link-validation.json', {'status': 'PASS', 'local_links_checked': checked_links})
    protected_paths = [REPORTS, ROOT / 'source_unpack', ROOT / '.venv', ROOT.parent / 'work', ROOT.parent / 'README.md', SKILL, Path(_ptp_config.value('input_f66f5bce06')), delivery, ROOT / 'runtime_check_2026-12-02_v0.3.2', ROOT / 'runtime_repair_2026-12-02']
    protected_paths.extend((p for p in (ROOT / 'scripts').iterdir() if p.is_file()))
    gate_files = [CASE / 'archive-manifest.json', historical, CLOSEOUT / 'historical-native-voice-manifest.json', CLOSEOUT / 'skill-validation.json', CLOSEOUT / 'reference-link-validation.json', *link_sources, SKILL / 'scripts/_lib/ips32_patch.py', SKILL / 'scripts/test_ips32_patch.py', *[CASE / item['path'] for item in archive_records]]
    dump(CLOSEOUT / 'archive-ready-for-recycle.json', {'status': 'PASS', 'files': [{'path': str(path), 'sha256': sha(path)} for path in gate_files]})
    dump(CLOSEOUT / 'cleanup_allowlist.json', {'schema_version': 1, 'action': 'os_recycle_only', 'allowed_root': str(ROOT), 'archive_gate': str(CLOSEOUT / 'archive-ready-for-recycle.json'), 'targets': target_rows, 'protected_paths': [str(p) for p in protected_paths], 'protected_hashes': [{'path': item['path'], 'sha256': item['sha256']} for item in protected_files], 'protected_inventory': []})
    dump(CLOSEOUT / 'retention-map.json', {'user_accepted': accepted, 'keep': [str(p) for p in protected_paths], 'historical_records': str(historical), 'skill_archive': str(CASE), 'cleanup_targets': target_rows, 'retained_reports_have_historical_paths': True, 'recovery': 'For a future authorized revision, stage retained full ZIPs in a NEW isolated directory. Read historical plans from the durable archive; never restore originals over the accepted patch. All source inputs, scripts and .venv remain.'})
    progress(f"归档门禁已通过。拟移入回收站{len(target_rows)}个明确目标，共{sum((x['files'] for x in target_rows))}文件/{sum((x['bytes'] for x in target_rows))}字节；下一步只调用系统回收站并核验回执。")
    print(json.dumps({'status': 'READY_FOR_RECYCLE_PLAN', 'closeout': str(CLOSEOUT), 'skill_archive_files': len(archive_records), 'historical_text_files': len(text_records), 'targets': target_rows}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
