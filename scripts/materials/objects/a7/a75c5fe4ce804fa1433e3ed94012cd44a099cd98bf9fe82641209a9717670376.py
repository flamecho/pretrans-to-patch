from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_71baaf8fed as _ptp_config
import argparse
import ctypes
from ctypes import wintypes
import json
from pathlib import Path
import shutil
import subprocess
import time
from PIL import ImageGrab
ROOT = Path(__file__).resolve().parent
EMULATOR = Path(_ptp_config.value('input_2b183e1c15'))
CONFIG = EMULATOR.parent / 'memstick/PSP/SYSTEM/ppsspp.ini'
USER32 = ctypes.WinDLL('user32', use_last_error=True)
USER32.SetProcessDPIAware()
CALLBACK = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
USER32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
USER32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
USER32.IsWindowVisible.argtypes = [wintypes.HWND]
USER32.EnumWindows.argtypes = [CALLBACK, wintypes.LPARAM]
USER32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
USER32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]

def find_window(pid: int):
    handles = []

    @CALLBACK
    def visit(handle, unused):
        window_pid = wintypes.DWORD()
        USER32.GetWindowThreadProcessId(handle, ctypes.byref(window_pid))
        if window_pid.value == pid and USER32.IsWindowVisible(handle):
            handles.append(handle)
        return True
    USER32.EnumWindows(visit, 0)
    return handles[0] if handles else None

def capture_window(pid: int, output: Path) -> bool:
    handle = find_window(pid)
    if not handle:
        return False
    USER32.ShowWindow(handle, 9)
    USER32.SetWindowPos(handle, -1, 80, 80, 980, 630, 64)
    USER32.SetForegroundWindow(handle)
    time.sleep(0.3)
    rectangle = wintypes.RECT()
    if not USER32.GetWindowRect(handle, ctypes.byref(rectangle)):
        return False
    image = ImageGrab.grab(bbox=(rectangle.left, rectangle.top, rectangle.right, rectangle.bottom), all_screens=True)
    image.save(output)
    return True

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('iso', type=Path)
    parser.add_argument('label')
    parser.add_argument('--seconds', type=int, default=65)
    parser.add_argument('--press', choices=['circle', 'cross', 'start'], nargs='+')
    parser.add_argument('--keep-open', action='store_true')
    parser.add_argument('--hold-seconds', type=int, default=0)
    parser.add_argument('--config', type=Path, default=CONFIG)
    args = parser.parse_args()
    output_dir = ROOT / 'startup_matrix_20261202' / args.label
    output_dir.mkdir(exist_ok=False)
    config_path = output_dir / 'ppsspp.ini'
    shutil.copyfile(args.config, config_path)
    log_path = output_dir / 'ppsspp.log'
    command = [str(EMULATOR), f'--config={config_path}', f'--log={log_path}', '--loglevel=4', str(args.iso)]
    process = subprocess.Popen(command, cwd=str(EMULATOR.parent))
    print(f'PPSSPP pid={process.pid}', flush=True)
    capture_times = sorted(set([min(22, args.seconds), min(43, args.seconds), args.seconds]))
    started = time.monotonic()
    screenshots = []
    try:
        for capture_time in capture_times:
            while time.monotonic() - started < capture_time:
                if process.poll() is not None:
                    break
                time.sleep(0.5)
            screenshot = output_dir / f'screen_{capture_time:03d}s.png'
            captured = capture_window(process.pid, screenshot)
            if captured:
                screenshots.append(str(screenshot))
            print(json.dumps({'seconds': capture_time, 'process_exit_code': process.poll(), 'screenshot': str(screenshot) if captured else None}, ensure_ascii=False), flush=True)
            if process.poll() is not None:
                break
        for index, action in enumerate(args.press or [], 1):
            if process.poll() is not None:
                break
            handle = find_window(process.pid)
            key = {'circle': 88, 'cross': 90, 'start': 32}[action]
            if handle:
                USER32.SetForegroundWindow(handle)
                time.sleep(0.3)
                USER32.keybd_event(key, 0, 0, 0)
                time.sleep(0.15)
                USER32.keybd_event(key, 0, 2, 0)
                time.sleep(3)
                screenshot = output_dir / f'screen_after_{index:02d}_{action}.png'
                if capture_window(process.pid, screenshot):
                    screenshots.append(str(screenshot))
                print(str(screenshot), flush=True)
        hold_until = time.monotonic() + args.hold_seconds
        while time.monotonic() < hold_until and process.poll() is None:
            time.sleep(1)
    finally:
        if not args.keep_open:
            handle = find_window(process.pid)
            if handle:
                USER32.PostMessageW(handle, 16, 0, 0)
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                process.terminate()
                process.wait(timeout=5)
    log = log_path.read_text(encoding='utf-8', errors='replace') if log_path.exists() else ''
    report = {'iso': str(args.iso), 'emulator': str(EMULATOR), 'duration_seconds': round(time.monotonic() - started, 2), 'screenshots': screenshots, 'mpeg_create_calls': log.count('=sceMpegCreate('), 'mpeg_stream_headers': [line for line in log.splitlines() if 'Stream offset:' in line], 'boot_lines': [line for line in log.splitlines() if 'Booted ' in line], 'exit_code': process.returncode, 'process_id': process.pid}
    (output_dir / 'capture_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
