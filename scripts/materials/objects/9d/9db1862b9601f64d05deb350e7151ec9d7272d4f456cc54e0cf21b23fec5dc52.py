"""Package a full Atmosphere candidate and an IPS-only update, with readback."""
import _ptp_source_config_50b437fb59 as _ptp_config
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import zipfile
ROOT = Path(_ptp_config.value('input_e5ba0bb864'))
AUDIT = ROOT / 'hardware_startup_audit_2026-12-05'
STAGE = AUDIT / 'release_candidate_v0.3.9'
DELIVERY = Path(_ptp_config.value('input_a3fa7d09c5'))
SOURCE = DELIVERY / 'sins_of_KALEIDO_简体中文补丁_v0.3.8_2026-12-05_大气层版.zip'
SOURCE_SHA = '08f5c1fc3d7beb5d1b5b3d35fcd3dbc5bb59ff84c7152a1a1fab5b4a2934dd3f'
FULL_NAME = 'sins_of_KALEIDO_简体中文补丁_v0.3.9_2026-12-05_大气层启动修复候选.zip'
UPDATE_NAME = 'sins_of_KALEIDO_简体中文补丁_v0.3.9_2026-12-05_仅IPS启动修复候选.zip'
IPS_PATH = 'atmosphere/exefs_patches/sins-of-kaleido-zh-cn/AEF1FB44A4223FBA3CC364199CE3AA67.ips'
SKILL = Path(_ptp_config.value('input_6f617a653f'))
PROGRESS = Path(_ptp_config.value('input_af7d71bf71'))

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')

def stamp():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')

def progress(message):
    with PROGRESS.open('a', encoding='utf-8') as stream:
        stream.write(f'\n- {stamp()}《sins of KALEIDO》启动修复候选：{message}\n')
    print(message, flush=True)

def readme(update_only=False):
    scope = '本包只有1份IPS程序补丁，必须先安装v0.3.8完整大气层版，不能单独使用。' if update_only else '本包包含89份RomFS资源及1份修正后的IPS程序补丁，无需叠加旧完整包。'
    return f"《sins of KALEIDO》v0.3.9 大气层启动修复候选（2026-12-05）\n\n这是待Switch实机复测的候选，尚不能视为已确认可运行的正式版。\n{scope}{_ptp_config.value('text_data_399698fbab')}"

