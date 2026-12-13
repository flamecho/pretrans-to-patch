"""Package the reviewed native PSP delta and its truthful release records."""
import _ptp_source_config_664804aeb3 as _ptp_config
from datetime import datetime
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import zipfile
from hyakki_intake import WORK, REPORT, save_json, sha256, progress
VERSION = '0.1.0'
PROJECT = WORK / 'patcher_v0_1_0'
STAGE = WORK / 'release_v0_1_0'
DELIVERY = Path(_ptp_config.value('input_fad9960110'))
NAME = '百鬼夜行_怪談ロマンス_PSP_简体中文补丁_v0.1.0_20261208'
FONT_ROOT = Path(_ptp_config.value('input_b84ab22436'))
RUNTIME = Path(sys.base_prefix)
SKILL = Path(_ptp_config.value('input_a9bd5e0302'))

def text(name, value):
    (STAGE / name).write_text(value, encoding='utf-8-sig')

def copy(source, name=None):
    shutil.copyfile(source, STAGE / (name or source.name))

def read(name):
    return json.loads((REPORT / name).read_text('utf-8'))

def main():
    native = read('final_native_release_closure.json')
    compatibility = read('补丁器验证_v0.1.0/actual_exe_compatibility.json')
    gui = read('补丁器验证_v0.1.0/gui_generation_v0_1_0.json')
    assert native['status'] == compatibility['status'] == gui['status'] == 'PASS'
    exe = PROJECT / 'dist/百鬼夜行_简体中文补丁.exe'
    exe_hash = sha256(exe.read_bytes())
    assert exe_hash == compatibility['exe_sha256'] == gui['exe_sha256']
    STAGE.mkdir()
    DELIVERY.mkdir(exist_ok=True, parents=True)
    archive_path = DELIVERY / (NAME + '.zip')
    assert not archive_path.exists()
    copy(exe)
    manifest = json.loads((PROJECT / 'manifest.json').read_text('utf-8'))
    source_inventory = {'disc_id': 'ULJM06184', 'identity_rule': manifest['identity_rule'], 'whole_iso_sha256_audit_only': compatibility['source_iso_sha256'], 'files': [{'path': r['path'], 'size': r['source_size'], 'sha256': r['source_sha256']} for r in manifest['files']]}
    save_json(STAGE / '原版内部文件清单.json', source_inventory)
    save_json(STAGE / '目标内部文件清单.json', {'disc_id': 'ULJM06184', 'version': VERSION, 'files': [{'path': r['path'], 'size': r['target_size'], 'sha256': r['target_sha256'], 'changed': 'operations' in r} for r in manifest['files']]})
    text('使用说明.txt', _ptp_config.value('text_data_bf8691823a'))
    copy(REPORT / '字体预览_v2/00_用户修订_修改前后十字对比.png', '已确认字体_十字对比.png')
    copy(REPORT / '字体预览_v2/用户批准与冻结.json', '字体批准记录.json')
    copy(FONT_ROOT / '字体修订来源与授权.json', '字体来源与授权.json')
    for name in ('LICENSE-LXGW975Yuan.txt', 'LICENSE-ResourceHanRounded.md', 'LICENSE-SourceHanSerif.txt'):
        copy(FONT_ROOT / name)
    copy(WORK / 'translation_database/说明.txt', '译库原始说明.txt')
    copy(WORK / 'translation_database/LICENSE', '译库原始许可证.txt')
    copy(RUNTIME / 'LICENSE.txt', 'LICENSE-Python.txt')
    copy(RUNTIME / 'tcl/tk8.6/license.terms', 'LICENSE-Tk.txt')
    copy(RUNTIME / 'Lib/site-packages/pyinstaller-6.22.3.dist-info/licenses/COPYING.txt', 'LICENSE-PyInstaller.txt')
    tcl = RUNTIME / 'tcl/tcl8.6/license.terms'
    if tcl.exists():
        copy(tcl, 'LICENSE-Tcl.txt')
    else:
        text('LICENSE-Tcl说明.txt', '本工具随Python 3.13.17发行的Tcl/Tk 8.6运行库分发；Python与Tk许可证原文附于本包。\n')
    donor = read('translation_archive_inventory.json')
    provenance = {'game': '百鬼夜行 ～怪談ロマンス～', 'platform': 'PSP', 'disc_id': 'ULJM06184', 'version': VERSION, 'date': '2026-12-08', 'font_approval': '用户已确认v2方案', 'donor_archive': Path(donor['archive']).name, 'donor_archive_sha256': donor['archive_sha256'], 'donor_provenance': 'Deepseek-V3-250324 machine translation; unproofread supplied database; rengong is the storage field', 'donor_database_sha256': next((r['sha256'] for r in donor['extracted'] if r['name'].endswith('.sqlite'))), 'direct_model_supplements_unique_sources': 756, 'external_translation_api_used': False, 'all_story_human_proofread': False, 'image_text_translation': False, 'template': 'pretrans-to-patch/assets/psp-iso-patcher-template; file-copy-growth extension', 'python': sys.version, 'pyinstaller': '6.22.3', 'exe_sha256': exe_hash, 'native_growth_contract': 'Native CRI TOC sizes/offsets read by original CPU functions; authenticated DATA0.DNS plaintext equals CPK', 'runtime_tested': False}
    save_json(STAGE / '制作来源与范围.json', provenance)
    evidence = {'status': 'PASS_STATIC_AND_PATCH_TOOL', 'native': native, 'patcher_layouts_and_refusals': compatibility, 'patcher_gui_generation': {k: v for k, v in gui.items() if k != 'output'}, 'known_limitations': ['未进行游戏/模拟器/实机测试', '译库机翻未全剧情人工校对', '图片文字按用户要求不翻译'], 'runtime_tested': False}
    save_json(STAGE / '验证结果.json', evidence)
    with zipfile.ZipFile(STAGE / '补丁器复现源码.zip', 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name in ('patcher.py', 'patch_engine.py', 'iso_files.py', 'build_windows.py', 'patcher_config.json', 'payload.zip', 'pyinstaller_check_manifest.json'):
            archive.write(PROJECT / name, name)
        archive.writestr('requirements.txt', 'pyinstaller==6.22.3\n')
        archive.writestr('复现说明.txt', _ptp_config.value('text_data_a3c969c73f').encode('utf-8'))
    (STAGE / 'SHA256SUMS.txt').write_text(''.join((f'{sha256(p.read_bytes())}  {p.name}\n' for p in sorted(STAGE.iterdir()))), 'utf-8')
    with zipfile.ZipFile(archive_path, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(STAGE.iterdir()):
            archive.write(path, path.name)
    module_spec = importlib.util.spec_from_file_location('verify_bundle', SKILL / 'scripts/verify_release_bundle_zip.py')
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    zip_proof = module.verify_bundle(archive_path, STAGE)
    save_json(REPORT / 'final_zip_member_proof.json', zip_proof)
    outer = {'archive': str(archive_path), 'size': archive_path.stat().st_size, 'sha256': sha256(archive_path.read_bytes()), 'members': len(zip_proof['members']), 'exe_sha256': exe_hash, 'runtime_tested': False}
    save_json(REPORT / 'final_delivery_candidate.json', outer)
    progress('正式ZIP已写入PSP交付目录并完成成员/CRC/哈希回读；继续从已封装ZIP提取补丁器与复现源码，验证最终封装身份和重建输出。')
    print(json.dumps(outer, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
