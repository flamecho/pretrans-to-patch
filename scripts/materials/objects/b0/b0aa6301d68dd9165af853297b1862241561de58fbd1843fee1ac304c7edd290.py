"""Exercise the actual locally built GUI through its native window controls.

Uses a new isolated output folder and the exact trusted EXE supplied by this
project. It neither imports frozen application code nor modifies the source ISO.
"""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e929e94767 as _ptp_config
import argparse
import ctypes as c
from ctypes import wintypes as wt
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
U = c.WinDLL('user32', use_last_error=True)
K = c.WinDLL('kernel32', use_last_error=True)
try:
    U.SetProcessDpiAwarenessContext(c.c_void_p(-4))
except AttributeError:
    U.SetProcessDPIAware()
U.SendMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
U.SendMessageW.restype = wt.LPARAM
U.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
U.GetWindowThreadProcessId.argtypes = [wt.HWND, c.POINTER(wt.DWORD)]
K.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
K.OpenProcess.restype = wt.HANDLE
K.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, c.POINTER(wt.DWORD)]
K.CloseHandle.argtypes = [wt.HANDLE]
CALLBACK = c.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda: f.read(4 << 20), b''):
            h.update(b)
    return h.hexdigest()

def text(hwnd, class_name=False):
    b = c.create_unicode_buffer(1024)
    (U.GetClassNameW if class_name else U.GetWindowTextW)(hwnd, b, len(b))
    return b.value

def rect(hwnd):
    r = wt.RECT()
    if not U.GetWindowRect(hwnd, c.byref(r)):
        raise OSError('Cannot read GUI control rectangle')
    return [r.left, r.top, r.right, r.bottom]

def windows(parent=None):
    result = []

    @CALLBACK
    def collect(hwnd, _):
        result.append(hwnd)
        return True
    (U.EnumWindows if parent is None else U.EnumChildWindows)(*([] if parent is None else [parent]), collect, 0)
    return result

def image_path(hwnd):
    pid = wt.DWORD()
    U.GetWindowThreadProcessId(hwnd, c.byref(pid))
    process = K.OpenProcess(4096, False, pid.value)
    if not process:
        return None
    try:
        b = c.create_unicode_buffer(32768)
        size = wt.DWORD(len(b))
        return Path(b.value).resolve() if K.QueryFullProcessImageNameW(process, 0, b, c.byref(size)) else None
    finally:
        K.CloseHandle(process)

def click(hwnd):
    r = rect(hwnd)
    xy = (r[2] - r[0]) // 2 | (r[3] - r[1]) // 2 << 16
    U.PostMessageW(hwnd, 512, 0, xy)
    U.PostMessageW(hwnd, 513, 1, xy)
    U.PostMessageW(hwnd, 514, 0, xy)
    time.sleep(0.15)

def fill(hwnd, value):
    click(hwnd)
    for char in str(value):
        U.SendMessageW(hwnd, 258, ord(char), 1)
    time.sleep(0.1)

