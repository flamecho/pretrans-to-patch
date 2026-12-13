"""Package only approved distribution members after actual GUI checks pass."""
import _ptp_source_config_af7950bb33 as _ptp_config
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import shutil
import zipfile
WORK = Path(__file__).resolve().parent.parent
OUT = Path(_ptp_config.value('input_5963c2e5d8'))
ROOT = OUT / 'Jewelic_Nightmare_PSP_简体中文补丁_20261206'
ZIP = ROOT.with_suffix('.zip')
SRC = WORK / 'gui_tool_v130'
EXE = 'Jewelic_Nightmare_SC_Patcher.exe'
BUILD_FILES = ['gui_main.c', 'patch_core.c', 'patch_core.h', 'iso_core.inc', 'file_manifest.h', 'file_manifest.json', 'app.manifest', 'app.rc.in', 'build.ps1', '构建说明.txt', 'gui_harness.py', 'verify_reference_gui.py', 'iso_reader.py', 'iso_verify.py', 'make_manifest.py', 'make_test_iso.py']

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def read_json(path):
    return json.loads(Path(path).read_text('utf-8'))

def main():
    assert not ROOT.exists() and (not ZIP.exists()), 'Never overwrite a release'
    proof = read_json(WORK / 'gui_tests_v130_c/reference_gui_verification.json')
    assert proof['all_passed'] and proof['inputs_preserved']
    assert len(proof['cases']) == 10 and all((row['passed'] for row in proof['cases'].values()))
    exe = WORK / 'gui_build_v130_b' / EXE
    rebuilt = WORK / 'gui_rebuild_v130_独立环境' / EXE
    assert sha(exe) == sha(rebuilt) == proof['pe']['exe_sha256']
    baseline_main = read_json(WORK / 'gui_tests_v120_b/gui_verification.json')
    baseline_extra = read_json(WORK / 'gui_extra_v120_b/extra_verification.json')
    assert baseline_main['all_passed'] and baseline_extra['all_passed']
    identity = read_json(SRC / 'file_manifest.json')
    assert identity['payload_sha256'] == proof['pe']['embedded_patch_sha256']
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
    context = _ptp_config.value('text_data_0ab9a45779')
    (ROOT / '汉化内容来源与验证_v1.0.0_历史记录.txt').write_text(context + provenance, encoding='utf-8')
    shutil.copyfile(WORK / 'gui_tests_v130_c/简洁界面_待生成.png', ROOT / '界面预览.png')
    summary = dict(timestamp=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'), tool_version='1.3.0', chinese_patch_version='1.0.0', game='Jewelic Nightmare', disc_id='ULJM06326', platform='PSP', target_windows='Windows 10/11 x64', gui_application_tested=True, game_runtime_tested=False, runtime_tested=False, gui_style_reference='Solomon_Ring_Wind_PSP_简体中文补丁_20261206', gui_changes=['简洁标题无版本号', '770×410逻辑客户区', '原盘旁自动建议_简体中文.iso', '保留自选输出', '处理日志可展开/收起', '错误自动展开日志'], source_preserved=proof['inputs_preserved'], current_gui_cases_passed=list(proof['cases']), core_unchanged_except_log_version=proof['core_unchanged_except_log_version'], exact_unchanged_backend_files=proof['exact_unchanged_files'], previous_backend_evidence=dict(version='1.2.0', rerun_for_v130=False, main_cases_passed=list(baseline_main['cases']), extra_cases_passed=list(baseline_extra['cases']), main_report_sha256=sha(WORK / 'gui_tests_v120_b/gui_verification.json'), extra_report_sha256=sha(WORK / 'gui_extra_v120_b/extra_verification.json')), compatibility='All 26 normalized internal paths + sizes + SHA256; current ISO file positions', file_count=26, modified_file_count=4, independent_all_26_target_hashes=True, independent_raw_preservation=True, canonical_output_sha256=proof['cases']['canonical']['independent']['sha256'], positive_outputs={name: row['independent'] for name, row in proof['cases'].items() if 'independent' in row}, embedded_payload=dict(format='JNFILES2', bytes=identity['payload_bytes'], sha256=identity['payload_sha256']), standalone_source_rebuild_identical=True, compiler='w64devkit GCC 16.2.0', exe_sha256=sha(exe), known_limitations=['游戏运行未测试', '图片内文字保留日文', '原译库标注未经校对机翻，非全篇人工校对', '仅支持说明列出的普通连续区段ISO9660/Joliet结构'])
    (ROOT / '验证摘要.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    files = sorted((path for path in ROOT.rglob('*') if path.is_file()))
    assert len(files) == len(BUILD_FILES) + 6
    hashes = {path.relative_to(ROOT).as_posix(): sha(path) for path in files}
    manifest = dict(format='jewelic-gui-bundle-2', tool_version='1.3.0', patch_version='1.0.0', files={name: dict(sha256=digest, bytes=(ROOT / name).stat().st_size) for name, digest in hashes.items()}, coverage='All files except 发布清单.json and SHA256SUMS.txt. SHA256SUMS also covers 发布清单.json.')
    (ROOT / '发布清单.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    hashes['发布清单.json'] = sha(ROOT / '发布清单.json')
    (ROOT / 'SHA256SUMS.txt').write_text(''.join((f'{digest}  {name}\n' for name, digest in sorted(hashes.items()))), encoding='utf-8')
    members = sorted((path for path in ROOT.rglob('*') if path.is_file()))
    assert len(members) == 24
    expected_relative = set(BUILD_FILES)
    assert {path.name for path in source_dir.iterdir()} == expected_relative
    assert all((path.suffix.lower() not in ('.iso', '.partial', '.jnfiles', '.jndelta', '.bin', '.cpk', '.dns') for path in members))
    with zipfile.ZipFile(ZIP, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in members:
            archive.write(path, (Path(ROOT.name) / path.relative_to(ROOT)).as_posix())
    with zipfile.ZipFile(ZIP) as archive:
        names = archive.namelist()
        expected = {(Path(ROOT.name) / path.relative_to(ROOT)).as_posix(): path for path in members}
        assert len(names) == len(set(names)) == len(members)
        assert set(names) == set(expected) and archive.testzip() is None
        for name, path in expected.items():
            with archive.open(name) as stream:
                assert hashlib.file_digest(stream, 'sha256').hexdigest() == sha(path)
        packaged_manifest = json.loads(archive.read(ROOT.name + '/发布清单.json'))
        for name, row in packaged_manifest['files'].items():
            assert row['sha256'] == sha(ROOT / name) and row['bytes'] == (ROOT / name).stat().st_size
        parsed = dict(((line[66:], line[:64]) for line in archive.read(ROOT.name + '/SHA256SUMS.txt').decode('utf-8').splitlines()))
        assert parsed == hashes
        assert set(parsed) == {path.relative_to(ROOT).as_posix() for path in members if path.name != 'SHA256SUMS.txt'}
    release = dict(zip=str(ZIP), bytes=ZIP.stat().st_size, sha256=sha(ZIP), release_directory=str(ROOT), exe=str(ROOT / EXE), exe_bytes=(ROOT / EXE).stat().st_size, exe_sha256=sha(ROOT / EXE), members=len(members), crc_unique_whitelist=True, member_hashes_and_manifest=True, no_complete_game=True, game_runtime_tested=False, runtime_tested=False)
    destination = WORK / 'reports/gui_release_v130_zip_proof.json'
    assert not destination.exists()
    destination.write_text(json.dumps(release, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(release, ensure_ascii=True, indent=2))
if __name__ == '__main__':
    main()
