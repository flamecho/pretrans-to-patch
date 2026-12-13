"""Package the version-locked GUI wrapper; never include full game images."""
import _ptp_source_config_af7950bb33 as _ptp_config
import hashlib
import json
from pathlib import Path
import shutil
import zipfile
WORK = Path(__file__).resolve().parent.parent
OUT = Path(_ptp_config.value('input_d7563f7d9b'))
ROOT = OUT / 'Jewelic_Nightmare_可视化ISO工具_v1.1.0_r2'
ZIP = OUT / '[PSP-JP]Jewelic Nightmare_可视化ISO工具_v1.1.0_20261206_r2.zip'
SRC = WORK / 'gui_tool_v110'
EXE = 'Jewelic_Nightmare_ISO_GUI_v1.1.0.exe'
BUILD_FILES = ['gui_main.c', 'patch_core.c', 'patch_core.h', 'release_identity.h', 'app.manifest', 'app.rc.in', 'build.ps1', '构建说明.txt', 'verify_gui.py', 'verify_extra.py']

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def main():
    assert not ROOT.exists() and (not ZIP.exists()), 'Never overwrite a release'
    gui_proof = json.loads((WORK / 'gui_tests_v110_f/gui_verification.json').read_text('utf-8'))
    extra = json.loads((WORK / 'gui_extra_tests_v110_h/extra_verification.json').read_text('utf-8'))
    iso_proof = json.loads((WORK / 'reports/gui_independent_iso_proof.json').read_text('utf-8'))
    assert gui_proof['all_passed'] and extra['all_passed']
    assert iso_proof['raw_bytes_outside_allowed_changes_exact']
    exe = WORK / 'gui_build_v110_b' / EXE
    assert sha(exe) == sha(WORK / 'gui_rebuild_from_embedded_v110' / EXE)
    ROOT.mkdir()
    source_dir = ROOT / '构建源码'
    source_dir.mkdir()
    shutil.copyfile(exe, ROOT / EXE)
    shutil.copyfile(SRC / '使用说明.txt', ROOT / '使用说明.txt')
    for name in BUILD_FILES:
        if name.endswith('.ps1'):
            (source_dir / name).write_text((SRC / name).read_text('utf-8-sig'), encoding='utf-8-sig', newline='')
        else:
            shutil.copyfile(SRC / name, source_dir / name)
    previous = WORK / 'release/Jewelic_Nightmare_v1.0.0'
    shutil.copyfile(previous / '字体许可证_OFL.txt', ROOT / '字体许可证_OFL.txt')
    shutil.copyfile(previous / '来源与验证说明.txt', ROOT / '汉化内容来源与验证_v1.0.0.txt')
    shutil.copyfile(WORK / 'gui_tests_v110_f/界面_合成完成.png', ROOT / '界面预览.png')
    identity = json.loads((WORK / 'reports/release_identity.json').read_text('utf-8'))
    summary = dict(gui_tool_version='1.1.0', chinese_patch_version='1.0.0', game='Jewelic Nightmare', platform='PSP', disc_id='ULJM06326', windows='Windows 10/11 x64', gui_application_tested=True, game_runtime_tested=False, runtime_tested=False, source_preserved=gui_proof['source_preserved'], integration_cases_passed=list(gui_proof['cases']), additional_checks_passed=list((k for k in extra if k != 'all_passed')), independent_iso_verification=True, all_26_file_lbas_preserved=True, exact_bytes_unchanged_outside_allowed_ranges=iso_proof['unchanged_raw_bytes'], embedded_delta_rebuild_same_exe=True, exe_sha256=sha(exe), compiler='w64devkit GCC 16.2.0', source_iso=dict(bytes=identity['source_bytes'], sha256=identity['source_sha256']), target_iso=dict(bytes=identity['target_bytes'], sha256=identity['target_sha256']), embedded_delta=dict(bytes=identity['delta_bytes'], sha256=identity['delta_sha256']), known_limitations=['游戏内运行尚未测试', '图片文字保留日文', '原译库为未校对机翻，非全篇人工校对'])
    (ROOT / '验证摘要.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    files = sorted((p for p in ROOT.rglob('*') if p.is_file()))
    assert len(files) == len(BUILD_FILES) + 6
    hashes = {p.relative_to(ROOT).as_posix(): sha(p) for p in files}
    manifest = dict(format='jewelic-gui-bundle-1', tool_version='1.1.0', patch_version='1.0.0', files={n: dict(sha256=h, bytes=(ROOT / n).stat().st_size) for n, h in hashes.items()}, hash_manifest_coverage='All bundle files except 发布清单.json and SHA256SUMS.txt; SHA256SUMS also covers 发布清单.json')
    (ROOT / '发布清单.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    hashes['发布清单.json'] = sha(ROOT / '发布清单.json')
    (ROOT / 'SHA256SUMS.txt').write_text(''.join((f'{h}  {n}\n' for n, h in sorted(hashes.items()))), encoding='utf-8')
    members = sorted((p for p in ROOT.rglob('*') if p.is_file()))
    assert all((p.suffix.lower() not in ('.iso', '.partial', '.jndelta', '.bin', '.cpk', '.dns') for p in members))
    with zipfile.ZipFile(ZIP, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in members:
            archive.write(path, (Path(ROOT.name) / path.relative_to(ROOT)).as_posix())
    with zipfile.ZipFile(ZIP) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names)) == len(members)
        assert archive.testzip() is None
        expected = {(Path(ROOT.name) / p.relative_to(ROOT)).as_posix(): p for p in members}
        assert set(names) == set(expected)
        for name, path in expected.items():
            with archive.open(name) as stream:
                assert hashlib.file_digest(stream, 'sha256').hexdigest() == sha(path)
        readback = json.loads(archive.read(f'{ROOT.name}/发布清单.json'))
        for name, row in readback['files'].items():
            assert row['sha256'] == sha(ROOT / name) and row['bytes'] == (ROOT / name).stat().st_size
        sums = archive.read(f'{ROOT.name}/SHA256SUMS.txt').decode('utf-8').splitlines()
        parsed = dict(((line[66:], line[:64]) for line in sums))
        assert parsed == hashes and len(parsed) == len(sums)
        assert set(parsed) == {p.relative_to(ROOT).as_posix() for p in members if p.name != 'SHA256SUMS.txt'}
    proof = dict(zip=str(ZIP), bytes=ZIP.stat().st_size, sha256=sha(ZIP), release_directory=str(ROOT), exe=str(ROOT / EXE), exe_bytes=(ROOT / EXE).stat().st_size, exe_sha256=sha(ROOT / EXE), zip_crc_and_unique_members=True, all_members_match_release_directory=True, members=len(members), manifest_and_checksum_list_verified=True, no_complete_game_images=True, game_runtime_tested=False)
    (WORK / 'reports/gui_release_zip_proof.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(proof, ensure_ascii=True, indent=2))
if __name__ == '__main__':
    main()
