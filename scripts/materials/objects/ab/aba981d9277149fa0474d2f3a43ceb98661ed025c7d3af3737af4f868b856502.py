"""Read back actual final ZIP, operate its EXE, rebuild packaged sources."""
import _ptp_source_config_ff0a6e10c6 as _ptp_config
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile
WORK = Path(__file__).resolve().parent.parent

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def main():
    release = json.loads((WORK / 'reports/gui_release_v130_zip_proof.json').read_text('utf-8'))
    directory = WORK / 'gui_final_v130_发布包回读'
    directory.mkdir(exist_ok=False)
    archive_path = Path(release['zip'])
    assert sha(archive_path) == release['sha256']
    with zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        assert archive.testzip() is None
        assert len(names) == len(set(names)) == release['members']
        for name in names:
            path = Path(name)
            assert '..' not in path.parts and (not path.is_absolute()) and (not path.drive)
        archive.extractall(directory)
    root = directory / Path(release['release_directory']).name
    checksums = dict(((line[66:], line[:64]) for line in (root / 'SHA256SUMS.txt').read_text('utf-8').splitlines()))
    actual = {path.relative_to(root).as_posix(): path for path in root.rglob('*') if path.is_file() and path.name != 'SHA256SUMS.txt'}
    assert set(checksums) == set(actual)
    for name, path in actual.items():
        assert sha(path) == checksums[name], name
    manifest = json.loads((root / '发布清单.json').read_text('utf-8'))
    assert set(manifest['files']) == set(actual) - {'发布清单.json'}
    for name, row in manifest['files'].items():
        assert row['sha256'] == sha(root / name) and row['bytes'] == (root / name).stat().st_size
    sys.path.insert(0, str(root / '构建源码'))
    from gui_harness import Gui, inspect_pe
    from iso_verify import verify_output
    identity = json.loads((root / '构建源码/file_manifest.json').read_text('utf-8'))
    exe = root / Path(release['exe']).name
    assert sha(exe) == release['exe_sha256']
    source = WORK / 'gui_tests_v120_b/目录和文件全部重排_Joliet.iso'
    original = Path(_ptp_config.value('input_ea72a49f77'))
    before = (sha(source), source.stat().st_mtime_ns)
    original_before = (sha(original), original.stat().st_mtime_ns)
    assert original_before[0] == '2b054d315ede52fb1ae58f571fdabe751ab1283adc90ad4a1b31c25fd3e9fcdf'
    proof = dict(final_zip_sha256=sha(archive_path), packaged_exe_sha256=sha(exe), pe=inspect_pe(exe), game_runtime_tested=False, runtime_tested=False, zip_crc_names_and_all_hashes_verified=True, packaged_source_directory=str(root / '构建源码'))

    def save():
        (directory / 'final_packaged_proof.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding='utf-8')
    gui = Gui(exe)
    try:
        target = directory / '包内程序实际合成_汉化.iso'
        result = gui.apply(source, target)
        assert '完成：' in result['status'] and result['open_output_enabled'], result
        assert result['progress'][-1]['percent'] == 100
        result['independent'] = verify_output(source, target, identity)
        assert result['independent']['sha256'] == '1d4fe333c3d46ddc39d89d83c0587e5f3fd258537a41b4750ef800b875a815bf'
        gui.screenshot(directory / '包内实际程序_完成.png')
        proof['actual_packaged_gui_application'] = result
    finally:
        save()
        gui.close()
    command = ['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(root / '构建源码/build.ps1'), '-Toolchain', _ptp_config.value('input_139033ea1c'), '-OutputDirectory', str(directory / '中文构建输出')]
    built = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
    try:
        build_log = built.stdout.decode('utf-8')
    except UnicodeDecodeError:
        build_log = built.stdout.decode('mbcs')
    (directory / '发布包源码构建日志.txt').write_text(build_log, encoding='utf-8')
    assert built.returncode == 0, build_log
    rebuilt = directory / '中文构建输出' / exe.name
    assert sha(rebuilt) == sha(exe)
    proof['packaged_source_powershell51_build_identical'] = True
    proof['rebuilt_sha256'] = sha(rebuilt)
    proof['test_input_preserved'] = (sha(source), source.stat().st_mtime_ns) == before
    proof['original_iso_preserved'] = (sha(original), original.stat().st_mtime_ns) == original_before
    assert proof['test_input_preserved'] and proof['original_iso_preserved']
    assert sha(archive_path) == release['sha256']
    proof['all_passed'] = True
    save()
    print(json.dumps({key: value for key, value in proof.items() if key != 'actual_packaged_gui_application'}, ensure_ascii=True, indent=2))
if __name__ == '__main__':
    main()
