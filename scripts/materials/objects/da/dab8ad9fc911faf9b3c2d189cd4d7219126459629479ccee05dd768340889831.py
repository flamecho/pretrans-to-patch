"""Read back a title-only UI revision without rebuilding game resources."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import hashlib
import importlib.util
import json
import shutil
import subprocess
import zipfile
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_b2081d5d8f'))
HELPERS = Path(_ptp_config.value('input_dc1d7b92d5'))
DELIVERY = Path(_ptp_config.value('input_89d0b78d9d'))
TITLE = "Solomon's Ring ～地之章～ 简体中文补丁"

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def helper(name):
    spec = importlib.util.spec_from_file_location(name, HELPERS / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def main():
    stage = WORK / 'build/title_no_version/release'
    exe = stage / 'Solomon_Ring_Earth_SC_Patcher.exe'
    payload_hash = '0d25a1571ab2894881ef2fd659d4c01e5424c8582f576919d5d8970b53b164ac'
    assert sha(stage / 'patch.srd') == payload_hash
    gui_path = REPORT / 'patcher-gui-no-version.json'
    subprocess.run([str(exe), '--gui-self-test', str(gui_path)], check=True, timeout=40)
    gui = json.loads(gui_path.read_text(encoding='utf-8'))
    assert gui['title'] == TITLE and gui['mapped'] and gui['payload_checked']
    manifest = {'embedded_payloads': {'patch.srd': {'size': (stage / 'patch.srd').stat().st_size, 'sha256': payload_hash}}, 'required_members': ['_tkinter.pyd', '_tcl_data/init.tcl', '_tk_data/tk.tcl'], 'app_entry': 'patcher_app_v101', 'required_strings': [TITLE, '_简体中文.iso', payload_hash], 'forbidden_strings': ['v1.0.1', '支持的原版大小：356,909,056 字节。生成时自动核对完整 SHA-256。']}
    embedded = helper('verify_pyinstaller_payloads').verify(exe, manifest)
    old_stage = WORK / 'build/v1.0.1/release'
    source = (stage / '补丁工具源码.py').read_text(encoding='utf-8')
    old_source = (old_stage / '补丁工具源码.py').read_text(encoding='utf-8')
    assert source == old_source.replace(TITLE + ' v1.0.1', TITLE)
    public = json.loads((stage / 'release_manifest.json').read_text(encoding='utf-8'))
    public.update(installer_sha256=sha(exe), display_title=TITLE, cosmetic_revision='title_no_version', game_delta_identical_to_v1_0_1=True)
    (stage / 'release_manifest.json').write_text(json.dumps(public, ensure_ascii=False, indent=2), encoding='utf-8')
    summary = json.loads((stage / '验证摘要.json').read_text(encoding='utf-8'))
    summary['gui'] = gui
    summary['title_only_revision'] = {'game_payload_identical': True, 'application_source_diff': 'TITLE constant only', 'game_rebuild_or_iso_regeneration': False}
    (stage / '验证摘要.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    (stage / 'SHA256SUMS.txt').write_text('\n'.join((f'{sha(p)}  {p.name}' for p in sorted(stage.iterdir()) if p.is_file() and p.name != 'SHA256SUMS.txt')) + '\n', encoding='utf-8')
    archive_path = DELIVERY / 'Solomon_Ring_Earth_PSP_简体中文补丁_标题调整_20261206.zip'
    with zipfile.ZipFile(archive_path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for p in sorted(stage.iterdir()):
            archive.write(p, p.name)
    zipped = helper('verify_release_bundle_zip').verify_bundle(archive_path, stage)
    reread = WORK / 'build/title_no_version/readback'
    reread.mkdir(exist_ok=False)
    with zipfile.ZipFile(archive_path) as archive:
        for name in (exe.name, 'patch.srd'):
            (reread / name).write_bytes(archive.read(name))
    packaged = helper('verify_pyinstaller_payloads').verify(reread / exe.name, manifest)
    assert packaged['sha256'] == embedded['sha256']
    existing = DELIVERY / 'Solomon_Ring_Earth_PSP_v1.0.1_简体中文补丁_20261206'
    updated, update_note = ([], None)
    if existing.is_dir():
        changes = [p for p in stage.iterdir() if sha(p) != sha(existing / p.name)]
        for p in changes:
            assert sha(existing / p.name) == sha(old_stage / p.name), p.name
        backup = WORK / 'build/title_no_version/previous_extracted_files'
        backup.mkdir(exist_ok=False)
        for p in changes:
            shutil.copy2(existing / p.name, backup / p.name)
        try:
            changes.sort(key=lambda p: p.name != exe.name)
            for p in changes:
                shutil.copy2(p, existing / p.name)
                assert sha(p) == sha(existing / p.name)
                updated.append(p.name)
        except PermissionError as exc:
            update_note = 'Existing extracted program is in use; new ZIP is verified. ' + str(exc)
    result = {'zip': str(archive_path), 'bytes': archive_path.stat().st_size, 'sha256': sha(archive_path), 'display_title': TITLE, 'installer_sha256': sha(exe), 'payload_sha256': payload_hash, 'payload_identical_to_previous_release': True, 'only_code_change': 'TITLE constant', 'gui': gui, 'embedded': embedded, 'zip_verification': zipped, 'updated_existing_extracted_files': updated, 'update_note': update_note, 'existing_extracted_program': str(existing / exe.name), 'runtime_tested': False, 'game_resources_and_generated_iso_unchanged': True}
    (REPORT / '标题去版本号_交付.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    (DELIVERY / (archive_path.name + '.sha256')).write_text(f"{result['sha256']}  {archive_path.name}\n", encoding='utf-8')
    state_path = REPORT / '当前状态.json'
    state = json.loads(state_path.read_text(encoding='utf-8'))
    state['release_history'].append(state['final_release'])
    state['final_release'] = {**state['final_release'], **{k: result[k] for k in ('zip', 'bytes', 'sha256', 'installer_sha256', 'display_title')}, 'cosmetic_revision': 'title_no_version'}
    state['stage'] = 'delivered_no_version_in_tool_title'
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    for path in (REPORT / '进度.md', Path(_ptp_config.value('input_0a45d61697'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(f"\n- {stamp} [Solomon 地 PSP] 按用户截图去掉窗口/页面标题v1.0.1；源码仅TITLE常量变化，差分SHA保持{payload_hash}。GUI、EXE内嵌和最终ZIP回读通过，新包{archive_path}，SHA256{result['sha256']}。已有解压包更新{len(updated)}项，说明{update_note}。原游戏资源/ISO不变。\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ('embedded', 'zip_verification')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
