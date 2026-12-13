"""Small binary/owned-Tk-fixture tests; never run a game or a real patch EXE."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_764740c6c9 as _ptp_config
import argparse
import json
from pathlib import Path
import sys
from verify_frozen_gui_v2 import run_gui_test, sha, success_output_path, verify_output, write_report
FIXTURE = _ptp_config.value('text_data_8546118085')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--native-fixture', action='store_true', help='Also exercise a newly launched tiny Tk test window; no game EXE or ISO')
    args = parser.parse_args()
    root = args.output_dir.resolve()
    root.mkdir(parents=True, exist_ok=False)
    checks = []
    source, target = (root / '原始 虚构文件.bin', root / '目标 虚构文件.bin')
    source.write_bytes(b'READ_ONLY_SYNTHETIC_SOURCE\x00' * 100)
    target.write_bytes('只用于GUI验证器小样，不含游戏。'.encode('utf-8') * 500)
    manifest = {'source': {'size': source.stat().st_size, 'sha256': sha(source)}, 'target': {'size': target.stat().st_size, 'sha256': sha(target)}}
    manifest_path = root / 'fixture_manifest.json'
    write_report(manifest_path, manifest)
    good = success_output_path('生成完成', '汉化版 ISO 已保存到：\n' + str(target))
    assert verify_output(target, good, manifest)['sha256'] == manifest['target']['sha256']
    checks.append({'name': 'unicode_success_dialog_path_and_full_binary_hash', 'status': 'PASS'})

    def rejection(name, fn):
        try:
            fn()
        except (ValueError, FileNotFoundError, FileExistsError):
            checks.append({'name': name, 'status': 'PASS', 'rejected': True})
        else:
            raise AssertionError(name + ' was not rejected')
    rejection('error_dialog_never_counts_as_success', lambda: success_output_path('未能生成', '汉化版 ISO 已保存到：\n' + str(target)))
    rejection('ambiguous_or_missing_dialog_path_rejected', lambda: success_output_path('生成完成', '不存在文件路径'))
    rejection('multiline_dialog_path_rejected', lambda: success_output_path('生成完成', '汉化版 ISO 已保存到：\na\nb'))
    rejection('dialog_saved_different_path_rejected', lambda: verify_output(target, str(root / 'wrong.bin'), manifest))
    absent = root / 'not-created.bin'
    rejection('success_without_output_file_rejected', lambda: verify_output(absent, str(absent), manifest))
    wrong = root / 'wrong-size.bin'
    wrong.write_bytes(b'short')
    rejection('output_wrong_size_rejected', lambda: verify_output(wrong, str(wrong), manifest))
    wrong = root / 'wrong-hash.bin'
    wrong.write_bytes(bytes(target.stat().st_size))
    rejection('output_wrong_full_sha_rejected', lambda: verify_output(wrong, str(wrong), manifest))
    rejection('existing_test_directory_rejected_before_any_launch', lambda: run_gui_test(sys.executable, source, manifest_path, root))
    bad_source = root / 'wrong-source.bin'
    bad_source.write_bytes(b'WRONG')
    failure = run_gui_test(sys.executable, bad_source, manifest_path, root / 'expected_preflight_failure', destination_name='must-not-exist.bin', artifact_kind='fixture_binary')
    assert failure['status'] == 'FAILED' and failure['failed_phase'] == 'source_preflight' and ('launch_pid' not in failure) and (failure['error_type'] == 'ValueError')
    checks.append({'name': 'failed_preflight_has_terminal_phase_and_error_report_without_launch', 'status': 'PASS'})
    native = None
    if args.native_fixture:
        fixture = root / 'tiny_owned_gui.py'
        fixture.write_text(FIXTURE, encoding='utf-8', newline='\n')
        config = root / 'tiny_gui_config.json'
        native_dir = root / 'native_unicode_entry_test'
        write_report(config, {'source': str(source), 'source_sha256': sha(source), 'target': str(target), 'destination_parent': str(native_dir)})
        native = run_gui_test(sys.executable, source, manifest_path, native_dir, timeout=30, launch_command=[sys.executable, str(fixture), str(config)], destination_name='已验证 汉字与かな.bin', artifact_kind='fixture_binary')
        if native['status'] != 'PASS':
            raise AssertionError('Owned tiny GUI fixture did not pass; inspect ' + str(native_dir / 'report.json'))
        assert native['entry_path_roundtrip'] == 'PASS' and native['exact_success_dialog_path_verified']
        assert native['output_sha256'] == manifest['target']['sha256'] and (not native['real_iso_generation_tested'])
        assert native['owned_gui_cleanup'] == 'EXITED'
        checks.append({'name': 'owned_tk_fixture_unicode_paste_copy_readback_dialog_and_file_sha', 'status': 'PASS', 'source_entry_readback': native['source_entry_readback'], 'output_entry_readback': native['output_entry_readback'], 'source_unchanged': native['source_unchanged'], 'clipboard_restore': native['clipboard_restore']})
    assert sha(source) == manifest['source']['sha256']
    report = {'status': 'PASS', 'checks': checks, 'native_fixture': native, 'old_game_patcher_exe_launched': False, 'game_or_emulator_launched_or_closed': False, 'real_iso_read_or_written': False, 'new_outputs_are_small_fixture_bin_files': True, 'sources': {n: sha(Path(__file__).parent / n) for n in ('verify_frozen_gui_v2.py', 'frozen_gui_win32.py', 'selftest_frozen_gui_v2.py')}}
    write_report(root / 'report.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
