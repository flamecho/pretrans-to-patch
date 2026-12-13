"""Test the trusted release EXE in isolation; never launch the game."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b9a5c4ec44 as _ptp_config
from pathlib import Path
import ctypes
from ctypes import wintypes
import hashlib
import json
import subprocess
import sys
import time
from intake import WORK, REPORT, SOURCE, record
sys.path.insert(0, str(WORK / 'pydeps'))
EXE = WORK / 'build/patcher_dist/STARDUST_LOVERS_简体中文补丁.exe'
OUT = WORK / 'build/install_test_v1/STARDUST_LOVERS_简体中文_v0.1.1.iso'
TITLE = 'STARDUST LOVERS 简体中文补丁'

def main():
    from PIL import ImageGrab
    assert not OUT.exists(), 'Do not overwrite a prior candidate'
    OUT.parent.mkdir(parents=True, exist_ok=True)
    check = subprocess.run([str(EXE), '--self-check'], timeout=45, capture_output=True)
    assert check.returncode == 0, (check.returncode, check.stderr)
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    def process_exe(pid):
        handle = kernel32.OpenProcess(4096, False, pid)
        if not handle:
            return None
        try:
            text = ctypes.create_unicode_buffer(32768)
            size = wintypes.DWORD(len(text))
            if kernel32.QueryFullProcessImageNameW(handle, 0, text, ctypes.byref(size)):
                return Path(text.value).resolve()
        finally:
            kernel32.CloseHandle(handle)
        return None
    user32.SetProcessDPIAware()
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [callback_type, wintypes.LPARAM]
    process = subprocess.Popen([str(EXE)])
    window = None
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        assert process.poll() is None, 'GUI exited before the window appeared'
        found = []

        @callback_type
        def visit(hwnd, unused):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if user32.IsWindowVisible(hwnd):
                text = ctypes.create_unicode_buffer(1024)
                user32.GetWindowTextW(hwnd, text, len(text))
                if text.value == TITLE and process_exe(pid.value) == EXE.resolve():
                    rect = wintypes.RECT()
                    assert user32.GetWindowRect(hwnd, ctypes.byref(rect))
                    found.append((int(hwnd), pid.value, (rect.left, rect.top, rect.right, rect.bottom)))
            return True
        user32.EnumWindows(visit, 0)
        if found:
            assert len(found) == 1, found
            window = found[0]
            break
        time.sleep(0.2)
    assert window, 'Actual Tk window not found'
    hwnd, pid, rect = window
    actual_exe = process_exe(pid)
    assert actual_exe == EXE.resolve(), actual_exe
    user32.ShowWindow(hwnd, 9)
    user32.SetForegroundWindow(hwnd)
    time.sleep(1)
    image_path = REPORT / '补丁工具界面_v1.png'
    fresh_rect = wintypes.RECT()
    assert user32.GetWindowRect(hwnd, ctypes.byref(fresh_rect))
    rect = (fresh_rect.left, fresh_rect.top, fresh_rect.right, fresh_rect.bottom)
    ImageGrab.grab(bbox=rect).save(image_path)
    assert user32.PostMessageW(hwnd, 16, 0, 0)
    code = process.wait(timeout=20)
    assert code == 0, code
    gui = {'actual_tk_window': True, 'title': TITLE, 'owner_exe': str(actual_exe), 'window_rect': list(rect), 'screenshot': str(image_path), 'normal_close_exit_code': code}
    report = {'self_check_exit_code': check.returncode, 'gui': gui, 'game_runtime_tested': False}
    report_path = REPORT / '补丁工具运行与安装核验_v1.json'
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    record('最终EXE嵌入差分和Tk依赖通过独立回读；已确认实际补丁工具窗口及正确标题并正常关闭。开始用该EXE在隔离目录生成汉化ISO，不运行游戏。')
    print('GUI_AND_EMBEDDED_SELF_CHECK_PASS', flush=True)
    start = time.monotonic()
    applied = subprocess.run([str(EXE), '--apply', str(SOURCE), str(OUT)], timeout=240, capture_output=True)
    assert applied.returncode == 0, (applied.returncode, applied.stderr)
    expected = json.loads((WORK / 'build/release_inputs/manifest.json').read_text('utf-8'))
    assert OUT.stat().st_size == expected['source_size']
    digest = hashlib.sha256()
    with OUT.open('rb') as stream:
        for block in iter(lambda: stream.read(8 << 20), b''):
            digest.update(block)
    assert digest.hexdigest() == expected['target_sha256']
    report['install'] = {'method': 'final EXE --apply', 'exit_code': applied.returncode, 'output': str(OUT), 'size': OUT.stat().st_size, 'sha256': digest.hexdigest(), 'elapsed_seconds': round(time.monotonic() - start, 2)}
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    record(_ptp_config.value('text_data_bfc9ab16e7'))
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
