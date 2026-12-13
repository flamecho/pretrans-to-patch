"""Seal the corrected scoped release and its reproducible audit records."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_461353dc2a as _ptp_config
from datetime import datetime, timedelta, timezone
from pathlib import Path
import hashlib
import importlib.util
import json
import shutil
import zipfile
from revision_support import WORK, REPORT, progress, save
RELEASE = WORK / 'release_v0_2_0'
PROJECT = RELEASE / 'patcher'
VERIFY = RELEASE / 'verification'
OUTPUT = Path(_ptp_config.value('input_6e3e390dc6'))
STEM = '玩具箱之国的爱丽丝_PSP_简体中文补丁_v0.2.0_20261208'
EVIDENCE = REPORT / '发布核验_v0.2.0'
EXE = OUTPUT / (STEM + '.exe')
ZIP = OUTPUT / (STEM + '.zip')

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def main():
    compatibility = json.loads((VERIFY / 'compatibility.json').read_text('utf-8'))
    gui = json.loads((VERIFY / 'gui_v2/result.json').read_text('utf-8'))
    native = json.loads((VERIFY / 'native_readback.json').read_text('utf-8'))
    manifest_path = OUTPUT / (STEM + '_发布清单.json')
    guide_path = OUTPUT / (STEM + '_使用说明.txt')
    manifest = json.loads(manifest_path.read_text('utf-8'))
    assert sha(EXE) == manifest['exe']['sha256'] == sha(RELEASE / 'patcher/dist/Alice_Toybox_PSP_v0.2.0_20261208.exe')
    assert compatibility['status'] == gui['status'] == native['status'] == 'PASS'
    assert len(compatibility['layouts']) == 5 and len(compatibility['refusals']) == 8
    manifest['scope']['dialogue_and_system_text'] = '对白译文与系统提示译文沿用v0.1.1；对白行布局按本版统一Bold字库重新核对，姓名连接符使用已请求的全角步长中点。系统提示文案本版未修改。'
    manifest['base_iso_sha256'] = compatibility['original_input_sha256']
    guide_path.write_text(f"{_ptp_config.value('text_data_367fdb7d66')}", encoding='utf-8')
    save(manifest_path, manifest)
    bundle = RELEASE / 'delivery_bundle'
    assert bundle.is_dir()
    for name in (manifest_path.name, guide_path.name):
        shutil.copyfile(OUTPUT / name, bundle / name)
    candidates = RELEASE / 'candidates'
    candidates.mkdir(exist_ok=True)
    if ZIP.exists():
        first = candidates / (STEM + '_initial_scope_note.zip')
        assert not first.exists()
        first_hash = sha(ZIP)
        shutil.move(str(ZIP), str(first))
    else:
        first = None
        first_hash = None
    with zipfile.ZipFile(ZIP, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(bundle.iterdir()):
            archive.write(path, path.name)
    verifier_path = Path(_ptp_config.value('input_0590c40c08'))
    verifier = load('alice_revision_final_bundle_verifier', verifier_path)
    bundle_check = verifier.verify_bundle(ZIP, bundle)
    assert bundle_check['status'] == 'PASS'
    readback_dir = RELEASE / 'zip_readback_final'
    readback_dir.mkdir(exist_ok=True)
    with zipfile.ZipFile(ZIP) as archive:
        archive.extract(EXE.name, readback_dir)
    assert sha(readback_dir / EXE.name) == sha(EXE)
    payload_verifier = load('alice_revision_final_payload_verifier', verifier_path.with_name('verify_pyinstaller_payloads.py'))
    embedded = payload_verifier.verify(readback_dir / EXE.name, json.loads((PROJECT / 'pyinstaller_check_manifest.json').read_text('utf-8')))
    save(EVIDENCE / 'release_bundle_verification.json', bundle_check)
    save(EVIDENCE / 'sealed_exe_payload_verification.json', embedded)
    evidence_files = [(VERIFY / 'compatibility.json', EVIDENCE / 'actual_exe_compatibility.json'), (VERIFY / 'gui_v2/result.json', EVIDENCE / 'gui_generation.json'), (VERIFY / 'native_readback.json', EVIDENCE / 'native_readback.json'), (VERIFY / 'exe_embedded.json', EVIDENCE / 'exe_embedded.json'), (RELEASE / 'native_build.json', EVIDENCE / 'native_build.json'), (WORK / 'speaker_nameplates_20261208/manifest.json', EVIDENCE / 'nameplate_manifest.json'), (WORK / 'text_audit/full_font_manifest.json', EVIDENCE / 'font_manifest.json')]
    for source, target in evidence_files:
        shutil.copyfile(source, target)
    for path in sorted((VERIFY / 'layouts').glob('apply_*.json')) + sorted((VERIFY / 'layouts').glob('refusal_*.json')):
        shutil.copyfile(path, EVIDENCE / path.name)
    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    summary = {'status': 'DELIVERED_STATICALLY_VERIFIED_RUNTIME_PENDING', 'created_at': now, 'exe': {'file': EXE.name, 'bytes': EXE.stat().st_size, 'sha256': sha(EXE)}, 'zip': {'file': ZIP.name, 'bytes': ZIP.stat().st_size, 'sha256': sha(ZIP)}, 'zip_members': bundle_check['member_count'], 'zip_crc_hash_check': 'PASS', 'embedded_exe_in_sealed_zip': 'PASS', 'iso_layouts_passed': 5, 'refusal_cases_passed': 8, 'gui_generated_iso_and_45_files_passed': True, 'nameplates_independent_readback': 94, 'font_faces_independent_readback': 4, 'runtime_tested': False, 'game_or_emulator_launched': False, 'user_game_acceptance': False, 'original_inputs_preserved': True, 'cleanup_performed': False, 'evidence': str(EVIDENCE), 'preserved_initial_package_candidate': {'path': str(first), 'sha256': first_hash} if first else None}
    save(EVIDENCE / '最终交付核验.json', summary)
    save(OUTPUT / (STEM + '_最终交付核验.json'), summary)
    (OUTPUT / (STEM + '.sha256.txt')).write_text(f'{sha(EXE)} *{EXE.name}\n{sha(ZIP)} *{ZIP.name}\n', encoding='utf-8')
    (REPORT / '最终交付记录_v0.2.0.md').write_text(f"# 玩具箱之国的爱丽丝 PSP 简体中文补丁 v0.2.0\n\n交付时间：{now}{_ptp_config.value('text_data_eda7a0a812')}{sha(EXE)}`。ZIP SHA256：`{sha(ZIP)}`。\n\n补丁工具：`{EXE}`\n\n配套发布包：`{ZIP}`\n\n证据目录：`{EVIDENCE}`\n\n游戏未启动，`runtime_tested: false`。旧版、原始输入及工作资料保留；没有执行清理或移入回收站。\n", encoding='utf-8')
    state_path = REPORT / '当前阶段.json'
    state = json.loads(state_path.read_text(encoding='utf-8-sig'))
    state.update({'updated_at': now, 'phase': 'v0.2.0静态验证交付，待用户游戏内测试', 'active_revision_work': str(WORK), 'release_version': 'v0.2.0', 'release_exe': str(EXE), 'release_zip': str(ZIP), 'release_exe_sha256': sha(EXE), 'release_zip_sha256': sha(ZIP), 'changed_nameplate_images': 94, 'translated_story_choices': 469, 'runtime_tested': False, 'user_game_acceptance': False, 'cleanup_performed': False, 'release_evidence': str(EVIDENCE)})
    save(state_path, state)
    progress(f'《おもちゃ箱の国の爱丽丝》PSP v0.2.0已静态核验并交付：{EXE.name}及配套ZIP；94张名札、469条选项，5种ISO布局/8项拒绝检查、实际GUI生成及45文件、PGF/GIM独立回读通过。EXE SHA256 {sha(EXE)}；游戏运行测试待用户进行，runtime_tested:false；原始材料与旧版保留。')
    print(json.dumps(summary, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
