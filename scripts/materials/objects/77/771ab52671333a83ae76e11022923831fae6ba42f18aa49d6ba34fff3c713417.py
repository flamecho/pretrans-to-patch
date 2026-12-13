raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import ctypes, ctypes.wintypes as wt, time, os, sys
GAMEDIR = _ptp_config.value('input_affb35006c')
EXE = sys.argv[2] if len(sys.argv) > 2 else os.path.join(GAMEDIR, 'OmegaVampire.exe')
WAIT = float(sys.argv[1]) if len(sys.argv) > 1 else 12.0
OUT = _ptp_config.value('input_7ad9303f43')
os.makedirs(OUT, exist_ok=True)
k32 = ctypes.WinDLL('kernel32', use_last_error=True)
k32.VirtualQueryEx.restype = ctypes.c_size_t
k32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t]
k32.ReadProcessMemory.restype = wt.BOOL
k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]

class STARTUPINFOW(ctypes.Structure):
    _fields_ = [('cb', wt.DWORD), ('lpReserved', wt.LPWSTR), ('lpDesktop', wt.LPWSTR), ('lpTitle', wt.LPWSTR), ('dwX', wt.DWORD), ('dwY', wt.DWORD), ('dwXSize', wt.DWORD), ('dwYSize', wt.DWORD), ('dwXCountChars', wt.DWORD), ('dwYCountChars', wt.DWORD), ('dwFillAttribute', wt.DWORD), ('dwFlags', wt.DWORD), ('wShowWindow', wt.WORD), ('cbReserved2', wt.WORD), ('lpReserved2', ctypes.c_void_p), ('hStdInput', wt.HANDLE), ('hStdOutput', wt.HANDLE), ('hStdError', wt.HANDLE)]

class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [('hProcess', wt.HANDLE), ('hThread', wt.HANDLE), ('dwProcessId', wt.DWORD), ('dwThreadId', wt.DWORD)]

class MBI64(ctypes.Structure):
    _fields_ = [('BaseAddress', ctypes.c_ulonglong), ('AllocationBase', ctypes.c_ulonglong), ('AllocationProtect', wt.DWORD), ('__a1', wt.DWORD), ('RegionSize', ctypes.c_ulonglong), ('State', wt.DWORD), ('Protect', wt.DWORD), ('Type', wt.DWORD), ('__a2', wt.DWORD)]
MEM_COMMIT = 4096
PAGE_GUARD = 256
PAGE_NOACCESS = 1

def main():
    si = STARTUPINFOW()
    si.cb = ctypes.sizeof(si)
    pi = PROCESS_INFORMATION()
    cmd = ctypes.create_unicode_buffer('"%s"' % EXE)
    if not k32.CreateProcessW(None, cmd, None, None, False, 0, None, GAMEDIR, ctypes.byref(si), ctypes.byref(pi)):
        print('CreateProcess failed', ctypes.get_last_error())
        return
    print('pid', pi.dwProcessId)
    t0 = time.time()
    while time.time() - t0 < WAIT:
        time.sleep(0.5)
        code = wt.DWORD()
        k32.GetExitCodeProcess(pi.hProcess, ctypes.byref(code))
        if code.value != 259:
            print('exited early @%.1fs code=%d' % (time.time() - t0, code.value))
            break
    idx = open(os.path.join(OUT, 'index.txt'), 'w')
    mf = open(os.path.join(OUT, 'mem.bin'), 'wb')
    buf = ctypes.create_string_buffer(1 << 20)
    addr = 0
    total = 0
    regions = 0
    while addr < 2147483648:
        mbi = MBI64()
        if not k32.VirtualQueryEx(pi.hProcess, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi)):
            break
        base = mbi.BaseAddress
        size = mbi.RegionSize
        if mbi.State == MEM_COMMIT and (not mbi.Protect & (PAGE_GUARD | PAGE_NOACCESS)) and size:
            off = 0
            start_off = mf.tell()
            wrote = 0
            base0 = base
            gap = False
            while off < size:
                n = min(1 << 20, size - off)
                got = ctypes.c_size_t(0)
                if k32.ReadProcessMemory(pi.hProcess, ctypes.c_void_p(base + off), buf, n, ctypes.byref(got)) and got.value:
                    if gap or wrote == 0:
                        if wrote:
                            idx.write('%016x %x %x\n' % (base0, wrote, start_off))
                        base0 = base + off
                        start_off = mf.tell()
                        wrote = 0
                        gap = False
                    mf.write(buf.raw[:got.value])
                    wrote += got.value
                    total += got.value
                    off += got.value
                else:
                    if wrote:
                        idx.write('%016x %x %x\n' % (base0, wrote, start_off))
                        wrote = 0
                    gap = True
                    off += n
            if wrote:
                idx.write('%016x %x %x\n' % (base0, wrote, start_off))
            regions += 1
        nxt = base + (size if size else 4096)
        addr = nxt if nxt > addr else addr + 4096
    idx.close()
    mf.close()
    print('regions', regions, 'bytes', total, '->', OUT)
    k32.TerminateProcess(pi.hProcess, 0)
    k32.CloseHandle(pi.hProcess)
    k32.CloseHandle(pi.hThread)
main()
