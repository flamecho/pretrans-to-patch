"""Explicit-whitelist distribution. No complete games or test inputs included."""
import _ptp_source_config_af7950bb33 as _ptp_config
import hashlib
import json
from pathlib import Path
import shutil
import zipfile
WORK = Path(__file__).resolve().parent.parent
OUT = Path(_ptp_config.value('input_6dc4158fd0'))
ROOT = OUT / 'Jewelic_Nightmare_可视化ISO工具_v1.2.0_r2'
ZIP = OUT / '[PSP-JP]Jewelic Nightmare_可视化ISO工具_v1.2.0_20261206_r2.zip'
SRC = WORK / 'gui_tool_v120'
EXE = 'Jewelic_Nightmare_ISO_GUI_v1.2.0.exe'
BUILD_FILES = ['gui_main.c', 'patch_core.c', 'patch_core.h', 'iso_core.inc', 'file_manifest.h', 'file_manifest.json', 'app.manifest', 'app.rc.in', 'build.ps1', '构建说明.txt', 'gui_harness.py', 'verify_gui.py', 'verify_extra.py', 'iso_reader.py', 'make_manifest.py', 'make_test_iso.py']

def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def main():
    assert not ROOT.exists() and (not ZIP.exists()), 'Never overwrite a release'
    main_proof = json.loads((WORK / 'gui_tests_v120_b/gui_verification.json').read_text('utf-8'))
    extra = json.loads((WORK / 'gui_extra_v120_b/extra_verification.json').read_text('utf-8'))
    assert main_proof['all_passed'] and extra['all_passed'] and main_proof['source_preserved']
    exe = WORK / 'gui_build_v120_a' / EXE
    rebuilt = WORK / 'gui_rebuild_v120_独立环境' / EXE
    assert sha(exe) == sha(rebuilt)
    ROOT.mkdir()
    source_dir = ROOT / '构建源码'
    source_dir.mkdir()
    shutil.copyfile(exe, ROOT / EXE)
    shutil.copyfile(SRC / '使用说明.txt', ROOT / '使用说明.txt')
    for name in BUILD_FILES:
        shutil.copyfile(SRC / name, source_dir / name)
    previous = WORK / 'release/Jewelic_Nightmare_v1.0.0'
    shutil.copyfile(previous / '字体许可证_OFL.txt', ROOT / '字体许可证_OFL.txt')
    provenance = (previous / '来源与验证说明.txt').read_text('utf-8-sig')
    context = _ptp_config.value('text_data_a6c56811ec')
    (ROOT / '汉化内容来源与验证_v1.0.0_历史记录.txt').write_text(context + provenance, encoding='utf-8')
    shutil.copyfile(WORK / 'gui_tests_v120_b/界面预览.png', ROOT / '界面预览.png')
    identity = json.loads((SRC / 'file_manifest.json').read_text('utf-8'))
    summary = dict(tool_version='1.2.0', chinese_patch_version='1.0.0', game='Jewelic Nightmare', disc_id='ULJM06326', platform='PSP', windows='Windows 10/11 x64', gui_application_tested=True, game_runtime_tested=False, runtime_tested=False, compatibility='26 normalized internal paths + file size + SHA256, never whole-disc size/hash/LBAs', file_count=26, modified_file_count=4, source_preserved=True, input_layout_variations=['padding', 'timestamps', 'physical size / trailing bytes', 'directory and file order/LBAs', 'ISO9660 only', 'shared-data Joliet mirror'], safe_install_growth_relocation_tested=True, independent_all_26_target_hashes=True, independent_raw_preservation=True, canonical_output_sha256=main_proof['cases']['canonical']['independent']['sha256'], canonical_output_unchanged_from_v110=True, positive_outputs={name: r['independent'] for name, r in main_proof['cases'].items() if 'independent' in r}, cases_passed=list(main_proof['cases']) + list(extra['cases']), embedded_payload=dict(bytes=identity['payload_bytes'], sha256=identity['payload_sha256'], format='JNFILES2'), standalone_embedded_payload_rebuild_identical=True, compiler='w64devkit GCC 16.2.0', exe_sha256=sha(exe), known_limitations=['游戏运行未测试', '图片文字保留日文', '原译库标注未校对机翻，非全篇人工校对', '仅支持说明中列明的普通连续区段ISO9660/Joliet结构'])
    (ROOT / '验证摘要.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    files = sorted((p for p in ROOT.rglob('*') if p.is_file()))
    assert len(files) == len(BUILD_FILES) + 6
    hashes = {p.relative_to(ROOT).as_posix(): sha(p) for p in files}
    manifest = dict(format='jewelic-gui-bundle-2', tool_version='1.2.0', patch_version='1.0.0', files={n: dict(sha256=h, bytes=(ROOT / n).stat().st_size) for n, h in hashes.items()}, coverage='All files except 发布清单.json and SHA256SUMS.txt. SHA256SUMS also covers 发布清单.json.')
    (ROOT / '发布清单.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    hashes['发布清单.json'] = sha(ROOT / '发布清单.json')
    (ROOT / 'SHA256SUMS.txt').write_text(''.join((f'{h}  {n}\n' for n, h in sorted(hashes.items()))), encoding='utf-8')
    members = sorted((p for p in ROOT.rglob('*') if p.is_file()))
    assert all((p.suffix.lower() not in ('.iso', '.partial', '.jnfiles', '.jndelta', '.bin', '.cpk', '.dns') for p in members))
    with zipfile.ZipFile(ZIP, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path in members:
            z.write(path, (Path(ROOT.name) / path.relative_to(ROOT)).as_posix())
    with zipfile.ZipFile(ZIP) as z:
        names = z.namelist()
        assert len(names) == len(set(names)) == len(members)
        assert z.testzip() is None
        expected = {(Path(ROOT.name) / p.relative_to(ROOT)).as_posix(): p for p in members}
        assert set(names) == set(expected)
        for name, path in expected.items():
            with z.open(name) as f:
                assert hashlib.file_digest(f, 'sha256').hexdigest() == sha(path)
        for n, r in json.loads(z.read(ROOT.name + '/发布清单.json'))['files'].items():
            assert r['sha256'] == sha(ROOT / n) and r['bytes'] == (ROOT / n).stat().st_size
        parsed = dict(((line[66:], line[:64]) for line in z.read(ROOT.name + '/SHA256SUMS.txt').decode('utf-8').splitlines()))
        assert parsed == hashes
        assert set(parsed) == {p.relative_to(ROOT).as_posix() for p in members if p.name != 'SHA256SUMS.txt'}
    proof = dict(zip=str(ZIP), bytes=ZIP.stat().st_size, sha256=sha(ZIP), release_directory=str(ROOT), exe=str(ROOT / EXE), exe_bytes=(ROOT / EXE).stat().st_size, exe_sha256=sha(ROOT / EXE), members=len(members), crc_unique_whitelist=True, member_hashes_and_manifest=True, no_complete_game=True, game_runtime_tested=False, runtime_tested=False)
    (WORK / 'reports/gui_release_v120_zip_proof.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(proof, ensure_ascii=True, indent=2))
if __name__ == '__main__':
    main()
