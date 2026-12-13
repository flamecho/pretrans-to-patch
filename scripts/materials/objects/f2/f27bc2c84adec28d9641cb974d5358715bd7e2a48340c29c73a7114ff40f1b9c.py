"""Package the resource-only repair and restore original program files locally.

No game/emulator is launched. Existing archives, saves and backups are retained.
"""
import _ptp_source_config_c2377310ae as _ptp_config
from datetime import datetime, timedelta, timezone
from pathlib import Path
import importlib.util
import json
import shutil
import subprocess
import sys
import zipfile
from project import WORK, DURABLE, PATCH_SKILL, log, save, sha
from title_psarc import Psarc
ORIGINAL_DLL = 'eb9a3ee10ce1caa7a4701508eaa79e94853f9fe2ac981eb4b980a7c716c1b472'
SAFE_DLL = '3f8f53c2fa0a8f569348a16e6a8d1c89426b8d69fe9deaba24de1249601cca1f'
OLD_ARCHIVE = 'cb98ecca4bc70b95332873d1b7d062f4c59783fc2423e145764342baaf42b9ab'
NEW_ARCHIVE = '8d3fda9332dee19b98998791a2830185808493a2c8377794e6a80f13cf4abaae'
ORIGINAL_AOT = '014aed4f5a89c60b62f0118c85d5938326ff6a09adf645000d6d0019ee15b6d3'
ORIGINAL_EBOOT = 'bc7ddd563813e973ec884209b4a140c1c5d5f521bf651cdb70e62e81df7d0c94'
APP = Path(_ptp_config.value('input_2707e11ce8'))

