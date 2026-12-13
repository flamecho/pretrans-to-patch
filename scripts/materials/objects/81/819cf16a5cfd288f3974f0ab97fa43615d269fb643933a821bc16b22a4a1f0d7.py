"""Owned-process Windows GUI I/O with verified Unicode entry roundtrips."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import ctypes as c
from ctypes import wintypes as wt
import os
from pathlib import Path
import time

def wait_until(predicate, seconds, label):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        value = predicate()
        if value:
            return value
        time.sleep(0.15)
    raise TimeoutError(label)

class ProcessEntry(c.Structure):
    _fields_ = [('dwSize', wt.DWORD), ('cntUsage', wt.DWORD), ('th32ProcessID', wt.DWORD), ('th32DefaultHeapID', c.c_size_t), ('th32ModuleID', wt.DWORD), ('cntThreads', wt.DWORD), ('th32ParentProcessID', wt.DWORD), ('pcPriClassBase', wt.LONG), ('dwFlags', wt.DWORD), ('szExeFile', wt.WCHAR * 260)]

class MouseInput(c.Structure):
    _fields_ = [('dx', wt.LONG), ('dy', wt.LONG), ('mouseData', wt.DWORD), ('dwFlags', wt.DWORD), ('time', wt.DWORD), ('dwExtraInfo', c.c_size_t)]

class KeyboardInput(c.Structure):
    _fields_ = [('wVk', wt.WORD), ('wScan', wt.WORD), ('dwFlags', wt.DWORD), ('time', wt.DWORD), ('dwExtraInfo', c.c_size_t)]

class HardwareInput(c.Structure):
    _fields_ = [('uMsg', wt.DWORD), ('wParamL', wt.WORD), ('wParamH', wt.WORD)]

class InputUnion(c.Union):
    _fields_ = [('mi', MouseInput), ('ki', KeyboardInput), ('hi', HardwareInput)]

class Input(c.Structure):
    _anonymous_ = ('value',)
    _fields_ = [('type', wt.DWORD), ('value', InputUnion)]

class GuiThreadInfo(c.Structure):
    _fields_ = [('cbSize', wt.DWORD), ('flags', wt.DWORD), ('hwndActive', wt.HWND), ('hwndFocus', wt.HWND), ('hwndCapture', wt.HWND), ('hwndMenuOwner', wt.HWND), ('hwndMoveSize', wt.HWND), ('hwndCaret', wt.HWND), ('rcCaret', wt.RECT)]

class WindowsGui:

    def __init__(self):
        if os.name != 'nt':
            raise OSError('Native frozen-GUI verification requires Windows')
        self.u = c.WinDLL('user32', use_last_error=True)
        self.k = c.WinDLL('kernel32', use_last_error=True)
        self.ole = c.OleDLL('ole32')
        self.callback = c.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
        self.u.GetWindowThreadProcessId.argtypes = [wt.HWND, c.POINTER(wt.DWORD)]
        self.u.GetWindowThreadProcessId.restype = wt.DWORD
        self.u.GetWindowRect.argtypes = [wt.HWND, c.POINTER(wt.RECT)]
        self.u.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, c.c_int]
        self.u.GetWindowTextW.restype = c.c_int
        self.u.SetWindowTextW.argtypes = [wt.HWND, wt.LPCWSTR]
        self.u.SetWindowTextW.restype = wt.BOOL
        self.u.IsWindowVisible.argtypes = [wt.HWND]
        self.u.IsWindowEnabled.argtypes = [wt.HWND]
        self.u.GetWindow.argtypes = [wt.HWND, wt.UINT]
        self.u.GetWindow.restype = wt.HWND
        self.u.GetForegroundWindow.restype = wt.HWND
        self.u.SetForegroundWindow.argtypes = [wt.HWND]
        self.u.ShowWindow.argtypes = [wt.HWND, c.c_int]
        self.u.IsChild.argtypes = [wt.HWND, wt.HWND]
        self.u.GetGUIThreadInfo.argtypes = [wt.DWORD, c.POINTER(GuiThreadInfo)]
        self.u.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
        self.u.SendMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
        self.u.SendMessageW.restype = wt.LPARAM
        self.u.SendInput.argtypes = [wt.UINT, c.POINTER(Input), c.c_int]
        self.u.SendInput.restype = wt.UINT
        self.u.PeekMessageW.argtypes = [c.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT, wt.UINT]
        self.u.TranslateMessage.argtypes = [c.POINTER(wt.MSG)]
        self.u.DispatchMessageW.argtypes = [c.POINTER(wt.MSG)]
        self.u.DispatchMessageW.restype = wt.LPARAM
        self.u.SetCursorPos.argtypes = [c.c_int, c.c_int]
        self.u.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD, c.c_int, c.c_int, c.c_int, c.c_int, wt.HWND, wt.HMENU, wt.HINSTANCE, c.c_void_p]
        self.u.CreateWindowExW.restype = wt.HWND
        self.u.DestroyWindow.argtypes = [wt.HWND]
        self.u.IsWindow.argtypes = [wt.HWND]
        self.k.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
        self.k.OpenProcess.restype = wt.HANDLE
        self.k.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, c.POINTER(wt.DWORD)]
        self.k.CloseHandle.argtypes = [wt.HANDLE]
        self.k.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
        self.k.CreateToolhelp32Snapshot.restype = wt.HANDLE
        self.k.Process32FirstW.argtypes = [wt.HANDLE, c.POINTER(ProcessEntry)]
        self.k.Process32NextW.argtypes = [wt.HANDLE, c.POINTER(ProcessEntry)]
        self.k.GlobalAlloc.argtypes = [wt.UINT, c.c_size_t]
        self.k.GlobalAlloc.restype = wt.HANDLE
        self.k.GlobalLock.argtypes = [wt.HANDLE]
        self.k.GlobalLock.restype = c.c_void_p
        self.k.GlobalUnlock.argtypes = [wt.HANDLE]
        self.k.GlobalFree.argtypes = [wt.HANDLE]
        self.u.OpenClipboard.argtypes = [wt.HWND]
        self.u.GetClipboardData.argtypes = [wt.UINT]
        self.u.GetClipboardData.restype = wt.HANDLE
        self.u.SetClipboardData.argtypes = [wt.UINT, wt.HANDLE]
        self.u.SetClipboardData.restype = wt.HANDLE
        self.u.GetClipboardSequenceNumber.restype = wt.DWORD
        self.u.GetOpenClipboardWindow.restype = wt.HWND
        self.u.GetClipboardOwner.restype = wt.HWND
        self.ole.OleGetClipboard.argtypes = [c.POINTER(c.c_void_p)]
        self.ole.OleGetClipboard.restype = c.c_long
        self.ole.OleSetClipboard.argtypes = [c.c_void_p]
        self.ole.OleSetClipboard.restype = c.c_long
        self.original_clipboard = c.c_void_p()
        self.clipboard_owner = None
        self.last_clipboard_sequence = None
        self.clipboard_restore_status = 'NOT_USED'
        self.clipboard_operation = 'NONE'
        self.owned_clipboard_pids = {os.getpid()}
        self.previous_foreground = self.u.GetForegroundWindow()
        self.ole_initialized = False
        try:
            self.u.SetProcessDpiAwarenessContext(c.c_void_p(-4))
        except AttributeError:
            self.u.SetProcessDPIAware()

    def windows(self, parent=None):
        result = []

        @self.callback
        def collect(hwnd, _):
            result.append(hwnd)
            return True
        if parent is None:
            self.u.EnumWindows(collect, 0)
        else:
            self.u.EnumChildWindows(wt.HWND(parent), collect, 0)
        return result

    def text(self, hwnd, class_name=False):
        buffer = c.create_unicode_buffer(32768)
        fn = self.u.GetClassNameW if class_name else self.u.GetWindowTextW
        fn(wt.HWND(hwnd), buffer, len(buffer))
        return buffer.value

    def rect(self, hwnd):
        value = wt.RECT()
        if not self.u.GetWindowRect(hwnd, c.byref(value)):
            raise OSError('Cannot read the owned GUI rectangle')
        return [value.left, value.top, value.right, value.bottom]

    def pid(self, hwnd):
        pid = wt.DWORD()
        self.u.GetWindowThreadProcessId(hwnd, c.byref(pid))
        return pid.value

    def process_image(self, hwnd):
        handle = self.k.OpenProcess(4096, False, self.pid(hwnd))
        if not handle:
            return None
        try:
            buffer = c.create_unicode_buffer(32768)
            count = wt.DWORD(len(buffer))
            if not self.k.QueryFullProcessImageNameW(handle, 0, buffer, c.byref(count)):
                return None
            return Path(buffer.value).resolve()
        finally:
            self.k.CloseHandle(handle)

    def process_tree(self, root_pid):
        snapshot = self.k.CreateToolhelp32Snapshot(2, 0)
        if snapshot == c.c_void_p(-1).value:
            raise OSError("Cannot inventory this launch's process tree")
        parents = {}
        try:
            entry = ProcessEntry()
            entry.dwSize = c.sizeof(entry)
            present = self.k.Process32FirstW(snapshot, c.byref(entry))
            while present:
                parents[entry.th32ProcessID] = entry.th32ParentProcessID
                present = self.k.Process32NextW(snapshot, c.byref(entry))
        finally:
            self.k.CloseHandle(snapshot)
        owned = {root_pid}
        while True:
            expanded = owned | {pid for pid, parent in parents.items() if parent in owned}
            if expanded == owned:
                return owned
            owned = expanded

    def is_owned(self, hwnd, launch_pid, executable):
        return self.pid(hwnd) in self.process_tree(launch_pid) and self.process_image(hwnd) == Path(executable).resolve()

    def activate(self, hwnd, launch_pid, executable):
        if not self.is_owned(hwnd, launch_pid, executable):
            raise ValueError("Refusing input to a window outside this launch's process tree")
        self.u.ShowWindow(hwnd, 9)
        self.u.SetForegroundWindow(hwnd)
        wait_until(lambda: self.u.GetForegroundWindow() == hwnd, 5, "Cannot focus this launch's owned GUI")

    def _send(self, values):
        array = (Input * len(values))(*values)
        if self.u.SendInput(len(values), array, c.sizeof(Input)) != len(values):
            raise OSError('Windows did not accept the owned GUI input events')

    def pump_messages(self):
        message = wt.MSG()
        while self.u.PeekMessageW(c.byref(message), None, 0, 0, 1):
            self.u.TranslateMessage(c.byref(message))
            self.u.DispatchMessageW(c.byref(message))

    def pause(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.pump_messages()
            time.sleep(0.01)

    def key(self, virtual_key, *, control=False):

        def item(key, up=False):
            value = Input()
            value.type = 1
            value.ki = KeyboardInput(key, 0, 2 if up else 0, 0, 0)
            return value
        events = ([item(17)] if control else []) + [item(virtual_key), item(virtual_key, True)] + ([item(17, True)] if control else [])
        self._send(events)
        self.pause(0.12)

    def unicode_text(self, value):
        encoded = str(value).encode('utf-16-le')
        events = []
        for offset in range(0, len(encoded), 2):
            code_unit = int.from_bytes(encoded[offset:offset + 2], 'little')
            down, up = (Input(), Input())
            down.type = up.type = 1
            down.ki = KeyboardInput(0, code_unit, 4, 0, 0)
            up.ki = KeyboardInput(0, code_unit, 4 | 2, 0, 0)
            events.extend((down, up))
        if events:
            self._send(events)
        self.pause(0.15)

    def click(self, hwnd, root, launch_pid, executable):
        self.activate(root, launch_pid, executable)
        if hwnd != root and (not self.u.IsChild(root, hwnd)):
            raise ValueError('Refusing to click a control outside the owned GUI')
        if not self.u.IsWindowVisible(hwnd) or not self.u.IsWindowEnabled(hwnd):
            raise ValueError('Owned GUI control is hidden or disabled')
        left, top, right, bottom = self.rect(hwnd)
        self.u.SetCursorPos((left + right) // 2, (top + bottom) // 2)
        down, up = (Input(), Input())
        down.type = up.type = 0
        down.mi = MouseInput(0, 0, 0, 2, 0, 0)
        up.mi = MouseInput(0, 0, 0, 4, 0, 0)
        self._send([down, up])
        self.pause(0.18)

    def begin_clipboard(self):
        if self.ole_initialized:
            return
        status = self.ole.OleInitialize(None)
        if status not in (0, 1):
            raise OSError('Cannot preserve the existing clipboard for GUI verification')
        self.ole_initialized = True
        if self.ole.OleGetClipboard(c.byref(self.original_clipboard)) != 0:
            raise OSError('Cannot retain the existing clipboard data object')
        self.clipboard_owner = self.u.CreateWindowExW(0, 'STATIC', 'MIYAKO verifier clipboard', 2147483648, 0, 0, 0, 0, None, None, None, None)
        if not self.clipboard_owner:
            raise OSError("Cannot create this verifier's private clipboard owner")
        self.clipboard_restore_status = 'PRESERVED_IN_MEMORY'

    def _open_clipboard(self):

        def attempt():
            self.pump_messages()
            return self.u.OpenClipboard(self.clipboard_owner)
        try:
            wait_until(attempt, 5, 'Clipboard stayed busy during owned GUI verification')
        except TimeoutError as error:
            owner = self.u.GetOpenClipboardWindow()
            raise TimeoutError(f'Clipboard stayed busy during {self.clipboard_operation}; open-owner PID={(self.pid(owner) if owner else None)}; private-owner-valid={bool(self.u.IsWindow(self.clipboard_owner))}; winerror={c.get_last_error()}') from error

    def clipboard_write(self, text):
        self.begin_clipboard()
        self.clipboard_operation = 'write_unicode_path_or_sentinel'
        data = (str(text) + '\x00').encode('utf-16-le')
        handle = self.k.GlobalAlloc(2, len(data))
        if not handle:
            raise MemoryError('Cannot allocate temporary clipboard text')
        pointer = self.k.GlobalLock(handle)
        if not pointer:
            self.k.GlobalFree(handle)
            raise MemoryError('Cannot lock temporary clipboard text')
        c.memmove(pointer, data, len(data))
        self.k.GlobalUnlock(handle)
        transferred = False
        try:
            self._open_clipboard()
            try:
                if not self.u.EmptyClipboard() or not self.u.SetClipboardData(13, handle):
                    raise OSError('Cannot set temporary Unicode path text')
                transferred = True
            finally:
                self.u.CloseClipboard()
        finally:
            if not transferred:
                self.k.GlobalFree(handle)
        self.last_clipboard_sequence = self.u.GetClipboardSequenceNumber()

    def clipboard_read(self):
        self.clipboard_operation = 'read_copied_entry_text'
        self._open_clipboard()
        try:
            handle = self.u.GetClipboardData(13)
            if not handle:
                raise ValueError('The GUI selection did not copy Unicode path text')
            pointer = self.k.GlobalLock(handle)
            if not pointer:
                raise OSError('Cannot read the copied GUI path')
            try:
                value = c.wstring_at(pointer)
            finally:
                self.k.GlobalUnlock(handle)
        finally:
            self.u.CloseClipboard()
        self.last_clipboard_sequence = self.u.GetClipboardSequenceNumber()
        return value

    def fill_verified(self, hwnd, value, root, launch_pid, executable):
        self.click(hwnd, root, launch_pid, executable)
        thread = self.u.GetWindowThreadProcessId(root, None)
        info = GuiThreadInfo()
        info.cbSize = c.sizeof(info)
        if not self.u.GetGUIThreadInfo(thread, c.byref(info)) or not (info.hwndFocus == root or self.u.IsChild(root, info.hwndFocus)):
            raise ValueError('Windows keyboard focus left the owned GUI')
        self.key(65, control=True)
        self.unicode_text(value)
        observed = self.read_entry(hwnd, root, launch_pid, executable)
        if observed != str(value):
            raise ValueError('The actual GUI input value differs from its requested Unicode path')
        return observed

    def read_entry(self, hwnd, root, launch_pid, executable):
        self.activate(root, launch_pid, executable)
        if hwnd != root and (not self.u.IsChild(root, hwnd)):
            raise ValueError('Refusing to read a control outside the owned GUI')
        return self.text(hwnd)

    def dialog_text(self, hwnd):
        values = [self.text(h) for h in self.windows(hwnd) if self.text(h)]
        return '\n'.join((value for value in values if value))

    def close_owned_window(self, hwnd, launch_pid, executable):
        if hwnd and self.is_owned(hwnd, launch_pid, executable):
            self.u.PostMessageW(hwnd, 16, 0, 0)

    def finish(self):
        if self.ole_initialized:
            owner = self.u.GetClipboardOwner()
            owned_copy = owner and self.pid(owner) in self.owned_clipboard_pids
            if self.last_clipboard_sequence is not None and (self.u.GetClipboardSequenceNumber() == self.last_clipboard_sequence or owned_copy):
                status = self.ole.OleSetClipboard(self.original_clipboard)
                if status == 0:
                    self.ole.OleFlushClipboard()
                    self.clipboard_restore_status = 'RESTORED_ORIGINAL_DATA_OBJECT'
                else:
                    self.clipboard_restore_status = 'RESTORE_FAILED'
            else:
                self.clipboard_restore_status = 'LEFT_NEWER_CLIPBOARD_UNCHANGED'
            if self.original_clipboard.value:
                table = c.cast(self.original_clipboard, c.POINTER(c.POINTER(c.c_void_p))).contents
                release = c.WINFUNCTYPE(c.c_ulong, c.c_void_p)(table[2])
                release(self.original_clipboard)
            self.ole.OleUninitialize()
        if self.clipboard_owner:
            self.u.DestroyWindow(self.clipboard_owner)
        if self.previous_foreground and self.u.IsWindow(self.previous_foreground):
            self.u.SetForegroundWindow(self.previous_foreground)
