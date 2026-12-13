"""Exercise Browse and Generate on the final EXE using an isolated source ISO."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import ctypes as ct
from ctypes import wintypes as wt
import hashlib
import json
import subprocess
import sys
import time
from hyakki_intake import WORK, REPORT, progress
PROJECT = WORK / 'patcher_v0_1_1_growth'
sys.path.insert(0, str(PROJECT))
from hyakki_iso_validation_helpers import assert_inventory
EXE = PROJECT / 'dist/百鬼夜行_简体中文补丁_v0.1.1.exe'
SOURCE = WORK / 'iso_validation_v0_1_1_run2/metadata_tail.iso'
OUTPUT = SOURCE.with_name(SOURCE.stem + '_简体中文.iso')
TITLE = '百鬼夜行 简体中文补丁'
AUDIT = REPORT / '补丁器验证_v0.1.1_run2'
USER = ct.WinDLL('user32', use_last_error=True)
USER.SetProcessDPIAware()
ENUM = ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
for name in ['EnumWindows', 'EnumChildWindows']:
    getattr(USER, name).argtypes = [ENUM, wt.LPARAM] if name == 'EnumWindows' else [wt.HWND, ENUM, wt.LPARAM]
USER.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ct.c_int]
USER.GetClassNameW.argtypes = [wt.HWND, wt.LPWSTR, ct.c_int]
USER.GetWindowThreadProcessId.argtypes = [wt.HWND, ct.POINTER(wt.DWORD)]
USER.GetWindowRect.argtypes = [wt.HWND, ct.POINTER(wt.RECT)]
USER.GetClientRect.argtypes = [wt.HWND, ct.POINTER(wt.RECT)]
USER.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
USER.SendMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
USER.SendMessageW.restype = ct.c_ssize_t
USER.IsWindowVisible.argtypes = [wt.HWND]
USER.IsWindowEnabled.argtypes = [wt.HWND]
USER.GetDlgCtrlID.argtypes = [wt.HWND]
USER.GetDlgItem.argtypes = [wt.HWND, ct.c_int]
USER.GetDlgItem.restype = wt.HWND
USER.SetCursorPos.argtypes = [ct.c_int, ct.c_int]
USER.mouse_event.argtypes = [wt.DWORD, wt.DWORD, wt.DWORD, wt.DWORD, wt.DWORD]

def label(hwnd, class_name=False):
    text = ct.create_unicode_buffer(4096)
    (USER.GetClassNameW if class_name else USER.GetWindowTextW)(hwnd, text, len(text))
    return text.value

def owner(hwnd):
    pid = wt.DWORD()
    USER.GetWindowThreadProcessId(hwnd, ct.byref(pid))
    return pid.value

def windows(parent=None):
    found = []

    @ENUM
    def visit(hwnd, unused):
        if USER.IsWindowVisible(hwnd):
            rectangle = wt.RECT()
            USER.GetWindowRect(hwnd, ct.byref(rectangle))
            found.append({'hwnd': hwnd, 'text': label(hwnd), 'class': label(hwnd, True), 'pid': owner(hwnd), 'rect': [rectangle.left, rectangle.top, rectangle.right, rectangle.bottom], 'id': USER.GetDlgCtrlID(hwnd)})
        return True
    if parent:
        USER.EnumChildWindows(parent, visit, 0)
    else:
        USER.EnumWindows(visit, 0)
    return found

def wait_for(predicate, seconds=40):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.15)
    raise TimeoutError('Expected patch-tool window/state did not appear')

def click(hwnd):
    rect = wt.RECT()
    USER.GetWindowRect(hwnd, ct.byref(rect))
    x = (rect.left + rect.right) // 2
    y = (rect.top + rect.bottom) // 2
    USER.SetCursorPos(x, y)
    USER.mouse_event(2, 0, 0, 0, 0)
    USER.mouse_event(4, 0, 0, 0, 0)

def screenshot(hwnd, path):
    sys.path.insert(0, str(WORK / 'python_deps'))
    from PIL import Image
    rect = wt.RECT()
    USER.GetWindowRect(hwnd, ct.byref(rect))
    width, height = (rect.right - rect.left, rect.bottom - rect.top)
    gdi = ct.WinDLL('gdi32', use_last_error=True)
    USER.GetDC.argtypes = [wt.HWND]
    USER.GetDC.restype = wt.HDC
    USER.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
    USER.PrintWindow.argtypes = [wt.HWND, wt.HDC, wt.UINT]
    gdi.CreateCompatibleDC.argtypes = [wt.HDC]
    gdi.CreateCompatibleDC.restype = wt.HDC
    gdi.CreateDIBSection.argtypes = [wt.HDC, ct.c_void_p, wt.UINT, ct.POINTER(ct.c_void_p), wt.HANDLE, wt.DWORD]
    gdi.CreateDIBSection.restype = wt.HANDLE
    gdi.SelectObject.argtypes = [wt.HDC, wt.HANDLE]
    gdi.SelectObject.restype = wt.HANDLE
    gdi.DeleteObject.argtypes = [wt.HANDLE]
    gdi.DeleteDC.argtypes = [wt.HDC]

    class Header(ct.Structure):
        _fields_ = [('size', wt.DWORD), ('width', wt.LONG), ('height', wt.LONG), ('planes', wt.WORD), ('bits', wt.WORD), ('compression', wt.DWORD), ('image_size', wt.DWORD), ('x', wt.LONG), ('y', wt.LONG), ('colors', wt.DWORD), ('important', wt.DWORD)]
    header = Header(40, width, -height, 1, 32, 0, width * height * 4, 0, 0, 0, 0)
    screen = USER.GetDC(None)
    dc = gdi.CreateCompatibleDC(screen)
    pixels = ct.c_void_p()
    bitmap = gdi.CreateDIBSection(screen, ct.byref(header), 0, ct.byref(pixels), None, 0)
    assert dc and bitmap and pixels.value
    old = gdi.SelectObject(dc, bitmap)
    try:
        assert USER.PrintWindow(hwnd, dc, 2)
        image = Image.frombytes('RGB', (width, height), ct.string_at(pixels, width * height * 4), 'raw', 'BGRX')
        image.save(path)
    finally:
        gdi.SelectObject(dc, old)
        gdi.DeleteObject(bitmap)
        gdi.DeleteDC(dc)
        USER.ReleaseDC(None, screen)

def main():
    assert SOURCE.is_file() and (not OUTPUT.exists())
    probe = AUDIT / 'exe_gui_v0_1_1.json'
    if not probe.exists():
        subprocess.run([str(EXE), '--gui-self-test', str(probe)], check=True, timeout=60)
    existing_handles = {w['hwnd'] for w in windows()}
    process = subprocess.Popen([str(EXE)])
    root = wait_for(lambda: next((w for w in windows() if w['text'] == TITLE and w['hwnd'] not in existing_handles), None))

    def ready_buttons():
        candidates = []
        for child in windows(root['hwnd']):
            left, top, right, bottom = child['rect']
            width, height = (right - left, bottom - top)
            if 2.8 <= width / max(1, height) <= 4.2 and right > root['rect'][0] + (root['rect'][2] - root['rect'][0]) * 0.8 and (20 <= height <= 50):
                candidates.append(child)
        return sorted(candidates, key=lambda w: w['rect'][1]) if len(candidates) == 2 else None
    buttons = wait_for(ready_buttons)
    click(buttons[0]['hwnd'])
    dialog = wait_for(lambda: next((w for w in windows() if w['text'] == '选择未修改的日版 ISO' and w['pid'] == root['pid']), None))

    def filename_entry():
        return next((w for w in windows(dialog['hwnd']) if w['class'] == 'Edit' and w['id'] in [1001, 1148]), None)
    edit = wait_for(filename_entry)
    time.sleep(0.5)
    text = ct.create_unicode_buffer(str(SOURCE))
    USER.SendMessageW(edit['hwnd'], 12, 0, ct.addressof(text))
    USER.PostMessageW(dialog['hwnd'], 273, 1, USER.GetDlgItem(dialog['hwnd'], 1))
    wait_for(lambda: not any((w['hwnd'] == dialog['hwnd'] for w in windows())))
    time.sleep(0.4)
    screenshot(root['hwnd'], AUDIT / 'patcher_window_v0_1_1.png')
    click(buttons[1]['hwnd'])
    done = wait_for(lambda: next((w for w in windows() if w['pid'] == root['pid'] and w['text'] in ['已完成', '未完成', '请选择文件']), None), 600)
    assert done['text'] == '已完成', done
    screenshot(root['hwnd'], AUDIT / 'patcher_generation_complete_v0_1_1.png')
    native_ok = USER.GetDlgItem(done['hwnd'], 1)
    if native_ok:
        USER.PostMessageW(done['hwnd'], 273, 1, native_ok)
    else:
        USER.PostMessageW(done['hwnd'], 16, 0, 0)
    wait_for(lambda: not any((w['hwnd'] == done['hwnd'] for w in windows())))
    USER.PostMessageW(root['hwnd'], 16, 0, 0)
    assert process.wait(timeout=30) == 0
    manifest = json.loads((PROJECT / 'manifest.json').read_text(encoding='utf-8'))
    rows = [{'path': r['path'], 'size': r['target_size'], 'sha256': r['target_sha256']} for r in manifest['files']]
    views = assert_inventory(OUTPUT, rows)
    with EXE.open('rb') as stream:
        exe_sha = hashlib.file_digest(stream, 'sha256').hexdigest()
    report = {'status': 'PASS', 'exe_sha256': exe_sha, 'actual_browse_button_used': True, 'actual_generate_button_used': True, 'output_default_name_verified': True, 'output': str(OUTPUT), 'all_target_files_independently_verified': 49, 'views': views, 'normal_window_close': True, 'runtime_tested': False, 'game_or_emulator_launched': False}
    (AUDIT / 'gui_generation_v0_1_1.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    progress('v0.1.1最终EXE实际浏览/生成按钮、默认输出命名、成功对话框与正常关闭通过；GUI生成的49个目标文件独立回读匹配。')
    print(report, flush=True)
if __name__ == '__main__':
    main()
