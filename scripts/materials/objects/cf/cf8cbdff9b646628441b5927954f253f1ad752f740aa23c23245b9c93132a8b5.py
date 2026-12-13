raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import ctypes, ctypes.wintypes as wt, time, os, sys
GAMEDIR = _ptp_config.value('input_bac0cdc62e')
EXE = os.path.join(GAMEDIR, 'OmegaVampire.exe')
u32 = ctypes.WinDLL('user32', use_last_error=True)
k32 = ctypes.WinDLL('kernel32', use_last_error=True)

class STARTUPINFOW(ctypes.Structure):
    _fields_ = [('cb', wt.DWORD), ('lpReserved', wt.LPWSTR), ('lpDesktop', wt.LPWSTR), ('lpTitle', wt.LPWSTR), ('dwX', wt.DWORD), ('dwY', wt.DWORD), ('dwXSize', wt.DWORD), ('dwYSize', wt.DWORD), ('dwXCountChars', wt.DWORD), ('dwYCountChars', wt.DWORD), ('dwFillAttribute', wt.DWORD), ('dwFlags', wt.DWORD), ('wShowWindow', wt.WORD), ('cbReserved2', wt.WORD), ('lpReserved2', ctypes.c_void_p), ('hStdInput', wt.HANDLE), ('hStdOutput', wt.HANDLE), ('hStdError', wt.HANDLE)]

class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [('hProcess', wt.HANDLE), ('hThread', wt.HANDLE), ('dwProcessId', wt.DWORD), ('dwThreadId', wt.DWORD)]

class PROCESSENTRY32(ctypes.Structure):
    _fields_ = [('dwSize', wt.DWORD), ('cntUsage', wt.DWORD), ('th32ProcessID', wt.DWORD), ('th32DefaultHeapID', ctypes.c_void_p), ('th32ModuleID', wt.DWORD), ('cntThreads', wt.DWORD), ('th32ParentProcessID', wt.DWORD), ('pcPriClassBase', ctypes.c_long), ('dwFlags', wt.DWORD), ('szExeFile', ctypes.c_char * 260)]

def snapshot():
    TH32CS_SNAPPROCESS = 2
    h = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    pe = PROCESSENTRY32()
    pe.dwSize = ctypes.sizeof(pe)
    out = []
    if k32.Process32First(h, ctypes.byref(pe)):
        while True:
            out.append((pe.th32ProcessID, pe.th32ParentProcessID, pe.szExeFile.decode('latin1')))
            if not k32.Process32Next(h, ctypes.byref(pe)):
                break
    k32.CloseHandle(h)
    return out
si = STARTUPINFOW()
si.cb = ctypes.sizeof(si)
pi = PROCESS_INFORMATION()
cmd = ctypes.create_unicode_buffer('"%s"' % EXE)
k32.CreateProcessW(None, cmd, None, None, False, 0, None, GAMEDIR, ctypes.byref(si), ctypes.byref(pi))
pid = pi.dwProcessId
print('pid', pid)
before = {p[0] for p in snapshot()}
P = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

def wins_ours():
    res = []

    def cb(hwnd, l):
        p = wt.DWORD()
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid:
            ln = u32.GetWindowTextLengthW(hwnd)
            b = ctypes.create_unicode_buffer(ln + 1)
            u32.GetWindowTextW(hwnd, b, ln + 1)
            c = ctypes.create_unicode_buffer(256)
            u32.GetClassNameW(hwnd, c, 256)
            res.append((hex(hwnd), c.value, b.value, u32.IsWindowVisible(hwnd)))
        return True
    u32.EnumWindows(P(cb), 0)
    return res
for i in range(0, 90):
    time.sleep(0.4)
    code = wt.DWORD()
    k32.GetExitCodeProcess(pi.hProcess, ctypes.byref(code))
    w = wins_ours()
    if w or i % 5 == 0:
        print(f't={i * 0.4:5.1f}s exit={code.value} wins={w}')
    if code.value != 259:
        print('EXITED at', i * 0.4, 'code', code.value)
        break
print('=== new processes ===')
for p in snapshot():
    if p[0] not in before:
        print('  pid=%d ppid=%d %s' % p)
k32.TerminateProcess(pi.hProcess, 0)
print('done')
