"""Pre-release GUI/dependency checks and same-content alternate-dump fixture."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import hashlib
import importlib.util
import io
import json
import subprocess
import zipfile
import pycdlib
from resume_intake import WORK, REPORT, save, progress

def sha_file(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def helper(name):
    root = Path(_ptp_config.value('input_4b7bc12463'))
    spec = importlib.util.spec_from_file_location(name, root / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def app_module():
    path = WORK / 'build/patcher/patcher_app_fire.py'
    spec = importlib.util.spec_from_file_location('fire_delta_patcher', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def main():
    stage = WORK / 'build/release'
    app = app_module()
    public = json.loads((stage / 'release_manifest.json').read_text(encoding='utf-8'))
    exe = stage / 'Solomon_Ring_Fire_SC_Patcher.exe'
    embedded = {'embedded_payloads': {'patch.srd': {'size': (stage / 'patch.srd').stat().st_size, 'sha256': sha_file(stage / 'patch.srd')}}, 'required_members': ['_tkinter.pyd', '_tcl_data/init.tcl', '_tk_data/tk.tcl'], 'app_entry': 'patcher_app_fire', 'required_strings': [public['payload_sha256'], "Solomon's Ring ～火之章～ 简体中文补丁", '_简体中文.iso'], 'forbidden_strings': ['ULJM06202', '风之章', 'ULJM06204', '地之章', 'v1.0.1', '支持的原版大小：']}
    save('patcher-embedded-manifest.json', embedded)
    save('patcher-embedded-verification.json', helper('verify_pyinstaller_payloads').verify(exe, embedded))
    gui_path = REPORT / 'patcher-gui-verification.json'
    subprocess.run([str(exe), '--gui-self-test', str(gui_path)], check=True, timeout=45)
    gui = json.loads(gui_path.read_text(encoding='utf-8'))
    assert gui['mapped'] and gui['visible_buttons'] == 2 and gui['payload_checked']
    assert gui['title'] == "Solomon's Ring ～火之章～ 简体中文补丁"
    assert not gui['game_launched']
    library = Path(pycdlib.__file__).resolve().parent
    checked_sources = 0
    with zipfile.ZipFile(stage / 'pycdlib_1.22.0_源代码.zip') as archive:
        assert archive.testzip() is None
        for info in archive.infolist():
            parts = info.filename.split('/')
            if parts[0] == 'pycdlib' and info.filename.endswith('.py'):
                assert archive.read(info) == library.joinpath(*parts[1:]).read_bytes(), info.filename
                checked_sources += 1
    assert checked_sources > 10
    save('packaging-dependencies.json', {'pycdlib_version': '1.22.0', 'bundled_source_files_equal_to_installed': checked_sources, 'source_zip_sha256': sha_file(stage / 'pycdlib_1.22.0_源代码.zip'), 'gui_dependencies_loaded': True, 'game_launched': False})
    intake = json.loads((REPORT / 'source-intake.json').read_text(encoding='utf-8'))
    source = Path(intake['iso']['path'])
    folder = WORK / 'build/compatibility'
    folder.mkdir(exist_ok=True)
    fixture = folder / '相同游戏文件_不同布局.iso'
    if not fixture.exists():
        iso = pycdlib.PyCdlib()
        iso.new(interchange_level=3, vol_ident='SOLOMON_FIRE_LAYOUT_CHECK')
        directories = set()
        for row in intake['iso_members']:
            parts = row['path'].upper().split('/')[1:-1]
            for i in range(1, len(parts) + 1):
                directories.add('/' + '/'.join(parts[:i]))
        for directory in sorted(directories, key=lambda name: (name.count('/'), name)):
            iso.add_directory(iso_path=directory)
        handles = []
        with source.open('rb') as stream:
            for row in reversed(intake['iso_members']):
                stream.seek(row['lba'] * 2048)
                data = stream.read(row['bytes'])
                assert len(data) == row['bytes']
                handle = io.BytesIO(data)
                handles.append(handle)
                iso.add_fp(handle, len(data), iso_path=row['path'].upper() + ';1')
        iso.write(str(fixture))
        iso.close()
        for handle in handles:
            handle.close()
        with fixture.open('ab') as stream:
            stream.write(bytes(4096))
        with fixture.open('r+b') as stream:
            stream.seek(288)
            stream.write(b'SC-FIRE-LAYOUT-FIXTURE')
    fixture_hash = sha_file(fixture)
    locations = app.iso_files(fixture)
    assert fixture.stat().st_size != source.stat().st_size and fixture_hash != intake['iso']['sha256']
    actual = next((row for row in intake['iso_members'] if row['path'].casefold() == '/psp_game/usrdir/data.dat'))
    assert locations['/psp_game/usrdir/data.dat']['offset'] != actual['lba'] * 2048
    payload = stage / 'patch.srd'
    reject = folder / 'tampered_must_not_exist.iso'
    eboot = locations['/psp_game/sysdir/eboot.bin']['offset']
    with fixture.open('r+b') as stream:
        stream.seek(eboot + 336)
        saved = stream.read(1)
        stream.seek(eboot + 336)
        stream.write(bytes((saved[0] ^ 1,)))
    try:
        try:
            app.apply_patch(fixture, reject, payload=payload)
            raise AssertionError('Altered EBOOT was accepted')
        except ValueError as error:
            assert 'EBOOT.BIN' in str(error) and (not reject.exists())
            rejection = str(error)
    finally:
        with fixture.open('r+b') as stream:
            stream.seek(eboot + 336)
            stream.write(saved)
    assert sha_file(fixture) == fixture_hash
    try:
        app.apply_patch(fixture, fixture, payload=payload)
        raise AssertionError('Source overwrite was accepted')
    except ValueError as error:
        overwrite = str(error)
    keep = folder / 'existing-output-must-stay.iso'
    if not keep.exists():
        keep.write_bytes(b'PRESERVE EXISTING OUTPUT')
    previous = keep.read_bytes()
    try:
        app.apply_patch(fixture, keep, payload=payload)
        raise AssertionError('Existing output overwrite was accepted')
    except ValueError:
        assert keep.read_bytes() == previous
    save('dump-compatibility-fixture.json', {'path': str(fixture), 'bytes': fixture.stat().st_size, 'sha256': fixture_hash, 'canonical_bytes': source.stat().st_size, 'locations': locations, 'same_content_alternate_layout_is_synthetic': True, 'modified_eboot_rejected': rejection, 'source_overwrite_rejected': overwrite, 'existing_output_preserved': True, 'final_package_application_pending': True, 'runtime_tested': False})
    print({'gui': gui, 'source_files_checked': checked_sources, 'fixture_size': fixture.stat().st_size, 'fixture_sha256': fixture_hash, 'negative_checks': 'passed'})
    progress(_ptp_config.value('text_data_ac9f3d5503'))
if __name__ == '__main__':
    main()
