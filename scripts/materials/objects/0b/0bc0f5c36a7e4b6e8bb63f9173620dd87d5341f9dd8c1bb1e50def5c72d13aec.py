"""Build/read back a native UI/font manual overlay, then safely install it.

No emulator/game is launched. Completed ZIPs and every previous runtime file are
retained. Reentry reads records and resumes only exact old/new hash states.
"""
import _ptp_source_config_c2377310ae as _ptp_config
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile
from project import WORK, DURABLE, PATCH_SKILL, log, save, sha
from title_psarc import Psarc
TITLE = 'PCSG01048'
APP = Path(_ptp_config.value('input_45ccc673fe'))
ROOT = WORK / 'revision_ui_outline_20261205'
UI = ROOT / 'complete_native_ui_v3'
FONT = ROOT / 'complete_outline'
DOC = DURABLE / '辞典与描边修订_20261205'
OUTPUT = Path(_ptp_config.value('input_c22f581f6d')) / 'TOKYO_YAMANOTE_BOYS_MAIN_PSV_v0.2.0_辞典补全与连续描边_待复测_20261205.zip'
OLD = {'archive.psarc': '8d3fda9332dee19b98998791a2830185808493a2c8377794e6a80f13cf4abaae', 'Media/Managed/Assembly-CSharp.dll': 'eb9a3ee10ce1caa7a4701508eaa79e94853f9fe2ac981eb4b980a7c716c1b472', 'Media/Modules/MonoAssembliesPSP2.suprx': '014aed4f5a89c60b62f0118c85d5938326ff6a09adf645000d6d0019ee15b6d3'}
EBOOT = 'bc7ddd563813e973ec884209b4a140c1c5d5f521bf651cdb70e62e81df7d0c94'

def closed():
    command = 'if (Get-Process -Name Vita3K -ErrorAction SilentlyContinue) {exit 9} else {exit 0}'
    p = subprocess.run(['powershell', '-NoProfile', '-Command', command], capture_output=True, check=False)
    assert p.returncode in (0, 9), (p.returncode, p.stderr.decode(errors='replace'))
    return p.returncode == 0

