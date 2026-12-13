"""Exercise the packaged GUI using real text fields and a read-only ISO copy."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import ctypes
from ctypes import wintypes
import json
from pathlib import Path
import shutil
import stat
import subprocess
import time
from ppsspp_capture_run import USER32, CALLBACK, capture_window
KERNEL32 = ctypes.WinDLL('kernel32', use_last_error=True)
KERNEL32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
KERNEL32.GlobalAlloc.restype = wintypes.HGLOBAL
KERNEL32.GlobalLock.argtypes = [wintypes.HGLOBAL]
KERNEL32.GlobalLock.restype = ctypes.c_void_p
KERNEL32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
USER32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
USER32.SetClipboardData.restype = wintypes.HANDLE
USER32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
USER32.EnumChildWindows.argtypes = [wintypes.HWND, CALLBACK, wintypes.LPARAM]

def title(handle):
    buffer = ctypes.create_unicode_buffer(4096)
    USER32.GetWindowTextW(handle, buffer, len(buffer))
    return buffer.value

def windows():
    result = []

    @CALLBACK
    def visit(handle, unused):
        if USER32.IsWindowVisible(handle) and title(handle).startswith('クロノスタシア PSP 中文补丁工具'):
            result.append(handle)
        return True
    USER32.EnumWindows(visit, 0)
    return result

def key(code, control=False):
    if control:
        USER32.keybd_event(17, 0, 0, 0)
    USER32.keybd_event(code, 0, 0, 0)
    time.sleep(0.08)
    USER32.keybd_event(code, 0, 2, 0)
    if control:
        USER32.keybd_event(17, 0, 2, 0)
    time.sleep(0.2)

def paste(value):
    encoded = (value + '\x00').encode('utf-16-le')
    assert USER32.OpenClipboard(None)
    try:
        assert USER32.EmptyClipboard()
        memory = KERNEL32.GlobalAlloc(2, len(encoded))
        assert memory
        pointer = KERNEL32.GlobalLock(memory)
        assert pointer
        ctypes.memmove(pointer, encoded, len(encoded))
        KERNEL32.GlobalUnlock(memory)
        assert USER32.SetClipboardData(13, memory)
    finally:
        USER32.CloseClipboard()
    key(65, control=True)
    key(86, control=True)

def child_texts(handle):
    texts = []

    @CALLBACK
    def visit(child, unused):
        text = title(child)
        if text:
            texts.append(text)
        return True
    USER32.EnumChildWindows(handle, visit, 0)
    return texts

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('exe', type=Path)
    parser.add_argument('original', type=Path)
    parser.add_argument('test_dir', type=Path)
    args = parser.parse_args()
    args.test_dir.mkdir(exist_ok=False)
    source = args.test_dir / '只读原版.iso'
    output = args.test_dir / '工具生成的汉化.iso'
    shutil.copyfile(args.original, source)
    source.chmod(stat.S_IREAD)
    process = subprocess.Popen([str(args.exe)], cwd=str(args.exe.parent))
    main_handle = None
    report = {'exe': str(args.exe), 'source': str(source), 'output': str(output)}
    try:
        limit = time.monotonic() + 30
        while time.monotonic() < limit:
            candidates = windows()
            if candidates:
                main_handle = candidates[0]
                break
            time.sleep(0.3)
        assert main_handle, 'GUI window did not appear'
        pid = wintypes.DWORD()
        USER32.GetWindowThreadProcessId(main_handle, ctypes.byref(pid))
        report['gui_pid'] = pid.value
        USER32.SetForegroundWindow(main_handle)
        time.sleep(1)
        paste(str(source))
        key(9)
        key(9)
        paste(str(output))
        capture_window(pid.value, args.test_dir / 'gui_paths.png')
        key(13, control=True)
        limit = time.monotonic() + 180
        while time.monotonic() < limit:
            dialogs = [handle for handle in windows() if handle != main_handle]
            if dialogs:
                texts = child_texts(dialogs[0])
                report['completion_dialog'] = texts
                capture_window(pid.value, args.test_dir / 'gui_finished.png')
                assert any(('汉化 ISO 已生成并通过文件校验' in text for text in texts)), texts
                report['gui_generation_succeeded'] = True
                USER32.SetForegroundWindow(dialogs[0])
                key(13)
                break
            time.sleep(0.5)
        else:
            capture_window(pid.value, args.test_dir / 'gui_timeout.png')
            raise TimeoutError('GUI did not finish within 180 seconds')
        assert output.is_file()
        report['output_size'] = output.stat().st_size
        report['source_still_readonly'] = not bool(source.stat().st_mode & stat.S_IWRITE)
        assert report['source_still_readonly']
    finally:
        if main_handle:
            USER32.PostMessageW(main_handle, 16, 0, 0)
        try:
            process.wait(timeout=8)
        except subprocess.TimeoutExpired:
            process.terminate()
            process.wait(timeout=5)
        (args.test_dir / 'gui_test_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