def main():
    root = WORK / 'repair_crlf_resources_20261205'
    diagnostic = DURABLE / 'Vita3K启动排查_20261205'
    install_record = diagnostic / '原生CRLF资源修复_安装记录.json'
    assert not install_record.exists(), 'Read an existing install record; do not replay installation.'
    assert sha(root / 'archive.psarc') == NEW_ARCHIVE
    assert sha(WORK / 'dec/Media/Managed/Assembly-CSharp.dll') == ORIGINAL_DLL
    evidence = WORK / 'diagnostic_texture_resource_20261205'
    independent = evidence / 'crlf_repair_independent_verification.json'
    assert independent.is_file(), 'Independent CRLF carrier readback must finish first.'
    independent_report = json.loads(independent.read_text('utf-8'))
    assert independent_report.get('status', '').startswith('PASS'), independent_report
    assert independent_report['archive_sha256'] == NEW_ARCHIVE
    stage = root / 'package'
    assert not stage.exists()
    runtime = stage / 'app/PCSG01048'
    docs = stage / '说明与许可'
    runtime.mkdir(parents=True)
    docs.mkdir()
    shutil.copyfile(root / 'archive.psarc', runtime / 'archive.psarc')
    previous_docs = WORK / 'release/TOKYO_YAMANOTE_BOYS_MAIN_PSV_SC_v0.1.0_20261205/文档'
    for name in ['寒蝉全圆体许可.txt', '字体来源.json', '译库来源说明.txt', '源版本SFO.json']:
        shutil.copyfile(previous_docs / name, docs / name)
    shutil.copyfile(root / 'repair_manifest.json', docs / '原生CRLF资源修复_构建.json')
    shutil.copyfile(independent, docs / '原生资源独立回读.json')
    (stage / '使用说明.txt').write_text(f"{_ptp_config.value('text_data_e33ec46fe2')}{APP.name}/archive.psarc 复制到：\n{APP / 'archive.psarc'}{_ptp_config.value('text_data_6864d7d028')}{ORIGINAL_DLL}\n本包archive.psarc SHA256：{NEW_ARCHIVE}{_ptp_config.value('text_data_fcb665dc56')}", encoding='utf-8')
    files = [{'path': p.relative_to(stage).as_posix(), 'size': p.stat().st_size, 'sha256': sha(p)} for p in sorted(stage.rglob('*')) if p.is_file()]
    manifest = {'game': 'TOKYO ヤマノテ BOYS for V MAIN DISC', 'title_id': 'PCSG01048', 'platform': 'PSV / Vita3K', 'version': '0.1.1-crlf', 'package_kind': 'native_resource_only_startup_repair_candidate_incomplete_managed_ui', 'deployment': 'manual_app_archive_overlay_requires_original_program', 'runtime_whitelist': ['app/PCSG01048/archive.psarc'], 'required_original_program': {'Media/Managed/Assembly-CSharp.dll': ORIGINAL_DLL, 'Media/Modules/MonoAssembliesPSP2.suprx': ORIGINAL_AOT, 'eboot.bin': ORIGINAL_EBOOT}, 'supported_original_archive_sha256': sha(WORK / 'dec/archive.psarc'), 'previous_failed_archive_sha256': OLD_ARCHIVE, 'runtime_tested': False, 'bootability_verified': False, 'full_ui_localization_complete': False, 'frozen_display_fields_verified': 144033, 'files': files}
    save(stage / 'manifest.json', manifest)
    output = Path(_ptp_config.value('input_12b1c5223b')) / 'TOKYO_YAMANOTE_BOYS_MAIN_PSV_v0.1.1_原生资源换行修复候选_20261205.zip'
    assert not output.exists()
    with zipfile.ZipFile(output, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for p in sorted(stage.rglob('*')):
            if p.is_file():
                archive.write(p, p.relative_to(stage).as_posix())
    spec = importlib.util.spec_from_file_location('verify_native_zip', PATCH_SKILL / 'scripts/verify_patch_zip.py')
    verifier = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verifier)
    zip_proof = verifier.verify(output, 'manifest.json', [])
    readback = root / 'packaged_archive_readback.psarc'
    with zipfile.ZipFile(output) as archive:
        runtime_files = [n for n in archive.namelist() if n.startswith('app/')]
        assert runtime_files == manifest['runtime_whitelist']
        assert not any((n.lower().endswith(('.dll', '.suprx', '.exe', '.bin', '.bat', '.ps1', '.py')) for n in archive.namelist()))
        readback.write_bytes(archive.read(runtime_files[0]))
    assert sha(readback) == NEW_ARCHIVE
    assert Psarc(readback).read('Media/resources.assets') == (root / 'Media/resources.assets').read_bytes()
    package_record = {'status': 'resource_only_candidate_packaged_static_verified', 'path': str(output), 'sha256': sha(output), 'bytes': output.stat().st_size, 'zip_verification': zip_proof, 'runtime_tested': False, 'ui_completion': False}
    save(diagnostic / '原生CRLF资源修复_候选交付.json', package_record)
    save(output.with_suffix('.验收.json'), package_record)
    output.with_suffix('.sha256.txt').write_text(sha(output) + '  ' + output.name + '\n', encoding='utf-8')
    process_check = subprocess.run(['powershell', '-NoProfile', '-Command', 'if (Get-Process -Name Vita3K -ErrorAction SilentlyContinue) {exit 9} else {exit 0}'], capture_output=True, check=False)
    assert process_check.returncode == 0, 'Vita3K must be closed before file replacement.'
    before = {name: sha(APP / name) for name in manifest['required_original_program']}
    before['archive.psarc'] = sha(APP / 'archive.psarc')
    assert before['Media/Managed/Assembly-CSharp.dll'] == SAFE_DLL
    assert before['archive.psarc'] == OLD_ARCHIVE
    assert before['Media/Modules/MonoAssembliesPSP2.suprx'] == ORIGINAL_AOT
    assert before['eboot.bin'] == ORIGINAL_EBOOT
    backup = diagnostic / 'CRLF资源修复前备份'
    assert not backup.exists()
    for relative in ['archive.psarc', 'Media/Managed/Assembly-CSharp.dll']:
        target = backup / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(APP / relative, target)
        assert sha(target) == before[relative]
    shutil.copyfile(WORK / 'dec/Media/Managed/Assembly-CSharp.dll', APP / 'Media/Managed/Assembly-CSharp.dll')
    assert sha(APP / 'Media/Managed/Assembly-CSharp.dll') == ORIGINAL_DLL
    shutil.copyfile(readback, APP / 'archive.psarc')
    after = {name: sha(APP / name) for name in before}
    assert after['archive.psarc'] == NEW_ARCHIVE
    assert all((after[name] == digest for name, digest in manifest['required_original_program'].items()))
    record = {'status': 'native_resource_only_candidate_installed_pending_user_runtime_test', 'at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'), 'before': before, 'after': after, 'backup': str(backup), 'game_directory': str(APP), 'package': package_record, 'only_patch_delta_against_original_game': 'archive.psarc', 'original_dll_restored': True, 'new_native_module_installed': False, 'configuration_saves_caches_not_changed': True, 'runtime_tested': False}
    save(install_record, record)
    (diagnostic / '当前对照状态.md').write_text(f"{_ptp_config.value('text_data_ada12c939c')}{NEW_ARCHIVE}{_ptp_config.value('text_data_d0e1a8a885')}", encoding='utf-8')
    log(f"原生资源修复候选已封包并从ZIP回读安装：{output.name}，SHA256 {sha(output)}{_ptp_config.value('text_data_7dbc840cb9')}")
    print(json.dumps(record, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
