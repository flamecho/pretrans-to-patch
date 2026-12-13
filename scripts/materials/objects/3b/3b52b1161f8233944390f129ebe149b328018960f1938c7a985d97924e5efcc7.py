"""Verify this launch's real frozen GUI, exact input paths and output bytes.

The trusted EXE is only launched when main is explicitly invoked. Importing
this module neither opens a window nor touches any game or emulator process.
"""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
import argparse
from datetime import datetime, timezone, timedelta
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from frozen_gui_win32 import WindowsGui, wait_until

def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(4 << 20), b''):
            digest.update(block)
    return digest.hexdigest()

def canonical(path):
    return os.path.normcase(os.path.abspath(str(path).replace('/', os.sep)))

def success_output_path(title, message):
    if title != '生成完成':
        raise ValueError(f'GUI result dialog reports {title!r}, not verified success')
    marker = '汉化版 ISO 已保存到：'
    if message.count(marker) != 1:
        raise ValueError('Success dialog does not contain one unambiguous saved-output path')
    value = message.split(marker, 1)[1].strip()
    if not value or '\n' in value or '\r' in value:
        raise ValueError('Success dialog output path is empty or ambiguous')
    return value

def verify_output(destination, observed_path, manifest):
    if canonical(observed_path) != canonical(destination):
        raise ValueError('Success dialog saved a different path from the isolated requested output')
    destination = Path(destination)
    if not destination.is_file():
        raise FileNotFoundError('GUI claimed success but the isolated requested output does not exist')
    if destination.stat().st_size != manifest['target']['size']:
        raise ValueError('GUI output byte length differs from the frozen target')
    digest = sha(destination)
    if digest != manifest['target']['sha256']:
        raise ValueError('GUI output SHA-256 differs from the frozen target')
    return {'path': str(destination), 'bytes': destination.stat().st_size, 'sha256': digest}

def write_report(path, value):
    temporary = path.with_name(path.name + '.new')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    os.replace(temporary, path)

def validate_manifest(manifest):
    for side in ('source', 'target'):
        value = manifest[side]
        if not isinstance(value['size'], int) or value['size'] <= 0 or (not re.fullmatch('[0-9a-f]{64}', value['sha256'])):
            raise ValueError('GUI verification needs exact frozen source/target sizes and SHA-256')

def resolve_controls(gui, hwnd):
    entries, buttons = ({}, {})
    for control in gui.windows(hwnd):
        if not gui.u.IsWindowVisible(control):
            continue
        left, top, right, bottom = gui.rect(control)
        width, height = (right - left, bottom - top)
        if width >= 300 and 20 <= height <= 45:
            entries.setdefault((left, width, height), []).append(control)
        if 65 <= width <= 180 and 24 <= height <= 45:
            buttons.setdefault((width, height), []).append(control)
    entry_pairs = [value for value in entries.values() if len(value) == 2]
    button_sets = [value for value in buttons.values() if len(value) == 4]
    if len(entry_pairs) != 1 or len(button_sets) != 1:
        raise ValueError('Owned GUI control geometry differs; do not guess input locations')
    return (sorted(entry_pairs[0], key=lambda h: gui.rect(h)[1]), sorted(button_sets[0], key=lambda h: (gui.rect(h)[1], gui.rect(h)[0])))

def stable_controls(gui, hwnd):
    previous, repeated = (None, 0)
    end = time.monotonic() + 10
    while time.monotonic() < end:
        try:
            entries, buttons = resolve_controls(gui, hwnd)
            signature = [gui.rect(hwnd)] + [gui.rect(h) for h in entries + buttons]
            repeated = repeated + 1 if signature == previous else 0
            previous = signature
            if repeated >= 3:
                return (entries, buttons)
        except ValueError:
            previous, repeated = (None, 0)
        time.sleep(0.2)
    raise ValueError('Owned GUI did not settle into its verified control layout')

def screenshot(gui, handles, path):
    sys.path.insert(0, _ptp_config.value('input_45d0d5f4bd'))
    from PIL import ImageGrab
    bounds = [gui.rect(h) for h in handles]
    rectangle = (min((r[0] for r in bounds)), min((r[1] for r in bounds)), max((r[2] for r in bounds)), max((r[3] for r in bounds)))
    ImageGrab.grab(bbox=rectangle).save(path)

