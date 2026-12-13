raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import ctypes, ctypes.wintypes as wt, time, os, sys
GAMEDIR = _ptp_config.value('input_5022d6762d')
EXE = os.path.join(GAMEDIR, 'OmegaVampire.exe')
u32 = ctypes.WinDLL('user32', use_last_error=True)
k32 = ctypes.WinDLL('kernel32', use_last_error=True)
psapi = ctypes.WinDLL('psapi')
psapi.EnumProcessModules.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD)]
psapi.GetModuleBaseNameW.argtypes = [wt.HANDLE, wt.HMODULE, wt.LPWSTR, wt.DWORD]

class STARTUPINFOW(ctypes.Structure):
    _fields_ = [('cb', wt.DWORD), ('lpReserved', wt.LPWSTR), ('lpDesktop', wt.LPWSTR), ('lpTitle', wt.LPWSTR), ('dwX', wt.DWORD), ('dwY', wt.DWORD), ('dwXSize', wt.DWORD), ('dwYSize', wt.DWORD), ('dwXCountChars', wt.DWORD), ('dwYCountChars', wt.DWORD), ('dwFillAttribute', wt.DWORD), ('dwFlags', wt.DWORD), ('wShowWindow', wt.WORD), ('cbReserved2', wt.WORD), ('lpReserved2', ctypes.c_void_p), ('hStdInput', wt.HANDLE), ('hStdOutput', wt.HANDLE), ('hStdError', wt.HANDLE)]

class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [('hProcess', wt.HANDLE), ('hThread', wt.HANDLE), ('dwProcessId', wt.DWORD), ('dwThreadId', wt.DWORD)]
si = STARTUPINFOW()
si.cb = ctypes.sizeof(si)
pi = PROCESS_INFORMATION()
cmd = ctypes.create_unicode_buffer('"%s"' % EXE)
if not k32.CreateProcessW(None, cmd, None, None, False, 0, None, GAMEDIR, ctypes.byref(si), ctypes.byref(pi)):
    print('fail', ctypes.get_last_error())
    sys.exit()
pid = pi.dwProcessId
print('pid', pid)
time.sleep(10)
code = wt.DWORD()
k32.GetExitCodeProcess(pi.hProcess, ctypes.byref(code))
print('exit code', code.value, '(259=alive)')
EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

def cb(hwnd, lparam):
    p = wt.DWORD()
    u32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
    ln = u32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(ln + 1)
    u32.GetWindowTextW(hwnd, buf, ln + 1)
    cls = ctypes.create_unicode_buffer(256)
    u32.GetClassNameW(hwnd, cls, 256)
    vis = u32.IsWindowVisible(hwnd)
    tag = '  <== OURS' if p.value == pid else ''
    if buf.value or vis:
        print(f'  pid={p.value} vis={vis} class={cls.value!r} title={buf.value!r}{tag}')
    return True
print('=== top-level windows ===')
u32.EnumWindows(EnumWindowsProc(cb), 0)
arr = (ctypes.c_void_p * 1024)()
need = wt.DWORD()
if psapi.EnumProcessModules(pi.hProcess, arr, ctypes.sizeof(arr), ctypes.byref(need)):
    n = need.value // ctypes.sizeof(ctypes.c_void_p)
    names = []
    for i in range(n):
        b = ctypes.create_unicode_buffer(260)
        if psapi.GetModuleBaseNameW(pi.hProcess, wt.HMODULE(arr[i]), b, 260):
            names.append(b.value)
    print('modules', len(names), names)
k32.TerminateProcess(pi.hProcess, 0)
print('terminated')
