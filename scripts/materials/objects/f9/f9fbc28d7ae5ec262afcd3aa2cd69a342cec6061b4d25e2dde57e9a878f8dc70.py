"""Integration checks for this locally built GUI; never starts a game/emulator.

Python 3.11+, Pillow for screenshots. Windows desktop session required.
Usage: python verify_gui.py --exe GUI.exe --source original.iso --work NEW_DIR
The work directory must not already exist. Test images/partials are retained.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import ctypes as ct
from ctypes import wintypes as wt
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import time
DELTA_SHA = '9c5a7580b69aa41acb5b87f313173971c2a96a9650e6a4607f8567261dedd458'
user = ct.WinDLL('user32', use_last_error=True)
user.SetProcessDPIAware()
kernel = ct.WinDLL('kernel32', use_last_error=True)
user.FindWindowW.argtypes = [wt.LPCWSTR, wt.LPCWSTR]
user.FindWindowW.restype = wt.HWND
user.GetWindowThreadProcessId.argtypes = [wt.HWND, ct.POINTER(wt.DWORD)]
user.GetDlgItem.argtypes = [wt.HWND, ct.c_int]
user.GetDlgItem.restype = wt.HWND
user.SetWindowTextW.argtypes = [wt.HWND, wt.LPCWSTR]
user.GetWindowTextLengthW.argtypes = [wt.HWND]
user.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ct.c_int]
user.SendMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user.SendMessageW.restype = ct.c_ssize_t
user.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user.IsWindowEnabled.argtypes = [wt.HWND]
user.IsWindowVisible.argtypes = [wt.HWND]
user.IsZoomed.argtypes = [wt.HWND]
user.GetWindowRect.argtypes = [wt.HWND, ct.POINTER(wt.RECT)]
user.SetForegroundWindow.argtypes = [wt.HWND]
user.GetClassNameW.argtypes = [wt.HWND, wt.LPWSTR, ct.c_int]
user.GetDlgCtrlID.argtypes = [wt.HWND]
ENUMPROC = ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
user.EnumChildWindows.argtypes = [wt.HWND, ENUMPROC, wt.LPARAM]
kernel.LoadLibraryExW.argtypes = [wt.LPCWSTR, wt.HANDLE, wt.DWORD]
kernel.LoadLibraryExW.restype = wt.HMODULE
kernel.FindResourceW.argtypes = [wt.HMODULE, ct.c_void_p, ct.c_void_p]
kernel.FindResourceW.restype = ct.c_void_p
kernel.LoadResource.argtypes = [wt.HMODULE, ct.c_void_p]
kernel.LoadResource.restype = ct.c_void_p
kernel.LockResource.argtypes = [ct.c_void_p]
kernel.LockResource.restype = ct.c_void_p
kernel.SizeofResource.argtypes = [wt.HMODULE, ct.c_void_p]
kernel.SizeofResource.restype = wt.DWORD
kernel.FreeLibrary.argtypes = [wt.HMODULE]

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def read_resource(exe, name, kind):
    module = kernel.LoadLibraryExW(str(exe), None, 2)
    assert module, ct.get_last_error()
    try:
        resource = kernel.FindResourceW(module, name, kind)
        assert resource, (name, kind, ct.get_last_error())
        length = kernel.SizeofResource(module, resource)
        pointer = kernel.LockResource(kernel.LoadResource(module, resource))
        assert pointer and length
        return ct.string_at(pointer, length)
    finally:
        kernel.FreeLibrary(module)

def inspect_pe(exe):
    data = Path(exe).read_bytes()
    pe = struct.unpack_from('<I', data, 60)[0]
    assert data[pe:pe + 4] == b'PE\x00\x00'
    machine = struct.unpack_from('<H', data, pe + 4)[0]
    optional = pe + 24
    subsystem = struct.unpack_from('<H', data, optional + 68)[0]
    assert machine == 34404 and subsystem == 2
    payload = read_resource(exe, 101, 10)
    assert len(payload) == 130972720 and hashlib.sha256(payload).hexdigest() == DELTA_SHA
    manifest = read_resource(exe, 1, 24).decode('utf-8')
    assert 'level="asInvoker"' in manifest and 'dpiAware' in manifest
    return dict(machine='AMD64', subsystem='Windows GUI', embedded_patch_bytes=len(payload), embedded_patch_sha256=DELTA_SHA, exe_sha256=sha(exe), manifest_present=True)

class Gui:

    def __init__(self, exe):
        self.process = subprocess.Popen([str(exe)])
        self.hwnd = None
        for _ in range(200):
            if self.process.poll() is not None:
                raise RuntimeError(f'GUI exited before window appeared: {self.process.returncode}')
            hwnd = user.FindWindowW('JewelicIsoGui130', None)
            pid = wt.DWORD()
            if hwnd:
                user.GetWindowThreadProcessId(hwnd, ct.byref(pid))
                if pid.value == self.process.pid:
                    controls = {i: user.GetDlgItem(hwnd, i) for i in range(1001, 1012)}
                    if all(controls.values()) and user.IsWindowVisible(hwnd) and (not user.IsZoomed(hwnd)):
                        self.hwnd = hwnd
                        self.controls = controls
                        break
            time.sleep(0.05)
        assert self.hwnd, 'No actual GUI window appeared'

    def text(self, id_):
        child = self.controls[id_]
        length = user.SendMessageW(child, 14, 0, 0)
        buffer = ct.create_unicode_buffer(length + 1)
        user.SendMessageW(child, 13, len(buffer), ct.addressof(buffer))
        return buffer.value

    def screenshot(self, path):
        from PIL import Image
        time.sleep(0.3)
        rect = wt.RECT()
        user.GetWindowRect(self.hwnd, ct.byref(rect))
        width, height = (rect.right - rect.left, rect.bottom - rect.top)
        gdi = ct.WinDLL('gdi32', use_last_error=True)
        user.GetDC.argtypes = [wt.HWND]
        user.GetDC.restype = wt.HDC
        user.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
        user.PrintWindow.argtypes = [wt.HWND, wt.HDC, wt.UINT]
        gdi.CreateCompatibleDC.argtypes = [wt.HDC]
        gdi.CreateCompatibleDC.restype = wt.HDC
        gdi.CreateDIBSection.argtypes = [wt.HDC, ct.c_void_p, wt.UINT, ct.POINTER(ct.c_void_p), wt.HANDLE, wt.DWORD]
        gdi.CreateDIBSection.restype = wt.HANDLE
        gdi.SelectObject.argtypes = [wt.HDC, wt.HANDLE]
        gdi.SelectObject.restype = wt.HANDLE
        gdi.DeleteObject.argtypes = [wt.HANDLE]
        gdi.DeleteDC.argtypes = [wt.HDC]

        class BitmapInfoHeader(ct.Structure):
            _fields_ = [('size', wt.DWORD), ('width', wt.LONG), ('height', wt.LONG), ('planes', wt.WORD), ('bit_count', wt.WORD), ('compression', wt.DWORD), ('image_size', wt.DWORD), ('x_pixels', wt.LONG), ('y_pixels', wt.LONG), ('colors_used', wt.DWORD), ('colors_important', wt.DWORD)]
        header = BitmapInfoHeader(40, width, -height, 1, 32, 0, width * height * 4, 0, 0, 0, 0)
        screen = user.GetDC(None)
        dc = gdi.CreateCompatibleDC(screen)
        bits = ct.c_void_p()
        bitmap = gdi.CreateDIBSection(screen, ct.byref(header), 0, ct.byref(bits), None, 0)
        assert dc and bitmap and bits.value, 'Cannot allocate window capture'
        old = gdi.SelectObject(dc, bitmap)
        try:
            assert user.PrintWindow(self.hwnd, dc, 2), 'Target window capture failed'
            image = Image.frombytes('RGB', (width, height), ct.string_at(bits, width * height * 4), 'raw', 'BGRX')
            assert len(image.getcolors(256) or []) != 1, 'Blank target window capture'
            image.save(path)
        finally:
            gdi.SelectObject(dc, old)
            gdi.DeleteObject(bitmap)
            gdi.DeleteDC(dc)
            user.ReleaseDC(None, screen)

    def choose_dialog_path(self, button_id, title, path):
        user.PostMessageW(self.hwnd, 273, button_id, self.controls[button_id])
        time.sleep(2.0)
        dialog = None
        for _ in range(200):
            dialog = user.FindWindowW('#32770', title)
            if dialog:
                pid = wt.DWORD()
                user.GetWindowThreadProcessId(dialog, ct.byref(pid))
                if pid.value == self.process.pid:
                    break
            time.sleep(0.05)
        assert dialog, f'File dialog did not open: {title}'
        edits = []

        @ENUMPROC
        def child(hwnd, _):
            label = ct.create_unicode_buffer(100)
            user.GetClassNameW(hwnd, label, len(label))
            if label.value == 'Edit' and user.GetDlgCtrlID(hwnd) in (1001, 1148, 1152) and user.IsWindowVisible(hwnd) and user.IsWindowEnabled(hwnd):
                edits.append(hwnd)
            return True
        stable_edit = None
        stable_since = None
        for _ in range(200):
            fresh = user.FindWindowW('#32770', title)
            if fresh:
                dialog = fresh
            edits = []
            user.EnumChildWindows(dialog, child, 0)
            modern_edits = [h for h in edits if user.GetDlgCtrlID(h) == 1001]
            filename_edits = modern_edits or [h for h in edits if user.GetDlgCtrlID(h) == 1148]
            edits = filename_edits or edits
            if len(edits) == 1:
                if stable_edit != edits[0]:
                    stable_edit, stable_since = (edits[0], time.monotonic())
                elif time.monotonic() - stable_since >= 0.4:
                    break
            else:
                stable_edit, stable_since = (None, None)
            time.sleep(0.1)
        assert len(edits) == 1, f'Unexpected file dialog filename fields: {edits}'
        value = ct.create_unicode_buffer(str(path))
        user.SendMessageW(edits[0], 12, 0, ct.addressof(value))
        typed = ct.create_unicode_buffer(len(str(path)) + 1)
        user.SendMessageW(edits[0], 13, len(typed), ct.addressof(typed))
        assert typed.value == str(path), 'File chooser filename was not entered'
        time.sleep(0.2)
        user.PostMessageW(dialog, 273, 1, user.GetDlgItem(dialog, 1))
        for _ in range(200):
            saved = False
            if button_id == 1008:
                try:
                    saved = bool(Path(path).read_bytes())
                except OSError:
                    pass
            selected = self.text(1001) == str(path) if button_id == 1003 else self.text(1002) == str(path) if button_id == 1004 else saved
            if user.IsWindowEnabled(self.hwnd) and selected:
                return
            time.sleep(0.05)
        raise AssertionError(f'File dialog did not accept path: {path}')

    def apply(self, source, target, cancel_at=None):
        source_text = ct.create_unicode_buffer(str(source))
        target_text = ct.create_unicode_buffer(str(target))
        user.SendMessageW(self.controls[1001], 12, 0, ct.addressof(source_text))
        user.SendMessageW(self.controls[1002], 12, 0, ct.addressof(target_text))
        assert self.text(1001) == str(source) and self.text(1002) == str(target)
        return self.start_current(cancel_at)

    def start_current(self, cancel_at=None):
        """Click Start using the current controls, including auto-filled output."""
        user.SendMessageW(self.controls[1005], 245, 0, 0)
        time.sleep(0.03)
        samples = []
        canceled = False
        deadline = time.monotonic() + 240
        while True:
            assert self.process.poll() is None, 'GUI crashed'
            p = user.SendMessageW(self.controls[1011], 1032, 0, 0)
            status = self.text(1009)
            if not samples or samples[-1]['percent'] != p or samples[-1]['status'] != status:
                samples.append(dict(percent=p, status=status))
            if cancel_at is not None and (not canceled) and (cancel_at <= p < 99):
                user.SendMessageW(self.controls[1006], 245, 0, 0)
                canceled = True
            if user.IsWindowEnabled(self.controls[1005]):
                break
            assert time.monotonic() < deadline, 'GUI processing timeout'
            time.sleep(0.01)
        log = self.text(1010)
        final_sample = dict(percent=user.SendMessageW(self.controls[1011], 1032, 0, 0), status=self.text(1009))
        if not samples or final_sample != samples[-1]:
            samples.append(final_sample)
        return dict(status=self.text(1009), log=log, progress=samples, open_output_enabled=bool(user.IsWindowEnabled(self.controls[1007])), cancel_sent=canceled)

    def close(self):
        user.PostMessageW(self.hwnd, 16, 0, 0)
        self.process.wait(timeout=10)