def run_gui_test(exe, source, manifest_path, output_dir, *, timeout=1200, launch_command=None, destination_name='GUI生成_雅恋_简体中文.iso', artifact_kind='iso', expected_title_fragment='汉化补丁工具'):
    exe, source, manifest_path = (Path(value).resolve(strict=True) for value in (exe, source, manifest_path))
    manifest = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
    validate_manifest(manifest)
    output = Path(output_dir).resolve()
    if output.exists() or Path(destination_name).name != destination_name:
        raise FileExistsError('Use a new isolated GUI verification directory and a plain new output filename')
    output.mkdir(parents=True, exist_ok=False)
    destination = output / destination_name
    report_file = output / 'report.json'
    report = {'status': 'RUNNING', 'phase': 'source_preflight', 'exe': str(exe), 'exe_sha256': sha(exe), 'source': str(source), 'manifest': str(manifest_path), 'manifest_sha256': sha(manifest_path), 'requested_output': str(destination), 'game_runtime_tested': False, 'real_iso_generation_tested': False, 'artifact_kind': artifact_kind, 'unrelated_processes_controlled': False}
    gui, proc, hwnd, dialog = (None, None, None, None)

    def checkpoint(phase):
        report['phase'] = phase
        report['updated'] = datetime.now(timezone(timedelta(hours=8))).isoformat()
        write_report(report_file, report)
    try:
        checkpoint('source_preflight')
        if source.stat().st_size != manifest['source']['size'] or sha(source) != manifest['source']['sha256']:
            raise ValueError('GUI verification original file differs from the frozen manifest')
        if destination.exists() or canonical(destination) == canonical(source):
            raise FileExistsError('Never overwrite an existing output or the original file')
        gui = WindowsGui()
        proc = subprocess.Popen(launch_command or [str(exe)], cwd=exe.parent)
        report['launch_pid'] = proc.pid
        checkpoint('wait_for_this_launch_window')

        def own_window():
            for window in gui.windows():
                if gui.u.IsWindowVisible(window) and expected_title_fragment in gui.text(window) and gui.is_owned(window, proc.pid, exe):
                    return window
            return None
        hwnd = wait_until(own_window, 60, "This launch's frozen GUI window did not open")
        gui.activate(hwnd, proc.pid, exe)
        entries, buttons = stable_controls(gui, hwnd)
        if not gui.u.IsWindowEnabled(buttons[-1]):
            raise ValueError('Owned frozen GUI did not load its bundle')
        report.update(actual_window_pid=gui.pid(hwnd), actual_window_title=gui.text(hwnd), actual_window_executable=str(gui.process_image(hwnd)), observed_entry_rectangles=[gui.rect(h) for h in entries], observed_button_rectangles=[gui.rect(h) for h in buttons])
        checkpoint('fill_and_read_back_exact_paths')
        observed_source = gui.fill_verified(entries[0], str(source), hwnd, proc.pid, exe)
        observed_output = gui.fill_verified(entries[1], str(destination), hwnd, proc.pid, exe)
        if gui.read_entry(entries[0], hwnd, proc.pid, exe) != str(source) or gui.read_entry(entries[1], hwnd, proc.pid, exe) != str(destination):
            raise ValueError('Both independently selected GUI path fields did not retain their distinct requested values')
        report.update(source_entry_readback=observed_source, output_entry_readback=observed_output, entry_path_roundtrip='PASS')
        screenshot(gui, [hwnd], output / 'GUI_路径已输入且读回一致.png')
        if destination.exists():
            raise FileExistsError('A file appeared at the new output before generation; stop without overwriting')
        checkpoint('generate_and_wait_for_owned_result_dialog')
        gui.click(buttons[-1], hwnd, proc.pid, exe)

        def result_dialog():
            for window in gui.windows():
                if gui.u.IsWindowVisible(window) and gui.text(window) in ('生成完成', '未能生成', '请选择文件') and gui.is_owned(window, proc.pid, exe):
                    return window
            return None
        dialog = wait_until(result_dialog, timeout, 'Owned GUI did not produce a result dialog before the verification timeout')
        title, message = (gui.text(dialog), gui.dialog_text(dialog))
        report['result_dialog_controls'] = [{'class': gui.text(control, True), 'text': gui.text(control), 'rect': gui.rect(control)} for control in gui.windows(dialog)]
        report.update(result_dialog_title=title, result_dialog_message=message)
        checkpoint('verify_result_dialog_and_output_artifact')
        screenshot(gui, [hwnd, dialog], output / ('GUI_观察到结果对话框_' + title + '.png'))
        observed_destination = success_output_path(title, message)
        report['dialog_output_path'] = observed_destination
        verified = verify_output(destination, observed_destination, manifest)
        if sha(source) != manifest['source']['sha256']:
            raise ValueError('Original file changed during the GUI verification')
        if list(output.glob('*.miyako-part')) or list(output.glob('.*.miyako-part')):
            raise ValueError('GUI left an unfinished temporary output')
        screenshot(gui, [hwnd, dialog], output / 'GUI_成功与输出SHA均已核实.png')
        report.update(status='PASS', source_unchanged=True, output=verified['path'], output_bytes=verified['bytes'], output_sha256=verified['sha256'], actual_gui_controls_used=True, real_iso_generation_tested=artifact_kind == 'iso', fixture_generation_tested=artifact_kind != 'iso', exact_success_dialog_path_verified=True, full_independent_output_readback='PASS')
        checkpoint('completed_verified_artifact')
    except Exception as error:
        report.update(status='FAILED', error_type=type(error).__name__, error=str(error), failed_phase=report.get('phase'), requested_output_exists=destination.is_file(), requested_output_bytes=destination.stat().st_size if destination.is_file() else None)
        if gui and hwnd:
            try:
                screenshot(gui, [hwnd] + ([dialog] if dialog else []), output / 'GUI_失败现场.png')
            except Exception as capture_error:
                report['failure_screenshot_error'] = str(capture_error)
    finally:
        if gui is not None:
            try:
                if dialog and proc:
                    gui.close_owned_window(dialog, proc.pid, exe)
                    time.sleep(0.2)
                if hwnd and proc:
                    gui.close_owned_window(hwnd, proc.pid, exe)
                if proc:
                    try:
                        proc.wait(timeout=60)
                        report['owned_gui_cleanup'] = 'EXITED'
                    except subprocess.TimeoutExpired:
                        report['owned_gui_cleanup'] = 'STILL_RUNNING_NO_FORCED_TERMINATION'
                gui.finish()
                report['clipboard_restore'] = gui.clipboard_restore_status
            except Exception as cleanup_error:
                report['owned_gui_cleanup_error'] = str(cleanup_error)
        write_report(report_file, report)
    return report

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--timeout', type=int, default=1200)
    args = parser.parse_args()
    report = run_gui_test(args.exe, args.source, args.manifest, args.output_dir, timeout=args.timeout)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report['status'] != 'PASS':
        raise SystemExit(1)
if __name__ == '__main__':
    main()