def await_condition(predicate, seconds, label):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        value = predicate()
        if value:
            return value
        time.sleep(0.25)
    raise TimeoutError(label)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--exe', type=Path, required=True)
    p.add_argument('--source', type=Path, required=True)
    p.add_argument('--manifest', type=Path, required=True)
    p.add_argument('--output-dir', type=Path, required=True)
    a = p.parse_args()
    exe, source = (a.exe.resolve(strict=True), a.source.resolve(strict=True))
    manifest = json.loads(a.manifest.read_text(encoding='utf-8-sig'))
    output = a.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=False)
    if source.stat().st_size != manifest['source']['size'] or sha(source) != manifest['source']['sha256']:
        raise ValueError('GUI verification source differs from manifest')
    destination = output / 'GUI生成_雅恋_简体中文.iso'
    proc = subprocess.Popen([str(exe)], cwd=exe.parent)
    hwnd = None
    report = {'status': 'INCOMPLETE', 'exe': str(exe), 'exe_sha256': sha(exe), 'source': str(source), 'game_runtime_tested': False}
    try:

        def find_window():
            for h in windows():
                if U.IsWindowVisible(h) and '汉化补丁工具' in text(h) and (image_path(h) == exe):
                    return h
            return None
        hwnd = await_condition(find_window, 60, 'Actual frozen GUI window did not open')
        U.ShowWindow(hwnd, 9)
        U.SetForegroundWindow(hwnd)
        children = windows(hwnd)
        visible_children = [h for h in children if U.IsWindowVisible(h)]

        def dimensions(h):
            x1, y1, x2, y2 = rect(h)
            return (x2 - x1, y2 - y1)
        entry_groups, button_groups = ({}, {})
        for h in visible_children:
            width, height = dimensions(h)
            if width >= 300 and 20 <= height <= 45:
                entry_groups.setdefault((rect(h)[0], width, height), []).append(h)
            if 65 <= width <= 180 and 24 <= height <= 45:
                button_groups.setdefault((width, height), []).append(h)
        entry_pairs = [v for v in entry_groups.values() if len(v) == 2]
        button_sets = [v for v in button_groups.values() if len(v) == 4]
        if len(entry_pairs) != 1 or len(button_sets) != 1:
            raise ValueError('Frozen GUI repeated control geometries differ')
        entries = sorted(entry_pairs[0], key=lambda h: rect(h)[1])
        buttons = sorted(button_sets[0], key=lambda h: (rect(h)[1], rect(h)[0]))
        if len(entries) != 2 or len(buttons) != 4:
            raise ValueError('Frozen GUI widget inventory differs')
        if not U.IsWindowEnabled(buttons[-1]):
            raise ValueError('Frozen GUI did not load its real patch bundle')
        fill(entries[0], source)
        fill(entries[1], destination)
        sys.path.insert(0, _ptp_config.value('input_8e92a92747'))
        from PIL import ImageGrab
        ImageGrab.grab(bbox=tuple(rect(hwnd))).save(output / 'GUI_已选择原版与输出.png')
        report.update(actual_window_title=text(hwnd), actual_window_executable=str(image_path(hwnd)), startup_and_bundle_load='PASS', widget_inventory={'entries': len(entries), 'buttons': len(buttons)}, observed_entry_rectangles=[rect(h) for h in entries], observed_button_rectangles=[rect(h) for h in buttons])
        click(buttons[-1])

        def finished():
            for h in windows():
                if U.IsWindowVisible(h) and image_path(h) == exe and (text(h) in ('生成完成', '未能生成', '请选择文件')):
                    return h
            return None
        dialog = await_condition(finished, 1200, 'Frozen GUI did not complete real ISO generation')
        U.SetForegroundWindow(dialog)
        time.sleep(0.2)
        ImageGrab.grab(bbox=tuple(rect(hwnd))).save(output / 'GUI_生成完成.png')
        if text(dialog) != '生成完成':
            raise ValueError('Frozen GUI reported an error; inspect its screenshot')
        if not destination.is_file() or destination.stat().st_size != manifest['target']['size'] or sha(destination) != manifest['target']['sha256']:
            raise ValueError('Actual frozen GUI output differs from the independently frozen ISO')
        if sha(source) != manifest['source']['sha256']:
            raise ValueError('Original ISO changed during frozen GUI verification')
        if list(output.glob('*.miyako-part')) or list(output.glob('.*.miyako-part')):
            raise ValueError('Frozen GUI left an unfinished temporary file')
        report.update(status='PASS', real_iso_generation_tested=True, actual_gui_controls_used=True, output=str(destination), output_bytes=destination.stat().st_size, output_sha256=sha(destination), source_unchanged=True, full_independent_output_readback='PASS', success_dialog_title=text(dialog))
        ok = [h for h in windows(dialog) if text(h, True) == 'Button']
        if ok:
            U.SendMessageW(ok[-1], 245, 0, 0)
        U.PostMessageW(hwnd, 16, 0, 0)
        proc.wait(timeout=30)
    finally:
        (output / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        if report['status'] == 'PASS':
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(json.dumps(report, ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()
