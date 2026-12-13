"""Seal the current accepted-for-testing EXE and preserve accurate delivery evidence."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_461353dc2a as _ptp_config
from datetime import datetime, timezone, timedelta
from pathlib import Path
import hashlib
import importlib.util
import json
import shutil
import struct
import sys
import zipfile
import zlib
WORK = Path(_ptp_config.value('input_29c3925407'))
REPORT = Path(_ptp_config.value('input_e2e11d7f70'))
OUT = Path(_ptp_config.value('input_bb18feafbc'))
BASE = '玩具箱之国的爱丽丝_PSP_简体中文补丁_20261208'
EXE = OUT / (BASE + '.exe')
NOW = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
EXPECTED_EXE = '4218e0d1b747757fb750ecb416b643791ffc3c1a6ef61d5cf8fc8150ba588f36'

def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main():
    assert digest(EXE) == EXPECTED_EXE
    donor = Path(_ptp_config.value('input_05f07081ff'))
    with zipfile.ZipFile(donor) as archive:
        info = next((i for i in archive.infolist() if i.filename == '说明.txt'))
        with donor.open('rb') as stream:
            stream.seek(info.header_offset)
            header = struct.unpack('<4s5H3I2H', stream.read(30))
            assert header[0] == b'PK\x03\x04' and (not header[2] & 1)
            stream.seek(header[-2] + header[-1], 1)
            packed = stream.read(info.compress_size)
        notice = zlib.decompress(packed, -15) if info.compress_type == 8 else packed
        assert len(notice) == info.file_size and zlib.crc32(notice) == info.CRC
    (OUT / (BASE + '_译库原附说明.txt')).write_bytes(notice)
    pyroot = Path(sys.base_prefix)
    runtime_notices = [('Python', pyroot / 'LICENSE.txt'), ('Tk', pyroot / 'tcl/tk8.6/license.terms'), ('PyInstaller', pyroot / 'Lib/site-packages/pyinstaller-6.22.3.dist-info/licenses/COPYING.txt')]
    text = '\n\n'.join((f"===== {name} =====\n{path.read_text(encoding='utf-8-sig')}" for name, path in runtime_notices))
    (OUT / (BASE + '_工具运行库许可.txt')).write_text(text + '\n', encoding='utf-8')
    source_note = OUT / (BASE + '_来源与许可说明.txt')
    with source_note.open('a', encoding='utf-8') as stream:
        stream.write(_ptp_config.value('text_data_23744ec544'))
    compatibility = json.loads((WORK / 'text_audit/actual_exe_compatibility.json').read_text('utf-8'))
    embedded = json.loads((WORK / 'text_audit/final_exe_embedded_verification_v2.json').read_text('utf-8'))
    assert compatibility['status'] == 'PASS' and compatibility['exe_sha256'] == EXPECTED_EXE
    assert embedded['sha256'] == EXPECTED_EXE
    save(OUT / (BASE + '_兼容性核验.json'), compatibility)
    save(OUT / (BASE + '_EXE内嵌核验.json'), embedded)
    gui = json.loads((OUT / (BASE + '_GUI核验.json')).read_text('utf-8'))
    gui['exe_sha256'] = EXPECTED_EXE
    gui['user_will_test_game'] = True
    gui['user_game_acceptance'] = False
    save(OUT / (BASE + '_GUI核验.json'), gui)
    (WORK / 'text_audit/gui_generation_v0_1_1.json').write_text(json.dumps(gui, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    preview = REPORT / '字体预览_v2/字体对比_四套原生PGF.png'
    shutil.copyfile(preview, OUT / (BASE + '_已批准字体预览.png'))
    release_path = OUT / (BASE + '_发布清单.json')
    release = json.loads(release_path.read_text('utf-8'))
    release['updated_at'] = NOW
    release['work_evidence']['report_directory'] = str(REPORT)
    release['translation_database']['whole_corpus_human_proofread'] = False
    release['user_font_preview_approved'] = True
    release['user_game_acceptance'] = False
    release['user_will_test_game'] = True
    save(release_path, release)
    save(OUT / (BASE + '_交付核验.json'), release)
    stage = WORK / 'release_bundle_20261208_v0_1_1'
    stage.mkdir(exist_ok=False)
    members = sorted((p for p in OUT.iterdir() if p.is_file() and (p.name.startswith(BASE) or p.name.startswith('玩具箱之国的爱丽丝_字体许可_')) and (p.suffix not in {'.zip'}) and (not p.name.endswith('.sha256.txt'))))
    for path in members:
        shutil.copyfile(path, stage / path.name)
    checksums = ''.join((f'{digest(path)} *{path.name}\n' for path in sorted(stage.iterdir())))
    (stage / (BASE + '.sha256.txt')).write_text(checksums, encoding='utf-8')
    archive_path = OUT / (BASE + '.zip')
    with zipfile.ZipFile(archive_path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(stage.iterdir()):
            archive.write(path, path.name)
    verifier_path = Path(_ptp_config.value('input_b8bc17b601'))
    spec = importlib.util.spec_from_file_location('verify_release_bundle', verifier_path)
    verifier = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verifier)
    bundle_check = verifier.verify_bundle(archive_path, stage)
    assert bundle_check['status'] == 'PASS'
    readback = WORK / 'release_readback_20261208_v0_1_1'
    readback.mkdir(exist_ok=False)
    with zipfile.ZipFile(archive_path) as archive:
        contents = archive.read(EXE.name)
        (readback / EXE.name).write_bytes(contents)
    assert hashlib.sha256(contents).hexdigest() == EXPECTED_EXE
    payload_spec = importlib.util.spec_from_file_location('verify_pyinstaller', verifier_path.with_name('verify_pyinstaller_payloads.py'))
    payload_verifier = importlib.util.module_from_spec(payload_spec)
    payload_spec.loader.exec_module(payload_verifier)
    expected_payload = json.loads((WORK / 'patcher_v0_1_1/pyinstaller_check_manifest.json').read_text('utf-8'))
    sealed_exe_check = payload_verifier.verify(readback / EXE.name, expected_payload)
    evidence = REPORT / '发布核验_v0.1.1'
    evidence.mkdir(exist_ok=False)
    names = ['actual_exe_compatibility.json', 'final_exe_embedded_verification_v2.json', 'gui_generation_v0_1_1.json', 'exe_gui_v0_1_1.json', 'scenario_layout_summary.json', 'full_font_manifest.json', 'native_ui_build.json', 'native_metrics_cpu.json', 'message_consumer_patch.json', 'cpk_rebuild.json', 'patcher_window_v0_1_1.png', 'patcher_generation_complete_v0_1_1.png']
    for name in names:
        shutil.copyfile(WORK / 'text_audit' / name, evidence / name)
    save(evidence / 'release_bundle_verification.json', bundle_check)
    save(evidence / 'sealed_exe_payload_verification.json', sealed_exe_check)
    save(evidence / 'release_manifest.json', release)
    result = {'status': 'DELIVERED_PENDING_USER_RUNTIME_TEST', 'updated_at': NOW, 'version': 'v0.1.1', 'exe': {'path': str(EXE), 'bytes': EXE.stat().st_size, 'sha256': digest(EXE)}, 'zip': {'path': str(archive_path), 'bytes': archive_path.stat().st_size, 'sha256': digest(archive_path)}, 'zip_members': bundle_check['member_count'], 'zip_crc_and_hashes': 'PASS', 'sealed_exe_payload': 'PASS', 'iso_layouts_passed': 5, 'refusal_cases_passed': 8, 'gui_generation': 'Generated ISO and all 45 internal target files verified; final success-dialog close automation was incomplete', 'runtime_tested': False, 'game_or_emulator_launched': False, 'user_game_acceptance': False, 'user_will_test_game': True, 'font_preview_approved': True, 'original_inputs_preserved': True, 'cleanup_performed': False, 'durable_evidence': str(evidence)}
    save(evidence / '最终交付核验.json', result)
    (OUT / (BASE + '.sha256.txt')).write_text(f"{result['exe']['sha256']} *{EXE.name}\n{result['zip']['sha256']} *{archive_path.name}\n", encoding='utf-8')
    save(OUT / (BASE + '_最终交付核验.json'), result)
    state_path = REPORT / '当前阶段.json'
    state = json.loads(state_path.read_text('utf-8-sig'))
    state.update({'updated_at': NOW, 'phase': '已交付，待用户自行游戏内测试', 'patch_production_started': True, 'patch_production_completed': True, 'release_version': 'v0.1.1', 'release_exe': str(EXE), 'release_zip': str(archive_path), 'release_exe_sha256': EXPECTED_EXE, 'full_game_coverage_final': True, 'checked_final_characters': 3317, 'full_game_coverage_scope': 'four PGF faces cover all 3317 characters in final fixed patch text; arbitrary custom names not guaranteed', 'runtime_tested': False, 'user_game_acceptance': False, 'user_will_test_game': True, 'cleanup_performed': False, 'release_evidence': str(evidence)})
    save(state_path, state)
    report_text = f"# 玩具箱之国的爱丽丝 PSP 简体中文补丁 v0.1.1 交付记录\n\n交付时间：{NOW}。状态：已交付，待用户自行游戏内测试；字体预览已批准，尚未收到本补丁的游戏内验收结论。\n\n补丁工具：`{EXE}`\n\n配套发布包：`{archive_path}`\n\nEXE 大小：{EXE.stat().st_size:,} 字节。SHA256：`{EXPECTED_EXE}`。\n\nZIP SHA256：`{digest(archive_path)}{_ptp_config.value('text_data_53cb8ff718')}{evidence}`。v0.1.0为作废候选，不作为交付版本。原始游戏、译库、工作目录及中间产物全部保留；本轮没有执行清理或移入回收站。\n"
    (REPORT / '最终交付记录_v0.1.1.md').write_text(report_text, encoding='utf-8')
    message = f"最终v0.1.1已交付至PSP成品目录：{EXE.name}及配套ZIP/说明/许可/校验清单。EXE SHA256 {EXPECTED_EXE}{_ptp_config.value('text_data_6e57344d78')}"
    for path in [REPORT / '进度.md', Path(_ptp_config.value('input_9a494f11ca'))]:
        with path.open('a', encoding='utf-8') as stream:
            stream.write(f'\n- {NOW} 《おもちゃ箱の国のアリス》PSP：{message}\n')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