def add_bytes(archive, name, data, files):
    archive.writestr(name, data)
    files.append({'path': name, 'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()})

def copy_member(source, archive, name, files):
    hasher, size = (hashlib.sha256(), 0)
    with source.open(name) as original, archive.open(name, 'w', force_zip64=True) as target:
        while (block := original.read(1024 * 1024)):
            target.write(block)
            hasher.update(block)
            size += len(block)
    files.append({'path': name, 'size': size, 'sha256': hasher.hexdigest()})

def main():
    assert sha(SOURCE) == SOURCE_SHA
    assert not STAGE.exists()
    assert not any(((DELIVERY / name).exists() for name in (FULL_NAME, UPDATE_NAME)))
    STAGE.mkdir()
    probe = json.loads((AUDIT / 'literal_initialization_cpu_probe.json').read_text(encoding='utf-8'))
    assert probe['status'] == 'PASS'
    ips = (AUDIT / 'candidate_literal_initialization_fix.ips').read_bytes()
    assert hashlib.sha256(ips).hexdigest() == probe['candidate_ips_sha256']
    resources = json.loads((AUDIT / 'unity_resource_comparison.json').read_text(encoding='utf-8'))
    diagnosis = {'source_package': SOURCE.name, 'source_package_sha256': SOURCE_SHA, 'user_reported_switch_failure': 'Error before reaching title screen', 'source_hardware_runtime_status': 'USER_REPORTED_FAILED', 'no_emulator_configuration_files_in_90_runtime_payloads': True, 'unity_original_comparison': resources['summary'], 'texture_sum_is_inventory_not_peak_runtime_memory': True, 'confirmed_native_defect': probe['negative_control'], 'historical_eden_log_setting': {'cpuopt_ignore_memory_aborts': True, 'memory_layout': '4 GB', 'evidence': 'runtime_v0.3.2_pre_rerun_2026-12-02_eden_log.txt', 'historical_not_current_switch_evidence': True}, 'root_cause_of_current_device_failure_not_exclusive_without_report': True, 'retained_original_sources_sufficient_no_recycle_restore_needed': True, 'runtime_tested': False, 'dependency_versions': {name: importlib.metadata.version(name) for name in ['unicorn', 'keystone-engine', 'UnityPy']}}
    packages = []
    with zipfile.ZipFile(SOURCE) as source:
        source_manifest = json.loads(source.read('patch_manifest.json').decode('utf-8'))
        expected_runtime = {entry['path']: entry for entry in source_manifest['runtime_payloads']}
        for update_only, filename in [(True, UPDATE_NAME), (False, FULL_NAME)]:
            candidate = STAGE / filename
            files = []
            with zipfile.ZipFile(candidate, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
                if not update_only:
                    for name in source.namelist():
                        if name.startswith('atmosphere/') and name != IPS_PATH or name.startswith('docs/source-eden-v0.3.8/'):
                            copy_member(source, archive, name, files)
                add_bytes(archive, IPS_PATH, ips, files)
                runtime = [item for item in files if item['path'].startswith('atmosphere/')]
                assert len(runtime) == (1 if update_only else 90)
                add_bytes(archive, 'README_安装说明.txt', readme(update_only).replace('\n', '\r\n').encode('utf-8-sig'), files)
                add_bytes(archive, 'SHA256SUMS.txt', ('\n'.join((f"{entry['sha256']}  {entry['path']}" for entry in sorted(runtime, key=lambda value: value['path']))) + '\n').encode('utf-8'), files)
                add_bytes(archive, 'docs/独立CPU验证.json', encoded(probe), files)
                add_bytes(archive, 'docs/兼容性排查摘要.json', encoded(diagnosis), files)
                manifest = {'schema_version': 1, 'game_title': source_manifest['game_title'], 'patch_version': '0.3.9', 'candidate': True, 'status': 'STATIC_AND_ISOLATED_CPU_PASS_PENDING_SWITCH_RETEST', 'package_kind': 'ips_only_update_requires_v0.3.8_full' if update_only else 'complete_atmosphere_overlay', 'title_id': '010090802801A000', 'build_id': 'AEF1FB44A4223FBA3CC364199CE3AA67', 'supported_game': source_manifest['supported_game'], 'source_release': {'filename': SOURCE.name, 'sha256': SOURCE_SHA, 'user_reported_switch_failure': True}, 'runtime_payloads': runtime, 'files': files, 'all_89_romfs_payloads_unchanged': True, 'code_delta_from_v0.3.8': {'entry': '0x55fdf0', 'entry_bytes': 4, 'cave_start': '0x53de800', 'cave_bytes': 212, 'guard': '0x6b64690', 'guard_initial_value_unchanged_zero': True, 'all_existing_strings_tokens_selectors_and_metadata_preserved': True}, 'runtime_tested': False, 'switch_retest_required': True, 'required_source_full_package_sha256': SOURCE_SHA if update_only else None, 'created_at': stamp()}
                archive.writestr('patch_manifest.json', encoded(manifest))
            verifier_results = []
            for tool, arguments in [('verify_patch_zip.py', ['--manifest-member', 'patch_manifest.json']), ('verify_switch_patch_zip.py', [])]:
                completed = subprocess.run([sys.executable, '-X', 'utf8', '-B', str(SKILL / 'scripts' / tool), str(candidate), *arguments], capture_output=True, text=True, encoding='utf-8', check=True)
                verifier_results.append(json.loads(completed.stdout))
            with zipfile.ZipFile(candidate) as archive:
                assert archive.read(IPS_PATH) == ips
                actual_runtime = {name for name in archive.namelist() if name.startswith('atmosphere/')}
                assert actual_runtime == ({IPS_PATH} if update_only else set(expected_runtime))
                if not update_only:
                    for name in sorted(actual_runtime - {IPS_PATH}):
                        assert hashlib.sha256(archive.read(name)).hexdigest() == expected_runtime[name]['sha256'], name
            packages.append({'filename': filename, 'stage': str(candidate), 'bytes': candidate.stat().st_size, 'sha256': sha(candidate), 'runtime_files': len(runtime), 'generic_verifiers': verifier_results, 'update_only': update_only})
            progress(f"{('仅IPS包' if update_only else '完整包')}候选生成并完成ZIP/清单/来源逐项回读，准备包内原生CPU复核；尚未实机验证。")
    module_spec = importlib.util.spec_from_file_location('kaleido_literal_probe', ROOT / 'scripts/probe_and_fix_literal_initialization_20261205.py')
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    raw, original = module.original_image()
    with zipfile.ZipFile(STAGE / FULL_NAME) as archive:
        packaged_ips = archive.read(IPS_PATH)
        metadata = archive.read('atmosphere/contents/010090802801A000/romfs/Data/Managed/Metadata/global-metadata.dat')
    reconstructed = module.apply_patch(original, module.parse_patch(packaged_ips))
    assert module.sha(reconstructed) == probe['candidate_mapped_sha256']
    original_word = struct.unpack_from('<I', original, module.LOAD_SITE)[0]
    original_slot = struct.unpack_from('<Q', original, 116400128 + (original_word >> 10 & 4095) * 8)[0]
    cpu = module.Probe(raw, original, reconstructed, metadata, base=519691042816)
    cpu.initialize(original_slot)
    assert cpu.qword(module.GUARD) == 1
    with zipfile.ZipFile(SOURCE) as archive:
        old_image = module.apply_patch(original, module.parse_patch(archive.read(IPS_PATH)))
    resolved = 0
    for address in range(module.POOL_START, module.GUARD, 8):
        token = struct.unpack_from('<Q', old_image, address)[0]
        if token:
            assert cpu.objects[cpu.qword(address)] == cpu.text((token & 536870911) >> 1)
            resolved += 1
    assert resolved == 474 and cpu.load_actual_callsite() in cpu.objects
    del cpu
    assert sha(SOURCE) == SOURCE_SHA
    for package in packages:
        destination = DELIVERY / package['filename']
        with Path(package['stage']).open('rb') as original_file, destination.open('xb') as target:
            shutil.copyfileobj(original_file, target, length=8 * 1024 * 1024)
        assert sha(destination) == package['sha256']
        package['path'] = str(destination)
        (DELIVERY / f"{package['filename']}.sha256.txt").write_text(f"{package['sha256']}  {package['filename']}\n", encoding='utf-8')
        (DELIVERY / f"{Path(package['filename']).stem}.说明.txt").write_text(readme(package['update_only']) + f"\nZIP SHA-256：{package['sha256']}\n", encoding='utf-8-sig')
    report = {'status': 'CANDIDATE_STATIC_AND_CPU_PASS_PENDING_SWITCH_RETEST', 'time': stamp(), 'packages': packages, 'source_package_preserved': True, 'source_package_sha256': SOURCE_SHA, 'all_89_romfs_files_unchanged': True, 'final_full_zip_cpu_load_base': '0x7900000000', 'final_full_zip_all_474_literal_slots_resolved': True, 'candidate_ips_sha256': probe['candidate_ips_sha256'], 'runtime_tested': False, 'switch_crash_report_and_actual_build_id_not_yet_supplied': True, 'recycle_restore_performed': False, 'source_workspace_retained_inputs_sufficed': True}
    path = ROOT / 'reports/hardware_startup_candidate_2026-12-05_v0.3.9.json'
    assert not path.exists()
    path.write_bytes(encoded(report))
    (STAGE / 'release-verification.json').write_bytes(encoded(report))
    progress('v0.3.9两个候选包已交付；完整包实际IPS在第三加载基址下的474槽位及实际读取指令复核通过。原包保留，等待Switch实机复测/错误报告。')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
