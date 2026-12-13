raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import ctypes as ct, time, subprocess, sys, os
from ctypes import wintypes as wt
USER = ct.WinDLL('user32', use_last_error=True)
USER.EnumWindows.argtypes = [ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM), wt.LPARAM]
USER.EnumChildWindows.argtypes = [wt.HWND, ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM), wt.LPARAM]
USER.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ct.c_int]
USER.GetClassNameW.argtypes = [wt.HWND, wt.LPWSTR, ct.c_int]
USER.GetWindowThreadProcessId.argtypes = [wt.HWND, ct.POINTER(wt.DWORD)]
USER.GetWindowRect.argtypes = [wt.HWND, ct.POINTER(wt.RECT)]
USER.IsWindowVisible.argtypes = [wt.HWND]
ENUM = ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

def txt(h, cls=False):
    b = ct.create_unicode_buffer(2048)
    (USER.GetClassNameW if cls else USER.GetWindowTextW)(h, b, len(b))
    return b.value

def owner(h):
    p = wt.DWORD()
    USER.GetWindowThreadProcessId(h, ct.byref(p))
    return p.value

def rect(h):
    r = wt.RECT()
    USER.GetWindowRect(h, ct.byref(r))
    return [r.left, r.top, r.right, r.bottom]

def allw(pid):
    out = []

    @ENUM
    def top(h, x):
        if owner(h) == pid:
            out.append(('top', h, txt(h), txt(h, 1), rect(h), bool(USER.IsWindowVisible(h))))

            @ENUM
            def ch(c, y):
                if owner(c) == pid:
                    out.append(('child', c, txt(c), txt(c, 1), rect(c), bool(USER.IsWindowVisible(c))))
                return True
            USER.EnumChildWindows(h, ch, 0)
        return True
    USER.EnumWindows(top, 0)
    return out
src = os.environ['ALICE_EXE']
p = subprocess.Popen([src])
print('pid', p.pid)
for i in range(20):
    time.sleep(0.25)
    ws = allw(p.pid)
    if ws:
        print('t', i, ws)
    if p.poll() is not None:
        print('exit', p.returncode)
        break
p.terminate()
p.wait(5)
