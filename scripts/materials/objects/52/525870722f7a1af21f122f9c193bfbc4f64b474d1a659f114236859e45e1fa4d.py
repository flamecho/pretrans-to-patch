"""Archive the proven resource-free runtime and derive portable tests."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import ast
import hashlib
import json
from pathlib import Path
import shutil
from closeout_support import CLOSEOUT, EXTENSION, REPORT, WORK, save, stage

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def main():
    stage('归档已验收的无游戏数据ISO读取器与COPY/ZLIB增长核心；把项目专用生成器改为显式配置的模板扩展，保留原等长模板。')
    EXTENSION.mkdir(parents=True, exist_ok=True)
    for name in ('patch_engine.py', 'iso_files.py'):
        source, target = (WORK / name, EXTENSION / name)
        assert not target.exists()
        for key in ('chronostasia', 'miyako'):
            release = json.loads((WORK / key / 'release/发布清单.json').read_text('utf-8'))
            assert sha(source) == release['build_sources'][name]
        shutil.copy2(source, target)
    original = (WORK / 'verify_compat.py').read_text('utf-8-sig')
    tree = ast.parse(original)
    functions = {node.name: ast.get_source_segment(original, node) for node in tree.body if isinstance(node, ast.FunctionDef)}
    selected = ['sha', 'independent_key', 'independently_read', 'assert_inventory', 'make_iso', 'update_volume', 'separate_joliet_copy', 'split_extent', 'call_app']
    header = '"""Resource-free tests for the optional PSP file-copy/growth extension."""\nimport argparse\nimport hashlib\nimport io\nimport json\nfrom pathlib import Path, PurePosixPath\nimport re\nimport shutil\nimport struct\nimport subprocess\nimport sys\nimport zipfile\nimport zlib\nimport pycdlib\nfrom iso_files import ISOImage\nfrom build_payload import build\nSECTOR = 2048\nFORMAT = "PSP_ISO_FILE_COPY_ZLIB_V2"\n\ndef save(path, value):\n    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\\n", "utf-8")\n\ndef stage(message):\n    print(message, flush=True)\n\n'
    prefix = 'def run_synthetic():\n    root = WORK\n    assert not root.exists(), "Keep previous fixtures; use a fresh --workdir"\n    root.mkdir(parents=True)\n    project = root / "project"\n    before = {"/UMD_DATA.BIN": b"RESOURCE_FREE_TEST", "/PSP_GAME/EQUAL.BIN": bytes(range(256)) * 512,\n              "/PSP_GAME/GROW.BIN": bytes(range(256)) * 768}\n    after = dict(before)\n    after["/PSP_GAME/EQUAL.BIN"] = before["/PSP_GAME/EQUAL.BIN"][:3000] + b"A" * 3200 + before["/PSP_GAME/EQUAL.BIN"][6200:]\n    after["/PSP_GAME/GROW.BIN"] = before["/PSP_GAME/GROW.BIN"] + b"GROWTH" * 1000\n    source = root / "source.iso"\n    make_iso(source, before)\n    replacements = root / "replacements"\n    for name in before:\n        if before[name] != after[name]:\n            path = replacements / name.lstrip("/")\n            path.parent.mkdir(parents=True, exist_ok=True)\n            path.write_bytes(after[name])\n    try:\n        build(source, replacements, root / "guard_refused", "合成测试", "SYNTHETIC", "test")\n    except ValueError as error:\n        assert "--allow-growth" in str(error) and not (root / "guard_refused").exists()\n    else:\n        raise AssertionError("Growth requires deliberate extension selection")\n    build(source, replacements, project, "纯合成兼容验证", "SYNTHETIC", "test", allow_growth=True)\n    expected = [{"path": name, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()} for name, data in after.items()]\n    successes, failures = [], [{"case": "builder_growth_guard", "error": "Explicit --allow-growth required"}]\n'
    suffix = functions['run_synthetic'].split('    successes, failures = [], []\n', 1)[1]
    marker = '    for label, value in (("primary_joliet", source), ("growth_multiextent_and_distinct_equal_alias", alternate)):'
    assert marker in suffix
    suffix = suffix.replace(marker, '    equal_multi = root / "equal_multiextent.iso"\n    shutil.copyfile(source, equal_multi)\n    split_extent(equal_multi, "/PSP_GAME/EQUAL.BIN", 4096)\n    for label, value in (("primary_joliet", source), ("growth_multiextent_and_distinct_equal_alias", alternate), ("equal_multiextent", equal_multi)):', 1)
    marker = '    with (project / "payload.zip").open("ab") as stream:'
    assert marker in suffix
    suffix = suffix.replace(marker, '    saved_payload = (project / "payload.zip").read_bytes()\n' + marker, 1)
    marker = '    reject("embedded_payload_corruption", ["--self-check"])\n'
    assert marker in suffix
    suffix = suffix.replace(marker, marker + '    (project / "payload.zip").write_bytes(saved_payload)\n', 1)
    marker = '    result = {"status": "PASS", "resource_free": True, "successes": successes, "refusals": failures, "runtime_tested": False}'
    assert marker in suffix
    suffix = suffix.replace(marker, '    exe_evidence = None\n    if BUILD_EXE:\n        with (root / "exe-build.log").open("w", encoding="utf-8") as log:\n            subprocess.run([sys.executable, str(project / "build_windows.py"), "--name", "project"], check=True, stdout=log, stderr=subprocess.STDOUT, timeout=300)\n        exe = project / "dist/project.exe"\n        subprocess.run([str(exe), "--self-check", "--result-json", str(root / "exe-self-check.json")], check=True, timeout=60)\n        subprocess.run([str(exe), "--gui-self-test", str(root / "exe-gui.json")], check=True, timeout=60)\n        gui = json.loads((root / "exe-gui.json").read_text("utf-8"))\n        assert gui["mapped"] and gui["all_widgets_fit"] and gui["buttons"] == ["浏览…", "生成汉化 ISO"]\n        output = root / "exe_multiextent_patched.iso"\n        code, applied = call_app(project, ["--apply", alternate, output], root / "exe-apply.json")\n        assert code == 0 and applied["status"] == "PASS"\n        assert_inventory(output, expected)\n        exe_evidence = {"sha256": sha(exe), "size": exe.stat().st_size, "actual_gui_and_generation_passed": True}\n    result = {"status": "PASS", "resource_free": True, "successes": successes, "refusals": failures, "windows_exe": exe_evidence, "runtime_tested": False}', 1)
    suffix = suffix.replace('REPORT / "通用扩展合成验证.json"', 'REPORT / "extension-test-report.json"')
    footer = '\n\nif __name__ == "__main__":\n    parser = argparse.ArgumentParser(description=__doc__)\n    parser.add_argument("--workdir", type=Path, required=True)\n    parser.add_argument("--build-exe", action="store_true")\n    args = parser.parse_args()\n    WORK = REPORT = args.workdir.resolve()\n    BUILD_EXE = args.build_exe\n    run_synthetic()\n'
    test = header + '\n\n'.join((functions[name] for name in selected)) + '\n\n' + prefix + suffix + footer
    for forbidden in ('chronostasia', 'miyako', _ptp_config.value('input_f4b30af35b'), 'ULJM', 'task_support'):
        assert forbidden not in test
    ast.parse(test)
    target = EXTENSION / 'test_extension.py'
    assert not target.exists()
    target.write_text(test, 'utf-8')
    for path in EXTENSION.glob('*.py'):
        ast.parse(path.read_text('utf-8-sig'))
    save(CLOSEOUT / '通用扩展源码身份.json', {'extension': str(EXTENSION), 'runtime_bytes_equal_accepted_sources': True, 'files': [{'path': str(p), 'size': p.stat().st_size, 'sha256': sha(p)} for p in sorted(EXTENSION.glob('*.py'))], 'no_title_constants_or_game_resources': True})
    print(json.dumps({'extension': str(EXTENSION), 'files': [p.name for p in EXTENSION.glob('*.py')]}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
