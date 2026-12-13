"""在运行中的游戏进程里搜字节模式（找解码后的脚本区）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import ctypes
import ctypes.wintypes as wt
import sys
k32 = ctypes.WinDLL('kernel32', use_last_error=True)
PROCESS_QUERY_INFORMATION = 1024
PROCESS_VM_READ = 16
MEM_COMMIT = 4096

class MBI(ctypes.Structure):
    _fields_ = [('BaseAddress', ctypes.c_void_p), ('AllocationBase', ctypes.c_void_p), ('AllocationProtect', wt.DWORD), ('RegionSize', ctypes.c_size_t), ('State', wt.DWORD), ('Protect', wt.DWORD), ('Type', wt.DWORD)]

class PE32(ctypes.Structure):
    _fields_ = [('dwSize', wt.DWORD), ('cntUsage', wt.DWORD), ('th32ProcessID', wt.DWORD), ('th32DefaultHeapID', ctypes.POINTER(ctypes.c_ulong)), ('th32ModuleID', wt.DWORD), ('cntThreads', wt.DWORD), ('th32ParentProcessID', wt.DWORD), ('pcPriClassBase', ctypes.c_long), ('dwFlags', wt.DWORD), ('szExeFile', ctypes.c_char * 260)]

def find_pid(name):
    snap = k32.CreateToolhelp32Snapshot(2, 0)
    pe = PE32()
    pe.dwSize = ctypes.sizeof(PE32)
    ok = k32.Process32First(snap, ctypes.byref(pe))
    while ok:
        if pe.szExeFile.decode('mbcs', 'replace').lower() == name.lower():
            k32.CloseHandle(snap)
            return pe.th32ProcessID
        ok = k32.Process32Next(snap, ctypes.byref(pe))
    k32.CloseHandle(snap)
    return None

def read(h, addr, size):
    buf = ctypes.create_string_buffer(size)
    n = ctypes.c_size_t(0)
    if not k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, size, ctypes.byref(n)):
        return None
    return buf.raw[:n.value]

def regions(h):
    addr = 0
    mbi = MBI()
    while addr < 2147483648:
        r = k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi))
        if not r or mbi.RegionSize == 0:
            break
        if mbi.State == MEM_COMMIT and mbi.Protect & 6 != 1:
            yield (int(mbi.BaseAddress or 0), int(mbi.RegionSize))
        addr = int(mbi.BaseAddress or 0) + int(mbi.RegionSize)

def main():
    pats = {'%K%P': b'%K%P', 'する': 'する'.encode('cp932'), '大き': '大き'.encode('cp932'), 'という': 'という'.encode('cp932')}
    pid = find_pid('VAMPIRESWEETIE.exe')
    if not pid:
        return 2
    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    for base, size in regions(h):
        if size > 134217728:
            continue
        data = read(h, base, size)
        if not data:
            continue
        res = {k: data.count(p) for k, p in pats.items()}
        if res['%K%P'] or res['という'] > 5:
            print('  区 @%08x size=%7d  %s' % (base, size, res))
    k32.CloseHandle(h)
    return 0
if __name__ == '__main__':
    sys.exit(main())
