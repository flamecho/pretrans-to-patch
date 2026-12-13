"""Build new manual Vita3K packages; never writes the live title directory."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ff35f8a523 as _ptp_config
import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK / 'pydeps'))
sys.path.insert(0, _ptp_config.value('input_b53bdb9a17'))
from verify_patch_zip import verify as verify_zip
from verify_vita3k_dump_header import verify as verify_dump
OUT = Path(_ptp_config.value('input_442b604d53'))
REPORT = Path(_ptp_config.value('input_befa86059d'))
APP = Path(_ptp_config.value('input_c2df3abc22'))
ROOT = WORK / 'vita3k_v012_20261205'
OLD = OUT / '[PSV-JP]スカーレッドライダーゼクス Rev_v0.1.1_Vita3K手动覆盖_静态验证版_20261205.zip'
if not OLD.exists():
    OLD = WORK / 'candidates/Vita3K_v0_1_1_启动失败' / OLD.name
OLD_ZIP_SHA = 'a9e9412d6c92c4e45356cacb1ca8f3fdaa1645a25fbf378f181cb85a59e437e8'
HASHES = {'data.cpk': '1cd8ac263c6c6632383b3c84c63b06b7871619de79a420a9025d3cb89cc26ac2', 'eboot.bin': 'b0667ad595e78d6494cb8ff031f88964fcd07deb4ba20afcfd8387efcb9eac8d', 'zhfont.otf': '91d0c32d0eeb1d8ef09abeeca910089ee10ba4ad7074a549818c6d2657c15262'}
OLD_EBOOT_SHA = 'e63f5fdbdbdd2df61b52a8ae71036f358cd849c10079c6c33eeff9aa47b8a961'

def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def dump(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', 'utf-8')

def make_archive(stage, output, summary):
    assert not output.exists()
    files = [{'path': p.relative_to(stage).as_posix(), 'size': p.stat().st_size, 'sha256': sha(p)} for p in sorted(stage.rglob('*')) if p.is_file()]
    manifest = dict(summary, files=files)
    dump(stage / 'manifest.json', manifest)
    with zipfile.ZipFile(output, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in sorted(stage.rglob('*')):
            if p.is_file():
                z.write(p, p.relative_to(stage).as_posix())
    generic = verify_zip(output, 'manifest.json', [])
    with zipfile.ZipFile(output) as z:
        expected = set(summary['runtime_file_whitelist'])
        assert {n for n in z.namelist() if n.startswith('app/')} == expected
        assert not any((n.endswith(('.py', '.ps1', '.bat', '.cmd')) for n in z.namelist()))
        assert not any((n.startswith(('patch/', 'rePatch/')) for n in z.namelist()))
        readback = ROOT / (stage.name + '_readback_eboot.bin')
        readback.write_bytes(z.read('app/PCSG00745/eboot.bin'))
    assert sha(readback) == HASHES['eboot.bin']
    native = verify_dump(readback)
    result = dict(status='PASS_STATIC_TARGETED_CRASH_PATH', archive=str(output), archive_bytes=output.stat().st_size, archive_sha256=sha(output), zip=generic, targeted_native_verification=native, frozen_text_and_font_payload_unchanged=True, prior_text_records_verified=25199, prior_text_validation_reused_by_exact_payload_hash=True, runtime_tested=False, bootability_verified=False, installed=False)
    dump(output.with_suffix('.验收.json'), result)
    output.with_suffix('.sha256.txt').write_text(result['archive_sha256'] + '  ' + output.name + '\n', 'utf-8')
    dump(ROOT / (stage.name + '_verification.json'), result)
    print(json.dumps({k: result[k] for k in ['archive', 'archive_bytes', 'archive_sha256', 'runtime_tested']}, ensure_ascii=False), flush=True)
    return result

def main():
    assert not ROOT.exists()
    assert sha(OLD) == OLD_ZIP_SHA
    assert sha(WORK / 'native_v0_1_2/eboot.bin') == HASHES['eboot.bin']
    native = verify_dump(WORK / 'native_v0_1_2/eboot.bin')
    live_before = {name: sha(APP / name) for name in HASHES}
    assert live_before == dict(HASHES, **{'eboot.bin': OLD_EBOOT_SHA})
    ROOT.mkdir()
    small = ROOT / 'eboot_fix'
    full = ROOT / 'full_overlay'
    for stage in [small, full]:
        runtime = stage / 'app/PCSG00745'
        runtime.mkdir(parents=True)
        shutil.copyfile(WORK / 'native_v0_1_2/eboot.bin', runtime / 'eboot.bin')
        docs = stage / '说明与许可'
        docs.mkdir()
        dump(docs / '启动崩溃定位与封装回读.json', native)
        (docs / '本次修正说明.txt').write_text(_ptp_config.value('text_data_5261ad65ed'), 'utf-8')
    retained = ['译库原许可_CC-BY-NC-ND-4.0.txt', '译库原始说明.txt', '字体许可_OFL-1.1.txt', '系统奖杯中文参考_未应用.json', '已确认的十字字体预览.png', '字体来源.json', '字库最终覆盖与样字一致性.json', '排版依据.txt']
    with zipfile.ZipFile(OLD) as old:
        old_manifest = json.loads(old.read('manifest.json'))
        old_hashes = {r['path']: r['sha256'] for r in old_manifest['files']}
        assert old_hashes['app/PCSG00745/eboot.bin'] == OLD_EBOOT_SHA
        for name in ['data.cpk', 'zhfont.otf']:
            rel = 'app/PCSG00745/' + name
            assert old_hashes[rel] == HASHES[name]
            with old.open(rel) as a, (full / rel).open('xb') as b:
                shutil.copyfileobj(a, b, 8 * 1024 * 1024)
            assert sha(full / rel) == HASHES[name]
        for name in retained:
            (full / '说明与许可' / name).write_bytes(old.read('说明与许可/' + name))
    common = {'title': 'スカーレッドライダーゼクス Rev', 'title_id': 'PCSG00745', 'version': '0.1.2', 'deployment': 'Vita3K manual app overlay', 'copy_destination': str(APP.parent.parent), 'exact_installed_app_directory': str(APP), 'runtime_tested': False, 'bootability_verified': False, 'source_base_version': 'APP_VER01.00 / VERSION01.01', 'source_original_eboot_sha256': '853df7212792b7c4d8a62d77c34503ee4a4c6eb89dce06c8176f96264c1a0651', 'source_original_cpk_sha256': '599b2dadf48c714818b9a54015ed0dc5b5e53da390b11dc8b510459897fde47c', 'previous_v011_eboot_sha256': OLD_EBOOT_SHA, 'unchanged_text_cpk_sha256': HASHES['data.cpk'], 'unchanged_font_sha256': HASHES['zhfont.otf'], 'prior_v011_zip_sha256': OLD_ZIP_SHA, 'translated_records': 25199, 'font_required_characters': 2864, 'font_missing_characters': [], 'donor_prose_fully_proofread': False, 'image_text_excluded': True, 'signed_system_trophy_metadata_unchanged': True, 'known_limits': ['Known dump-reader crash fixed statically; no runtime launch verification.', 'Native font allocations, rasterizer and game routes remain runtime unverified.', 'Image text excluded; independently signed system trophy metadata kept original.', 'Donor database explicitly identifies unproofread machine translation.']}
    small_info = dict(common, package_kind='v0.1.1 to v0.1.2 eboot-only repair', required_prior_install='v0.1.1 translated data.cpk and zhfont.otf matching hashes in this manifest', runtime_file_whitelist=['app/PCSG00745/eboot.bin'])
    full_info = dict(common, package_kind='complete changed-file overlay', runtime_file_whitelist=['app/PCSG00745/' + n for n in HASHES])
    small_readme = f"{_ptp_config.value('text_data_4e7392752c')}{APP / 'eboot.bin'}\n4. 重新打开Vita3K，启动本作复测；如仍失败，保留新日志以继续定位。\n\n新eboot.bin大小647536字节。\nSHA-256：{HASHES['eboot.bin']}\n旧v0.1.1 EBOOT SHA-256：{OLD_EBOOT_SHA}{_ptp_config.value('text_data_47b7036fa1')}"
    full_readme = f"{_ptp_config.value('text_data_0b714669ec')}{APP}\n也可将app文件夹合并到：{APP.parent.parent}{_ptp_config.value('text_data_76ad3fd36d')}"
    (small / '使用说明.txt').write_text(small_readme, 'utf-8')
    (full / '使用说明.txt').write_text(full_readme, 'utf-8')
    scratch = ROOT / 'deployment_check'
    scratch.mkdir()
    shutil.copyfile(APP / 'eboot.bin', scratch / 'backup_eboot.bin')
    shutil.copyfile(WORK / 'native_v0_1_2/eboot.bin', scratch / 'active_eboot.bin')
    assert sha(scratch / 'active_eboot.bin') == HASHES['eboot.bin']
    shutil.copyfile(scratch / 'backup_eboot.bin', scratch / 'active_eboot.bin')
    assert sha(scratch / 'active_eboot.bin') == OLD_EBOOT_SHA
    results = []
    for stage, label, info in [(small, '启动修正小包', small_info), (full, 'Vita3K手动覆盖', full_info)]:
        path = OUT / f'[PSV-JP]スカーレッドライダーゼクス Rev_v0.1.2_{label}_待复测_20261205.zip'
        result = make_archive(stage, path, info)
        result['isolated_eboot_backup_overwrite_restore_passed'] = True
        results.append(result)
    live_after = {name: sha(APP / name) for name in HASHES}
    assert live_after == live_before
    delivery = {'status': 'KNOWN_CRASH_PATH_FIXED_STATIC_RUNTIME_PENDING', 'version': '0.1.2', 'artifacts': results, 'live_files_unchanged': live_after == live_before, 'live_eboot_still_v011_requires_manual_replacement': True, 'runtime_tested': False, 'bootability_verified': False, 'prior_failed_zip_preserved_at': str(OLD)}
    dump(ROOT / 'delivery.json', delivery)
    dump(REPORT / 'Vita3K_v0.1.2_启动修正交付.json', delivery)
    for p in [Path(__file__), WORK / 'build_native.py', WORK / 'verify_vita3k_dump_header.py']:
        shutil.copyfile(p, REPORT / '本作构建与检查源码' / p.name)
    shutil.copyfile(WORK / 'native_v0_1_2/dump_reader_verification.json', REPORT / '启动故障_20261205/v0.1.2_导出路径隔离复核.json')
    print('DONE: both new packages verified; live files unchanged.', flush=True)
if __name__ == '__main__':
    main()
