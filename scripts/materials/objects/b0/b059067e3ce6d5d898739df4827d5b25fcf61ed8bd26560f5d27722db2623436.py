"""Use the requested reference window while freezing the proven patch core."""
import _ptp_source_config_6ea5c80753 as _ptp_config
import ast
import hashlib
import json
from pathlib import Path
import shutil
import zipfile
from intake import WORK, BASE, REPORT, DEST, record
REFERENCE = Path(_ptp_config.value('input_1d4195fa2a'))
REFERENCE_ZIP = DEST / 'Solomon_Ring_Wind_PSP_简体中文补丁_20261206.zip'
OLD_ZIP = DEST / 'スカーレッドライダーゼクス_STARDUST_LOVERS_PSP_简体中文补丁_v0.1.2.zip'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def main():
    record(_ptp_config.value('text_data_d267c621da'))
    assert sha(OLD_ZIP.read_bytes()) == '8aa398b667fb1645d656a2031925f3ef70e8a2b06948ec1e588e50bd19eec002'
    reference = REFERENCE.read_text('utf-8')
    with zipfile.ZipFile(REFERENCE_ZIP) as archive:
        assert archive.read('补丁工具源码.py') == REFERENCE.read_bytes()
    old = (BASE / 'patcher.py').read_text('utf-8')
    ref_tree, old_tree = (ast.parse(reference), ast.parse(old))
    gui = ast.get_source_segment(reference, next((n for n in ref_tree.body if isinstance(n, ast.FunctionDef) and n.name == 'gui')))
    gui = gui[:gui.index('    if probe_report:')] + '    root.mainloop()\n'
    gui = gui.replace('def gui(probe_report=None):', 'def gui():')
    gui = gui.replace('ULJM06202', 'ULJM-06007')
    gui = gui.replace('result = apply_patch(selected_source, selected_target, lambda n, t:', 'result = transform(selected_source, selected_target, lambda n, t:')
    gui = gui.replace('events.put(("progress", (n, t)))', 'events.put(("progress", (n / 100, t)))')
    helper = ast.get_source_segment(reference, next((n for n in ref_tree.body if isinstance(n, ast.FunctionDef) and n.name == 'default_output')))
    original_gui = next((n for n in old_tree.body if isinstance(n, ast.FunctionDef) and n.name == 'gui'))
    lines = old.splitlines(keepends=True)
    code = ''.join(lines[:original_gui.lineno - 1]) + helper + '\n\n\n' + gui + ''.join(lines[original_gui.end_lineno:])
    code = code.replace('VERSION = "0.1.2"', 'VERSION = "0.1.3"')
    new_tree = ast.parse(code)
    new_functions = {n.name: n for n in new_tree.body if isinstance(n, ast.FunctionDef)}
    frozen = []
    for node in old_tree.body:
        if isinstance(node, ast.FunctionDef) and node.name != 'gui':
            assert ast.dump(node, include_attributes=False) == ast.dump(new_functions[node.name], include_attributes=False), node.name
            frozen.append(node.name)
    removed = ['内部文件校验版', '兼容不同镜像布局', '将生成新的汉化镜像；请预留', '按内部游戏文件核对版本，兼容', '补丁未经过游戏运行实测，图片内文字保留原样。']
    assert all((text not in gui for text in removed))
    assert 'v0.1.' not in gui and '风之章' not in gui and ('ULJM06202' not in gui)
    assert 'n / 100' in gui and 'status = tk.StringVar(value="")' in gui
    (WORK / 'patcher.py').write_text(code, 'utf-8')
    shutil.copyfile(BASE / 'iso_files.py', WORK / 'iso_files.py')
    stage = WORK / 'build/release_inputs'
    assert not stage.exists()
    stage.mkdir(parents=True)
    shutil.copyfile(BASE / 'build/release_inputs/payload.zip', stage / 'payload.zip')
    assert sha((stage / 'payload.zip').read_bytes()) == 'ccc84ef3fa0c05c2ce5cb283607b12b2e997f5c5a62612b9f6d2e8cd1ea11b66'
    checker = json.loads((BASE / 'pyinstaller_check_manifest.json').read_text('utf-8'))
    checker['required_strings'] += ['原版 ISO', '输出 ISO', '浏览…', '生成汉化 ISO', '_简体中文.iso']
    checker['forbidden_strings'] = removed + ['风之章', 'ULJM06202']
    (WORK / 'pyinstaller_check_manifest.json').write_text(json.dumps(checker, ensure_ascii=False, indent=2), 'utf-8')
    evidence = {'status': 'PASS', 'scope': 'window-only revision', 'previous_zip_sha256': sha(OLD_ZIP.read_bytes()), 'reference_zip': str(REFERENCE_ZIP), 'reference_source_matches_packaged_source': True, 'reference_zip_sha256': sha(REFERENCE_ZIP.read_bytes()), 'frozen_functions': frozen, 'iso_reader_identical': (WORK / 'iso_files.py').read_bytes() == (BASE / 'iso_files.py').read_bytes(), 'embedded_game_payload_identical': True, 'removed_gui_strings': removed, 'default_output': 'input stem + _简体中文.iso, next to source', 'runtime_tested': False}
    (REPORT / '界面修订与冻结核验.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2), 'utf-8')
    gui_test = (BASE / 'verify_patcher_gui.py').read_text('utf-8').replace('v0.1.2', 'v0.1.3')
    gui_test = gui_test.replace(_ptp_config.value('original_text_22b3a429ee'), _ptp_config.value('replacement_text_6cbe7d7c99'))
    (WORK / 'verify_patcher_gui.py').write_text(gui_test, 'utf-8')
    print(json.dumps(evidence, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