def copy_new(source, destination):
    assert not destination.exists(), str(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    assert sha(source) == sha(destination)

def main():
    DOC.mkdir(exist_ok=True)
    gate = json.loads((UI / 'independent_ui_verification.json').read_text('utf-8'))
    mgate = json.loads((UI / 'module_package_verification.json').read_text('utf-8'))
    fgate = json.loads((FONT / 'build_report.json').read_text('utf-8'))
    assert gate['status'].startswith('PASS') and mgate['status'].startswith('PASS') and fgate['status'].startswith('PASS')
    sources = {'archive.psarc': FONT / 'archive.psarc', 'Media/Managed/Assembly-CSharp.dll': UI / 'Media/Managed/Assembly-CSharp.dll', 'Media/Modules/MonoAssembliesPSP2.suprx': UI / 'Media/Modules/MonoAssembliesPSP2.suprx'}
    wanted = {'archive.psarc': fgate['archive_sha256'], 'Media/Managed/Assembly-CSharp.dll': gate['dll_sha256'], 'Media/Modules/MonoAssembliesPSP2.suprx': mgate['sha256']}
    assert all((sha(sources[r]) == d for r, d in wanted.items()))
    assert gate['ui_fields'] == 2578 and gate['glossary_fields'] == 966 and (fgate['glyphs'] == 14613)
    assert sha(APP / 'eboot.bin') == EBOOT
    package_record = DOC / 'v0.2.0_候选封包记录.json'
    stage = ROOT / 'release_v020'
    if not package_record.exists():
        assert not OUTPUT.exists() and (not stage.exists()), 'Read partial packaging state; do not overwrite.'
        runtime = stage / 'app' / TITLE
        docs = stage / '说明与许可'
        docs.mkdir(parents=True)
        for rel, p in sources.items():
            copy_new(p, runtime / rel)
        olddocs = WORK / 'release/TOKYO_YAMANOTE_BOYS_MAIN_PSV_SC_v0.1.0_20261205/文档'
        for name in ['寒蝉全圆体许可.txt', '字体来源.json', '译库来源说明.txt', '源版本SFO.json']:
            copy_new(olddocs / name, docs / name)
        for path, name in [(UI / 'independent_ui_verification.json', '完整界面_独立原生回读.json'), (UI / 'module_package_verification.json', '原生模块双视图封装核验.json'), (FONT / 'build_report.json', '完整描边字库_独立回读.json'), (DOC / '描边对比_v2_十字与截图对白_待确认.png', '描边对比_实际字库静态回读.png')]:
            copy_new(path, docs / name)
        (stage / '使用说明.txt').write_text(_ptp_config.value('text_data_7ce62d5f49') + TITLE + '下相同路径文件复制到：\n' + str(APP) + '\n\n' + '仅覆盖文件：\n' + '\n'.join(sources) + _ptp_config.value('text_data_6bbde58f19'), encoding='utf-8')
        files = []
        for p in sorted(stage.rglob('*')):
            if not p.is_file():
                continue
            rel = p.relative_to(stage).as_posix()
            item = {'path': rel, 'size': p.stat().st_size, 'sha256': sha(p)}
            if rel.startswith('app/'):
                game_rel = p.relative_to(runtime).as_posix()
                item.update(runtime_payload=True, supported_original_sha256=sha(WORK / 'dec' / game_rel), supported_previous_v011_sha256=OLD[game_rel])
            else:
                item['runtime_payload'] = False
            files.append(item)
        manifest = {'game': 'TOKYO ヤマノテ BOYS for V MAIN DISC', 'title_id': TITLE, 'version': '0.2.0', 'platform': 'PSV / current Vita3K', 'deployment': 'manual_app_three_file_overlay', 'runtime_whitelist': ['app/' + TITLE + '/' + r for r in sources], 'files': files, 'ui_fields_verified': 2578, 'glossary_fields_verified': 966, 'glossary_rows': 483, 'font_glyphs': 14613, 'missing_required_glyphs': [], 'native_aot_synchronized': True, 'new_methods_types_or_external_helpers': 0, 'runtime_tested': False, 'bootability_verified': False, 'hardware_runtime_tested': False, 'all_routes_tested': False, 'build_inputs': {name: sha(WORK / name) for name in ['managed_layout_plan.json', 'script_translation_frozen.json', 'script_layout_plan.json', 'font_advance_map.json']}, 'required_original_eboot_sha256': EBOOT, 'only_three_runtime_files': True}
        save(stage / 'manifest.json', manifest)
        with zipfile.ZipFile(OUTPUT, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for p in sorted(stage.rglob('*')):
                if p.is_file():
                    z.write(p, p.relative_to(stage).as_posix())
        record = {'status': 'packaged_pending_final_readback', 'path': str(OUTPUT), 'sha256': sha(OUTPUT), 'bytes': OUTPUT.stat().st_size, 'runtime_hashes': wanted, 'runtime_tested': False}
        save(package_record, record)
    else:
        record = json.loads(package_record.read_text('utf-8'))
        assert sha(OUTPUT) == record['sha256'] and record['runtime_hashes'] == wanted
    spec = importlib.util.spec_from_file_location('verify_ui_zip', PATCH_SKILL / 'scripts/verify_patch_zip.py')
    verifier = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verifier)
    zipproof = verifier.verify(OUTPUT, 'manifest.json', [])
    readback = ROOT / 'release_v020_readback'
    with zipfile.ZipFile(OUTPUT) as z:
        manifest = json.loads(z.read('manifest.json'))
        assert set((n for n in z.namelist() if n.startswith('app/'))) == set(manifest['runtime_whitelist'])
        assert not any((n.lower().endswith(('.exe', '.bat', '.cmd', '.ps1', '.py', '.pkg', '.vpk', '.bin')) for n in z.namelist()))
        for rel, digest in wanted.items():
            p = readback / rel
            if p.exists():
                assert sha(p) == digest
            else:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(z.read('app/' + TITLE + '/' + rel))
            assert sha(p) == digest
    actual = Psarc(readback / 'archive.psarc').read('Media/resources.assets')
    assert hashlib.sha256(actual).hexdigest() == fgate['resources_sha256']
    sys.path.insert(0, str(PATCH_SKILL / 'scripts'))
    from read_vita_fself import decode_fself
    from verify_vita_fself_dump_view import audit
    modulebytes = (readback / 'Media/Modules/MonoAssembliesPSP2.suprx').read_bytes()
    elf, _ = decode_fself(modulebytes)
    assert hashlib.sha256(elf).hexdigest() == gate['elf_sha256']
    assert audit(modulebytes)['status'] == 'PASS_STATIC_DUMP_VIEW'
    simulation = ROOT / 'v020_overlay_simulation'
    simapp = simulation / 'app'
    simbackup = simulation / 'backup'
    baselines = {'archive.psarc': WORK / 'repair_crlf_resources_20261205/archive.psarc', 'Media/Managed/Assembly-CSharp.dll': WORK / 'dec/Media/Managed/Assembly-CSharp.dll', 'Media/Modules/MonoAssembliesPSP2.suprx': WORK / 'dec/Media/Modules/MonoAssembliesPSP2.suprx'}
    if not (simulation / 'verification.json').exists():
        assert not simulation.exists(), 'Inspect a partial simulation before resuming.'
        simulation.mkdir()
        for rel, p in baselines.items():
            assert sha(p) == OLD[rel]
            copy_new(p, simapp / rel)
            copy_new(p, simbackup / rel)
        marker = simapp / 'other_file_keep.txt'
        marker.write_text('untouched', encoding='utf-8')
        for rel in sources:
            shutil.copyfile(readback / rel, simapp / rel)
            assert sha(simapp / rel) == wanted[rel]
        for rel in sources:
            shutil.copyfile(simbackup / rel, simapp / rel)
            assert sha(simapp / rel) == OLD[rel]
        assert marker.read_text('utf-8') == 'untouched'
        save(simulation / 'verification.json', {'status': 'PASS_ISOLATED_OVERLAY_AND_MANUAL_RESTORE', 'runtime_files': list(sources), 'original_hashes_restored': True})
    record.update(status='PASS_FINAL_ZIP_READBACK_AND_ISOLATED_OVERLAY_RESTORE', zip_verification=zipproof, packaged_psarc_resource_sha256=fgate['resources_sha256'], packaged_self_decoded_elf_sha256=gate['elf_sha256'])
    save(package_record, record)
    save(OUTPUT.with_suffix('.静态核验.json'), record)
    OUTPUT.with_suffix('.sha256.txt').write_text(record['sha256'] + '  ' + OUTPUT.name + '\n', encoding='utf-8')
    if not closed():
        log('v0.2.0已封包并完成ZIP/原生资源/模块双视图回读及隔离覆盖恢复；检测Vita3K仍在运行，未覆盖实际安装，等待用户退出。')
        print(json.dumps(dict(record, installed=False, reason='Vita3K_running'), ensure_ascii=False, indent=2))
        return
    install_record = DOC / 'v0.2.0_安装记录.json'
    backup = DOC / 'v0.2.0_安装前备份'
    before = {rel: sha(APP / rel) for rel in sources}
    if install_record.exists():
        installed = json.loads(install_record.read_text('utf-8'))
        assert before == wanted and installed['after'] == wanted
        print(json.dumps(installed, ensure_ascii=False, indent=2))
        return
    assert all((before[r] in (OLD[r], wanted[r]) for r in before)), before
    for rel in sources:
        p = backup / rel
        if p.exists():
            assert sha(p) == OLD[rel]
        else:
            assert before[rel] == OLD[rel], ('Missing backup for already changed file', rel)
            copy_new(APP / rel, p)
    assert all((sha(backup / r) == OLD[r] for r in sources))
    save(DOC / 'v0.2.0_安装检查点.json', {'before': before, 'backup': str(backup), 'expected_previous': OLD, 'expected_new': wanted, 'phase': 'all_original_files_backed_up'})
    log('v0.2.0三文件已全部备份并验哈希，Vita3K已关闭；开始把正式ZIP回读载荷写入当前安装。EBOOT、存档、配置和其他游戏不改。')
    for rel in sources:
        assert closed(), 'Emulator started during installation; stop and resume after it closes.'
        p = APP / rel
        if sha(p) == wanted[rel]:
            continue
        assert sha(p) == OLD[rel]
        pending = p.with_name(p.name + '.tyb_cn_v020.pending')
        if pending.exists():
            assert sha(pending) == wanted[rel]
        else:
            copy_new(readback / rel, pending)
        os.replace(pending, p)
        assert sha(p) == wanted[rel]
    assert sha(APP / 'eboot.bin') == EBOOT
    after = {rel: sha(APP / rel) for rel in sources}
    assert after == wanted
    installed = {'status': 'v020_installed_pending_user_runtime_test', 'at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'), 'game_directory': str(APP), 'before': before, 'after': after, 'backup': str(backup), 'package': record, 'eboot_sha256': EBOOT, 'saves_configuration_and_cache_not_modified': True, 'ui_fields_verified': 2578, 'glossary_fields_verified': 966, 'font_glyphs_verified': 14613, 'runtime_tested': False, 'bootability_verified': False}
    save(install_record, installed)
    log(_ptp_config.value('text_data_8f1c5239a0'))
    baseline = json.loads((DURABLE / 'Vita3K启动排查_20261205/原生CRLF资源修复_安装独立复核.json').read_text('utf-8'))
    original_hashes = {r['path']: r['source_sha256'] for r in baseline['file_hashes']}
    files = {p.relative_to(APP).as_posix(): p for p in APP.rglob('*') if p.is_file()}
    assert set(files) == set(original_hashes)
    with ThreadPoolExecutor(max_workers=2) as pool:
        hashes = dict(pool.map(lambda item: (item[0], sha(item[1])), files.items()))
    different = {r: hashes[r] for r in files if hashes[r] != original_hashes[r]}
    assert different == wanted, different
    final = dict(installed, status='PASS_INSTALLED_V020_THREE_FILE_READBACK_PENDING_RUNTIME', installed_file_count=len(files), unchanged_files_against_source=len(files) - 3, differences_against_source=different, source_inventory_evidence='Original hashes retained from v0.1.1 independent full-file verification; all installed hashes refreshed now.')
    save(DOC / 'v0.2.0_安装独立回读.json', final)
    save(OUTPUT.with_suffix('.安装回读.json'), final)
    log(f"v0.2.0安装完整只读复核通过：{len(files)}个文件仅3个预期差异、其余{len(files) - 3}个与原版清单一致；EBOOT原版，ZIP与安装哈希相同。补丁{OUTPUT.name}，SHA256 {record['sha256']}。尚待用户验证标题/辞典及深色连续描边。")
    print(json.dumps({k: v for k, v in final.items() if k != 'package'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
