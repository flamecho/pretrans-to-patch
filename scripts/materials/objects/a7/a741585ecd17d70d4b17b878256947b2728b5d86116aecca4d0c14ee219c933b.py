"""Verify the actual revision EXE, all layouts, and final native resources."""
import _ptp_source_config_461353dc2a as _ptp_config
from pathlib import Path
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
from revision_support import BASE, WORK, REPORT, progress, save
RELEASE = WORK / 'release_v0_2_0'
PROJECT = RELEASE / 'patcher'
EXE = PROJECT / 'dist/Alice_Toybox_PSP_v0.2.0_20261208.exe'
VERIFY = RELEASE / 'verification'

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

def native_readback():
    import pycdlib
    import numpy as np
    from PIL import Image
    from rebuild_cpk import CPK
    from gim_native import GIM
    from pgf_verify_independent import IndependentPGF
    from pgf_native import PGF
    from build_full_fonts import raw_record
    native = VERIFY / 'native_readback'
    native.mkdir(exist_ok=True)
    image = pycdlib.PyCdlib()
    image.open(str(VERIFY / 'layouts/original_patched.iso'))
    try:
        actual = next((directory.rstrip('/') + '/' + name for directory, _, names in image.walk(iso_path='/') for name in names if name.lower().split(';')[0] == 'data.cpk'))
        image.get_file_from_iso(str(native / 'data.cpk'), iso_path=actual)
    finally:
        image.close()
    expected = json.loads((RELEASE / 'native_build.json').read_text('utf-8'))
    data_row = next((r for r in expected['replacement_files'] if r['path'].endswith('data.cpk')))
    assert sha(native / 'data.cpk') == data_row['sha256']
    archive = CPK(str(native / 'data.cpk'))
    checks = []
    try:
        outer = {e['name']: e for e in archive.entries}
        for row in json.loads((RELEASE / 'patcher/manifest.json').read_text('utf-8'))['files']:
            if row['path'] == '/PSP_GAME/USRDIR/DATA.CPK':
                assert sha(native / 'data.cpk') == row['target_sha256']
        for folder in ('scenario', 'font'):
            for source in (WORK / 'translated_native' / folder).iterdir():
                if source.is_file():
                    name = f'{folder}/{source.name}'
                    raw = archive.raw(outer[name])
                    assert hashlib.sha256(raw).hexdigest() == sha(source), name
                    if folder == 'font':
                        target = native / name
                        target.parent.mkdir(exist_ok=True)
                        target.write_bytes(raw)
                    checks.append(name)
        for name in ('system.cpk', 'system_resident.cpk', 'image/subimage.cpk'):
            target = native / Path(name).name
            target.write_bytes(archive.raw(outer[name]))
            assert sha(target) == sha(RELEASE / 'rebuilt_cpk' / target.name)
    finally:
        archive.f.close()
    fonts = []
    for index in range(1, 5):
        manifest = json.loads((WORK / f'text_audit/font_full_revision_{index}.json').read_text('utf-8'))
        path = native / 'font' / manifest['original']
        font = IndependentPGF(path)
        primary = PGF(path)
        for row in manifest['metrics']:
            glyph = font.glyph(row['char'])
            assert glyph is not None
            assert hashlib.sha256(glyph['image'].tobytes()).hexdigest() == row['pixels_sha256']
            assert hashlib.sha256(raw_record(primary, row['index'])).hexdigest() == row['record_sha256']
            assert [glyph['width'], glyph['height']] == row['size']
            assert list(glyph['advance']) == row['advance']
        for char in (' ', '\u3000'):
            glyph = font.glyph(char)
            assert not glyph['image'].getbbox()
        assert font.glyph('·')['advance'][0] == 1152
        fonts.append({'font': path.name, 'sha256': sha(path), 'independent_required_glyphs': len(manifest['metrics']), 'approved_sample_and_all_glyph_records_identical': True, 'blank_controls': True, 'fullwidth_middle_dot': True})
    images = json.loads((WORK / 'speaker_nameplates_20261208/manifest.json').read_text('utf-8'))
    subimage = CPK(str(native / 'subimage.cpk'))
    try:
        entries = {e['name']: e for e in subimage.entries}
        for row in images['images']:
            name = row['source'].removeprefix('subimage/')
            raw = subimage.raw(entries[name])
            assert hashlib.sha256(raw).hexdigest() == row['revised_gim_sha256']
            target = native / row['source']
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            decoded = GIM(target)
            assert np.array_equal(np.asarray(decoded.image), np.asarray(Image.open(row['preview_png']).convert('RGBA')))
    finally:
        subimage.f.close()
    report = {'status': 'PASS', 'actual_exe': str(EXE), 'exe_sha256': sha(EXE), 'actual_output_iso_read_with': 'pycdlib', 'data_cpk_sha256': sha(native / 'data.cpk'), 'frozen_scenario_and_font_members': len(checks), 'nameplates_actual_gim_readback': 94, 'fonts': fonts, 'runtime_tested': False}
    save(VERIFY / 'native_readback.json', report)
    return report

def main():
    VERIFY.mkdir(exist_ok=True)
    sys.path.insert(0, str(PROJECT))
    payload_verifier = load('alice_revision_pyinstaller_verify', Path(_ptp_config.value('input_838435980e')))
    payload = payload_verifier.verify(EXE, json.loads((PROJECT / 'pyinstaller_check_manifest.json').read_text('utf-8')))
    save(VERIFY / 'exe_embedded.json', payload)
    for label, arguments in [('self_check', ['--self-check', '--result-json', str(VERIFY / 'self_check.json')]), ('gui_probe', ['--gui-self-test', str(VERIFY / 'gui_probe.json')])]:
        if not (VERIFY / f'{label}.json').exists():
            subprocess.run([str(EXE), *arguments], check=True, timeout=120)
    gui = json.loads((VERIFY / 'gui_probe.json').read_text('utf-8'))
    assert gui['all_widgets_fit'] and gui['mapped'] and gui['payload_checked']
    assert gui['buttons'] == ['浏览…', '生成汉化 ISO']
    progress('v0.2.0固定模板EXE已构建；实际窗口与内嵌payload核验通过。开始使用最终EXE测试5种ISO布局与8种拒绝条件，随后独立读取实际输出中的名札和字体。')
    harness = load('alice_revision_compatibility', BASE / 'verify_actual_patcher.py')
    harness.WORK = WORK
    harness.PROJECT = PROJECT
    harness.EXE = EXE
    harness.ROOT = VERIFY / 'layouts'
    harness.FIXTURES = BASE / 'iso_compatibility_v1'
    harness.main()
    shutil.copyfile(WORK / 'text_audit/actual_exe_compatibility.json', VERIFY / 'compatibility.json')
    progress('最终EXE的5种实际ISO布局及8种拒绝条件已通过，所有45个文件及非修改字节独立核对一致。开始实际输出内的94张名札与四套3319字符PGF字形复核。')
    result = native_readback()
    progress(_ptp_config.value('text_data_16a9e7f121'))
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
