raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import ctypes, ctypes.wintypes as wt, time, os, sys
GAMEDIR = _ptp_config.value('input_772e9c0978')
EXE = sys.argv[1] if len(sys.argv) > 1 else os.path.join(GAMEDIR, 'OmegaVampire.exe')
u32 = ctypes.WinDLL('user32', use_last_error=True)
k32 = ctypes.WinDLL('kernel32', use_last_error=True)
psapi = ctypes.WinDLL('psapi')

class PMC(ctypes.Structure):
    _fields_ = [('cb', wt.DWORD), ('PageFaultCount', wt.DWORD), ('PeakWorkingSetSize', ctypes.c_size_t), ('WorkingSetSize', ctypes.c_size_t), ('QuotaPeakPagedPoolUsage', ctypes.c_size_t), ('QuotaPagedPoolUsage', ctypes.c_size_t), ('QuotaPeakNonPagedPoolUsage', ctypes.c_size_t), ('QuotaNonPagedPoolUsage', ctypes.c_size_t), ('PagefileUsage', ctypes.c_size_t), ('PeakPagefileUsage', ctypes.c_size_t)]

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

def ours_windows():
    res = []
    P = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

    def cb(hwnd, l):
        p = wt.DWORD()
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid:
            ln = u32.GetWindowTextLengthW(hwnd)
            b = ctypes.create_unicode_buffer(ln + 1)
            u32.GetWindowTextW(hwnd, b, ln + 1)
            c = ctypes.create_unicode_buffer(256)
            u32.GetClassNameW(hwnd, c, 256)
            res.append((hwnd, c.value, b.value, u32.IsWindowVisible(hwnd)))
        return True
    u32.EnumWindows(P(cb), 0)
    return res
for t in range(0, 61, 5):
    if t:
        time.sleep(5)
    code = wt.DWORD()
    k32.GetExitCodeProcess(pi.hProcess, ctypes.byref(code))
    pmc = PMC()
    pmc.cb = ctypes.sizeof(pmc)
    psapi.GetProcessMemoryInfo(pi.hProcess, ctypes.byref(pmc), ctypes.sizeof(pmc))
    TH = ctypes.WinDLL('kernel32')
    print(f't={t:3d}s exit={code.value} WS={pmc.WorkingSetSize // 1024}KB pagefile={pmc.PagefileUsage // 1024}KB wins={ours_windows()}')
    if code.value != 259:
        break
k32.TerminateProcess(pi.hProcess, 0)
print('done')
