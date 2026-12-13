"""Package the verified file-relative patcher without changing game content."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_6ea5c80753 as _ptp_config
from datetime import datetime, timedelta, timezone
from pathlib import Path
import hashlib
import importlib.util
import io
import json
import shutil
import struct
import zipfile
import zlib
import pycdlib
from PyInstaller.archive.readers import CArchiveReader
from intake import WORK, REPORT, SOURCE, record
SKILL = Path(_ptp_config.value('input_07e3d18b3f'))
STAGE = WORK / 'build/release_v0.1.2'
DEST = Path(_ptp_config.value('input_753538550a'))
ZIP_NAME = 'スカーレッドライダーゼクス_STARDUST_LOVERS_PSP_简体中文补丁_v0.1.2.zip'
BASELINE = DEST / ZIP_NAME.replace('v0.1.2', 'v0.1.1')
EXE_NAME = 'STARDUST_LOVERS_简体中文补丁.exe'
BASELINE_SHA = '2d2654fe2d74d952360bfc1de0ba50ebd759007f398cde6d71853d8ab957124d'
FONT_SHA = 'c89cabbe378f4f1073e722a7ce4d8ef5c6d3cd1cce983019a2da24a3f87255f3'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', 'utf-8')

def load_tool(name):
    spec = importlib.util.spec_from_file_location(name, SKILL / 'scripts' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def verify_content_closure(packaged_exe, baseline_exe):
    new_payload = CArchiveReader(str(packaged_exe)).extract('payload.zip')
    old_payload = CArchiveReader(str(baseline_exe)).extract('payload.zip')
    with zipfile.ZipFile(io.BytesIO(new_payload)) as new, zipfile.ZipFile(io.BytesIO(old_payload)) as old:
        assert new.testzip() is None and old.testzip() is None
        manifest = json.loads(new.read('manifest.json'))
        previous = json.loads(old.read('manifest.json'))
        assert len(manifest['segments']) == len(previous['segments']) == 4
        deltas = []
        for current, baseline in zip(manifest['segments'], previous['segments']):
            assert current['payload'] == baseline['payload']
            assert new.read(current['payload']) == old.read(baseline['payload'])
            for field in ('size', 'source_sha256', 'target_sha256', 'xor_sha256', 'compressed_sha256'):
                assert current[field] == baseline[field], field
            deltas.append((current, zlib.decompress(new.read(current['payload']))))
    iso = pycdlib.PyCdlib()
    iso.open(str(SOURCE))
    try:
        with iso.open_file_from_iso(iso_path='/PSP_GAME/USRDIR/image.bin') as original:

            def patched_read(offset, size):
                original.seek(offset)
                value = bytearray(original.read(size))
                assert len(value) == size
                for segment, delta in deltas:
                    if segment['file'] != '/PSP_GAME/USRDIR/IMAGE.BIN':
                        continue
                    start = segment['relative_offset']
                    lo, hi = (max(offset, start), min(offset + size, start + segment['size']))
                    for i in range(lo, hi):
                        value[i - offset] ^= delta[i - start]
                return bytes(value)
            header = patched_read(0, 12)
            assert header[:4] == b'PACK'
            count = struct.unpack_from('<I', header, 4)[0]
            assert count == 345
            table = patched_read(12, count * 144)
            fonts = []
            for i in range(count):
                row = table[i * 144:(i + 1) * 144]
                name = row[16:].split(b'\x00', 1)[0].decode('cp932')
                if name == 'PACK/FONT.BIN':
                    offset, size = struct.unpack_from('<2I', row, 8)
                    font = patched_read(offset, size)
                    assert size == 619738 and sha(font) == FONT_SHA
                    fonts.append({'name': name, 'size': size, 'sha256': sha(font)})
            assert len(fonts) == 1
    finally:
        iso.close()
    return {'status': 'PASS', 'baseline_zip_sha256': BASELINE_SHA, 'final_zip_embedded_payload_sha256': sha(new_payload), 'four_compressed_xor_segments_identical_to_v011': True, 'font_reconstructed_from_packaged_exe': fonts[0], 'approved_sample_count_in_unchanged_v011_font': 101, 'runtime_tested': False}

def main():
    archive_path = DEST / ZIP_NAME
    assert not STAGE.exists() and (not archive_path.exists()), 'Do not replace previous releases'
    tests = json.loads((REPORT / '最终EXE多布局独立核验.json').read_text('utf-8'))
    embedded = json.loads((REPORT / '补丁工具嵌入核验.json').read_text('utf-8'))
    gui = json.loads((REPORT / '补丁工具窗口核验.json').read_text('utf-8'))
    assert tests['status'] == tests['refusal_tests']['status'] == 'PASS'
    assert len(tests['cases']) == 4 and len(tests['refusal_tests']['cases']) == 8
    assert gui['gui']['actual_tk_window'] and gui['gui']['normal_close_exit_code'] == 0
    exe = WORK / 'build/patcher_dist' / EXE_NAME
    assert sha(exe.read_bytes()) == embedded['sha256'] == tests['exe_sha256']
    assert sha(BASELINE.read_bytes()) == BASELINE_SHA
    checker = json.loads((WORK / 'pyinstaller_check_manifest.json').read_text('utf-8'))
    readback = WORK / 'build/final_zip_readback'
    assert not readback.exists()
    readback.mkdir()
    with zipfile.ZipFile(BASELINE) as baseline:
        baseline_exe = readback / 'v011_baseline_patcher.exe'
        baseline_exe.write_bytes(baseline.read(EXE_NAME))
    content = verify_content_closure(exe, baseline_exe)
    STAGE.mkdir()
    inputs = WORK / 'build/release_inputs'
    for path in inputs.iterdir():
        if path.name not in ('payload.zip', 'manifest.json', '发布信息.json'):
            assert path.is_file()
            shutil.copyfile(path, STAGE / path.name)
    shutil.copyfile(exe, STAGE / EXE_NAME)
    release = json.loads((inputs / '发布信息.json').read_text('utf-8'))
    inherited_checks = release.pop('static_checks')
    release.pop('baseline_release_sha256', None)
    release['content_baseline_checks'] = {'version': '0.1.1', 'zip_sha256': BASELINE_SHA, 'evidence_scope': 'Unchanged game-content checks inherited from v0.1.1, supported by identical delta bytes and all 15 target file hashes', 'checks': inherited_checks}
    release['released_at'] = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    release['static_checks'] = {'internal_files_checked_per_layout': 15, 'final_exe_actual_iso_generation_layouts': [r['label'] for r in tests['cases']], 'independent_reader': 'pycdlib 1.22.0; complete extracted-file SHA256 plus raw-byte comparison', 'all_target_files_identical_to_v011': True, 'input_layout_and_outside_write_ranges_preserved_each_case': True, 'all_test_sources_unchanged': True, 'multiextent_patch_physical_fragments': len(tests['cases'][-1]['raw_bytes']['independent_write_ranges']), 'refusal_tests_passed': [r['case'] for r in tests['refusal_tests']['cases']], 'same_compressed_delta_bytes_as_v011': True, 'font_sha256_reconstructed_from_final_exe': FONT_SHA, 'no_game_emulator_or_hardware_started': True}
    release['patcher'] = {'filename': EXE_NAME, 'size': embedded['size'], 'sha256': embedded['sha256'], 'embedded_payload_identity_verified': True, 'self_check_passed': True, 'actual_gui_startup_and_normal_close_verified': True, 'iso_generation_method': 'final EXE --apply in isolated test directories'}
    release['evidence_reports'] = ['多布局测试输入核验.json', '最终EXE多布局独立核验.json', '补丁工具嵌入核验.json', '补丁工具窗口核验.json', '最终ZIP内容基线闭合核验.json', '最终补丁ZIP回读_v0.1.2.json']
    write_json(STAGE / '发布信息.json', release)
    summary = {'status': 'PASS', 'version': '0.1.2', 'runtime_tested': False, 'tool_window_checked': True, 'negative_tests': release['static_checks']['refusal_tests_passed'], 'layouts': [{'case': r['label'], 'iso_size': r['raw_bytes']['size'], 'all_15_target_files_match_v011': True, 'input_preserved': True, 'actual_patch_fragments': len(r['raw_bytes']['independent_write_ranges']), 'outside_write_ranges_identical_bytes': r['raw_bytes']['outside_ranges_identical_bytes'], 'output_iso_sha256_informational_only': r['raw_bytes']['target_sha256']} for r in tests['cases']]}
    write_json(STAGE / '兼容性验证.json', summary)
    readme = (STAGE / '使用说明.txt').read_text('utf-8-sig')
    readme += _ptp_config.value('text_data_ff27021991')
    (STAGE / '使用说明.txt').write_text(readme, 'utf-8-sig')
    sums = ''.join((f'{sha(p.read_bytes())}  {p.name}\n' for p in sorted(STAGE.iterdir(), key=lambda p: p.name)))
    (STAGE / 'SHA256SUMS.txt').write_text(sums, 'utf-8')
    with zipfile.ZipFile(archive_path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(STAGE.iterdir(), key=lambda p: p.name):
            archive.write(path, path.name)
    checked = load_tool('verify_release_bundle_zip').verify_bundle(archive_path, STAGE)
    with zipfile.ZipFile(archive_path) as archive:
        packaged_exe = readback / EXE_NAME
        packaged_exe.write_bytes(archive.read(EXE_NAME))
        checksums = {}
        for line in archive.read('SHA256SUMS.txt').decode('utf-8').splitlines():
            digest, name = line.split('  ', 1)
            assert name not in checksums and sha(archive.read(name)) == digest
            checksums[name] = digest
        assert set(checksums) == set(archive.namelist()) - {'SHA256SUMS.txt'}
        assert not any((n.lower().endswith(('.iso', '.elf', '.nsp', '.xci', '.sqlite')) for n in archive.namelist()))
        assert json.loads(archive.read('内部文件校验清单.json'))['files'] == json.loads((inputs / 'manifest.json').read_text('utf-8'))['files']
    packaged_check = load_tool('verify_pyinstaller_payloads').verify(packaged_exe, checker)
    assert packaged_check['sha256'] == embedded['sha256']
    final_content = verify_content_closure(packaged_exe, baseline_exe)
    assert final_content == content
    write_json(REPORT / '最终ZIP内容基线闭合核验.json', final_content)
    archive_sha = sha(archive_path.read_bytes())
    checked.update({'archive_size': archive_path.stat().st_size, 'archive_sha256': archive_sha, 'checksum_manifest_complete': True, 'packaged_exe_check': packaged_check, 'tested_exe_identity': True, 'runtime_tested': False})
    write_json(REPORT / '最终补丁ZIP回读_v0.1.2.json', checked)
    receipt = {'archive': str(archive_path), 'size': archive_path.stat().st_size, 'sha256': archive_sha, 'runtime_tested': False, 'source_unchanged': True, 'old_releases_preserved': True, 'cleanup_performed': False}
    write_json(REPORT / '交付清单_v0.1.2.json', receipt)
    write_reports(receipt, summary)
    assert sha(BASELINE.read_bytes()) == BASELINE_SHA
    record(f"v0.1.2已正式交付：{archive_path}；{receipt['size']}字节，SHA256 {archive_sha}。四布局实际生成、8类拒绝测试及最终ZIP/内嵌差分/字体闭合核验通过；汉化内容与v0.1.1相同。未运行游戏，未清理，旧版保留。")
    print(json.dumps(receipt, ensure_ascii=False, indent=2))

def write_reports(receipt, summary):
    rows = '\n'.join((f"| {r['case']} | {r['iso_size']:,} | {r['actual_patch_fragments']} | 15/15一致 |" for r in summary['layouts']))
    report = f"# STARDUST LOVERS PSP 补丁工具 v0.1.2\n\n状态：补丁工具和文件静态验证完成，游戏运行未实测（`runtime_tested:false`）。\n\n交付ZIP：`{receipt['archive']}`\n\n大小：{receipt['size']:,} 字节。\n\nSHA256：`{receipt['sha256']}{_ptp_config.value('text_data_8b32650e9d')}" + rows + f"{_ptp_config.value('text_data_f3b2667813')}{FONT_SHA}{_ptp_config.value('text_data_83c6816a36')}"
    (REPORT / '最终交付报告_v0.1.2.md').write_text(report, 'utf-8')
    status_path = REPORT.parent / '阶段状态.md'
    backup = REPORT / '阶段状态_v0.1.2发布前历史.md'
    assert not backup.exists()
    if status_path.exists():
        shutil.copyfile(status_path, backup)
    status = f"# PSP《スカーレッドライダーゼクス STARDUST LOVERS》汉化阶段状态\n\n当前状态：`PATCHER_V012_RELEASED_INTERNAL_FILE_COMPATIBILITY_VERIFIED_RUNTIME_UNTESTED`。\n\n最新补丁：`{receipt['archive']}`\n\n大小：{receipt['size']:,}字节。\n\nSHA256：`{receipt['sha256']}{_ptp_config.value('text_data_bbce5df1a3')}"
    status_path.write_text(status, 'utf-8')
    (REPORT / '阶段状态.md').write_text(status, 'utf-8')
if __name__ == '__main__':
    main()
