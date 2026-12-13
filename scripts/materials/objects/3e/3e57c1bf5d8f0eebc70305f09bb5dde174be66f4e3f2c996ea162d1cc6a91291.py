"""Versioned Atmosphere full/update packages, with independent packaged readback."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_50b437fb59 as _ptp_config
import gc
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import struct
import sys
import zipfile
from audit_voice_route_revision_20261205 import progress, dump, digest, load_script
from audit_addressables_crc_v2 import find_bundle_records, load_unityfs_payload
from build_switch_release_v8_final import unity_hash
from build_voice_native_hooks_20261205 import BASELINE, IPS_MEMBER
from probe_and_fix_literal_initialization_20261205 import Probe, original_image, parse_patch, apply_patch, POOL_START, GUARD, LOAD_SITE
from probe_voice_routing_20261205 import verify as verify_voice
from redirect_static_native_literals import literals
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'nameplate_voice_revision_20261205'
STAGE = WORK / 'candidate_v0.3.10'
DELIVERY = Path(_ptp_config.value('input_0917cab392'))
ROMFS = 'atmosphere/contents/010090802801A000/romfs/'
META = ROMFS + 'Data/Managed/Metadata/global-metadata.dat'
CAT = ROMFS + 'Data/StreamingAssets/aa/catalog.bin'
BASELINE_SHA = '4a0d44193bd1162b2e6161aa2aaccd52df47981ad5a7a430beabea866f253822'
FULL = 'sins_of_KALEIDO_简体中文补丁_v0.3.10_2026-12-05_大气层语音名札修复候选.zip'
UPDATE = 'sins_of_KALEIDO_简体中文补丁_v0.3.10_2026-12-05_覆盖v0.3.9语音名札修复候选.zip'
SKILL = Path(_ptp_config.value('input_103b5cd6a3'))

def file_hash(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')

def readme(update=False):
    scope = '这是覆盖更新包，必须已安装v0.3.9完整大气层版。包含43份配套修改文件，不能只取IPS或个别剧本使用。' if update else '这是完整大气层汉化覆盖包，共90份运行文件（89份RomFS和1份IPS），无需先装旧版。'
    return f"《sins of KALEIDO》v0.3.10 语音与名札修复候选（2026-12-05）\n\n{scope}{_ptp_config.value('text_data_5f0b03001a')}"

def add_bytes(archive, name, data, files):
    archive.writestr(name, data)
    files.append({'path': name, 'size': len(data), 'sha256': digest(data)})

def add_source(archive, source, name, files, output_name=None):
    output_name = output_name or name
    hasher, size = (hashlib.sha256(), 0)
    with source.open(name) as original, archive.open(output_name, 'w', force_zip64=True) as target:
        while (block := original.read(1024 * 1024)):
            target.write(block)
            hasher.update(block)
            size += len(block)
    files.append({'path': output_name, 'size': size, 'sha256': hasher.hexdigest()})

def generic_verifiers(path):
    results = []
    for filename, arguments in [('verify_patch_zip.py', ('patch_manifest.json', [])), ('verify_switch_patch_zip.py', ('SHA256SUMS.txt', ['atmosphere/']))]:
        spec = importlib.util.spec_from_file_location(filename[:-3], SKILL / 'scripts' / filename)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        results.append(module.verify(path, *arguments))
    return results

def startup_probe(raw, original, baseline_image, candidate, metadata, base):
    word = struct.unpack_from('<I', original, LOAD_SITE)[0]
    slot = struct.unpack_from('<Q', original, 116400128 + (word >> 10 & 4095) * 8)[0]
    cpu = Probe(raw, original, candidate, metadata, base)
    result = cpu.initialize(slot)
    assert result in cpu.objects and cpu.qword(GUARD) == 1
    resolved = 0
    for address in range(POOL_START, GUARD, 8):
        token = struct.unpack_from('<Q', baseline_image, address)[0]
        if token:
            assert cpu.objects[cpu.qword(address)] == cpu.text((token & 536870911) >> 1)
            resolved += 1
    assert resolved == 474 and cpu.load_actual_callsite() in cpu.objects
    count = len(cpu.calls)
    assert cpu.initialize(slot) == result and len(cpu.calls) == count
    del cpu
    gc.collect()
    return {'status': 'PASS', 'load_base': hex(base), 'resolved_slots': resolved, 'cold_warm_actual_load': True}

def readback_resources(archive, source, plan):
    import zlib
    from io import BytesIO
    import UnityPy
    from audit_addressables_crc_v2 import load_unityfs_payload
    grouped = {}
    for row in plan['records']:
        grouped.setdefault(row['bundle'], []).append(row)
    catalog = archive.read(CAT)
    assert unity_hash(catalog).hex().encode('ascii') == archive.read(CAT.replace('catalog.bin', 'catalog.hash'))
    results, total = ([], 0)
    for info in plan['bundles']:
        rows = grouped.get(info['path'], [])
        if not rows:
            continue
        name = ROMFS + info['romfs_path']
        baseline_bytes, candidate = (source.read(name), archive.read(name))
        assert digest(baseline_bytes) == info['baseline_sha256']
        _, _, before = load_script(baseline_bytes)
        env, _, after = load_script(candidate)
        refs = {item['rid']: item for item in after['references']['RefIds']}
        for row in rows:
            assert refs[row['rid']]['data']['Text']['value'] == row['candidate']
            parts = row['candidate'].split(',')
            source_parts = row['original'].split(',')
            assert parts[:len(source_parts)] == source_parts
            assert parts[4] == row['display_default'] and parts[5] == row['display_custom']
            refs[row['rid']]['data']['Text']['value'] = row['baseline']
        assert after == before
        staged = STAGE / 'romfs' / info['romfs_path']
        assert staged.read_bytes() == candidate
        payload, inner_count = load_unityfs_payload(staged)
        crc = zlib.crc32(payload) & 4294967295
        for record in find_bundle_records(catalog, info['path']):
            assert record['catalog_crc32'] == crc and record['catalog_bundle_size'] == len(candidate)
        results.append({'path': name, 'sha256': digest(candidate), 'crc32': crc, 'cmsg': len(rows)})
        total += len(rows)
        if len(results) % 10 == 0:
            progress(f'最终完整ZIP已独立解析{len(results)}/39个剧本包并核对中文、语音参数、页界及目录CRC。')
    assert total == 33776
    old_meta, new_meta = (source.read(META), archive.read(META))
    old_values, new_values = (literals(old_meta), literals(new_meta))
    changed_ids = [i for i, (a, b) in enumerate(zip(old_values, new_values)) if a != b]
    assert set(changed_ids) == {97425, 97429, 101767, 101775}
    for i in changed_ids:
        assert old_values[i].startswith('幼年') and new_values[i] == '小' + old_values[i][2:]
    return {'status': 'PASS', 'story_bundles': results, 'cmsg_checked': total, 'nameplate_ids': changed_ids, 'non_target_tree_content_unchanged': True, 'catalog_checks': True}

def main():
    sys.stdout.reconfigure(encoding='utf-8')
    assert file_hash(BASELINE) == BASELINE_SHA
    assert not any(((DELIVERY / name).exists() or (WORK / name).exists() for name in (FULL, UPDATE)))
    plan = json.loads((WORK / 'voice_route_frozen_plan.json').read_text('utf-8'))
    resource_report = json.loads((WORK / 'voice_resource_build.json').read_text('utf-8'))
    cpu_report = json.loads((WORK / 'voice_cpu_probe.json').read_text('utf-8'))
    assert resource_report['status'] == cpu_report['status'] == 'PASS'
    changes = {ROMFS + path.relative_to(STAGE / 'romfs').as_posix(): path for path in (STAGE / 'romfs').rglob('*') if path.is_file()}
    changes[IPS_MEMBER] = WORK / 'voice_route_candidate.ips'
    assert len(changes) == 43
    packages = []
    with zipfile.ZipFile(BASELINE) as source:
        source_manifest = json.loads(source.read('patch_manifest.json'))
        baseline_runtime = {name for name in source.namelist() if name.startswith('atmosphere/') and (not name.endswith('/'))}
        assert len(baseline_runtime) == 90 and set(changes) < baseline_runtime
        for member in changes:
            if member.startswith(ROMFS):
                old_path = ROOT / 'hardware_startup_audit_2026-12-05/payload' / member[len(ROMFS):]
                assert digest(source.read(member)) == file_hash(old_path)
        for filename, update in [(UPDATE, True), (FULL, False)]:
            files, runtime = ([], [])
            path = WORK / filename
            selected = set(changes) if update else baseline_runtime
            with zipfile.ZipFile(path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as archive:
                for index, name in enumerate(sorted(selected)):
                    if name in changes:
                        add_bytes(archive, name, changes[name].read_bytes(), files)
                    else:
                        add_source(archive, source, name, files)
                    runtime.append(dict(files[-1]))
                    if (index + 1) % 15 == 0:
                        progress(f"{('更新包' if update else '完整包')}已写入{index + 1}/{len(selected)}份运行文件。")
                if not update:
                    for name in source.namelist():
                        if name.startswith('atmosphere/') or name.endswith('/'):
                            continue
                        add_source(archive, source, name, files, 'docs/history-v0.3.9/' + name)
                add_bytes(archive, 'README_安装说明.txt', readme(update).encode('utf-8-sig'), files)
                for report in ('voice_route_plan_summary.json', 'voice_native_build.json', 'voice_cpu_probe.json', 'nameplate_small_revision.json'):
                    add_bytes(archive, 'docs/v0.3.10/' + report, (WORK / report).read_bytes(), files)
                add_bytes(archive, 'SHA256SUMS.txt', ''.join((f"{item['sha256']}  {item['path']}\n" for item in runtime)).encode('utf-8'), files)
                manifest = {'version': '0.3.10', 'package_kind': 'update_requires_v0.3.9_full' if update else 'complete_atmosphere_overlay', 'title_id': '010090802801A000', 'build_id': 'AEF1FB44A4223FBA3CC364199CE3AA67', 'supported_game': source_manifest['supported_game'], 'baseline': {'filename': BASELINE.name, 'sha256': BASELINE_SHA, 'user_reported_startup_success': True}, 'runtime_payloads': runtime, 'files': files, 'changed_runtime_files': sorted(changes), 'startup_fix_preserved': True, 'runtime_tested': False, 'switch_voice_retest_required': True}
                archive.writestr('patch_manifest.json', encoded(manifest))
            checks = generic_verifiers(path)
            packages.append({'filename': filename, 'candidate_path': str(path), 'bytes': path.stat().st_size, 'sha256': file_hash(path), 'runtime_files': len(runtime), 'update_only': update, 'verifiers': checks})
            progress(f"{('更新包' if update else '完整包')}已通过ZIP路径/CRC/清单逐项SHA-256检查。")
        with zipfile.ZipFile(WORK / FULL) as archive, zipfile.ZipFile(WORK / UPDATE) as update_archive:
            assert {name for name in update_archive.namelist() if name.startswith('atmosphere/')} == set(changes)
            for name in changes:
                assert update_archive.read(name) == archive.read(name) == changes[name].read_bytes()
            for name in baseline_runtime - set(changes):
                assert archive.read(name) == source.read(name)
            independent = readback_resources(archive, source, plan)
            ips, metadata = (archive.read(IPS_MEMBER), archive.read(META))
        raw, original = original_image()
        baseline_image = apply_patch(original, parse_patch(source.read(IPS_MEMBER)))
        candidate_image = apply_patch(original, parse_patch(ips))
        assert digest(candidate_image) == json.loads((WORK / 'voice_native_build.json').read_text('utf-8'))['candidate_mapped_sha256']
        startup = startup_probe(raw, original, baseline_image, candidate_image, metadata, 502511173632)
        final_cpu = verify_voice(raw, original, baseline_image, candidate_image, metadata, report_name='final_zip_voice_cpu_probe.json', bases=[502511173632])
    dump(WORK / 'final_zip_resource_readback.json', independent)
    assert file_hash(BASELINE) == BASELINE_SHA
    for package in packages:
        destination = DELIVERY / package['filename']
        with Path(package['candidate_path']).open('rb') as source_file, destination.open('xb') as target:
            shutil.copyfileobj(source_file, target, 8 * 1024 * 1024)
        assert file_hash(destination) == package['sha256']
        package['path'] = str(destination)
        (DELIVERY / f'{destination.name}.sha256.txt').write_text(f"{package['sha256']}  {destination.name}\n", encoding='utf-8')
        (DELIVERY / f'{destination.stem}.说明.txt').write_text(readme(package['update_only']) + f"\nZIP SHA-256：{package['sha256']}\n", encoding='utf-8-sig')
    report = {'status': 'CANDIDATE_STATIC_AND_NATIVE_CPU_PASS_PENDING_SWITCH_VOICE_RETEST', 'packages': packages, 'source_release_preserved': True, 'source_release_sha256': BASELINE_SHA, 'runtime_files_full': 90, 'runtime_files_update': 43, 'unrelated_runtime_files_byte_identical': 47, 'voice_changed_cmsg': 33776, 'changed_story_bundles': 39, 'nameplate_active_ids': [97425, 97429], 'nameplate_copy_ids': [101767, 101775], 'all_other_literals_unchanged': True, 'all_other_unity_object_bytes_unchanged_during_build': True, 'display_unchanged_except_nameplates': True, 'voice_audio_assets_untouched': True, 'startup_cpu': startup, 'prepackage_native_voice_cases': len(cpu_report['cases']), 'final_zip_native_voice_cases': len(final_cpu['cases']), 'packaged_resource_readback': str(WORK / 'final_zip_resource_readback.json'), 'user_observations': {'v0.3.9_startup': 'user said 可以了', 'v0.3.9_voice': 'user said character voice silent'}, 'runtime_tested': False, 'recycle_restore_performed': False, 'cleanup_performed': False}
    dump(ROOT / 'reports/voice_nameplate_candidate_2026-12-05_v0.3.10.json', report)
    dump(WORK / 'release_verification.json', report)
    (ROOT / 'reports/语音与名札修订_2026-12-05_v0.3.10.md').write_text(readme(False) + '\n\n交付记录：\n' + '\n'.join((f"- {item['path']}\n  SHA-256：{item['sha256']}；字节：{item['bytes']}" for item in packages)), encoding='utf-8')
    dump(ROOT / 'reports/缺陷修复台账_2026-12-05_v0.3.10.json', {'version': '0.3.10', 'runtime_tested': False, 'issues': [{'id': 'startup', 'v0.3.9': 'USER_REPORTED_STARTUP_SUCCESS', 'v0.3.10': 'FIX_PRESERVED_CPU_REGRESSION_PASS'}, {'id': 'character_voice', 'root_cause': 'translated CMsg second parameter was also the original voice resource key', 'repair': 'restore original fields, preserve original native branches, select separate Chinese after actor identification', 'status': 'STATIC_NATIVE_CPU_PASS_PENDING_USER_AUDIO_CONFIRMATION'}, {'id': 'young_nameplates', 'active_ids': [97425, 97429], 'status': 'PACKAGED_PENDING_USER_VISUAL_CONFIRMATION'}]})
    progress(_ptp_config.value('text_data_10e308d172'))
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
