"""Vampire Sweetie 运行期内存探针：
1) 读 VM 的 PC / 脚本基址
2) 扫全进程内存，找「连续合法 cp932 u16」的长 run（运行期码表候选）
3) 按需 dump 区间
用法: python memprobe.py --proc VAMPIRESWEETIE.exe [--scan] [--pc]
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import ctypes
import ctypes.wintypes as wt
import sys
import struct
k32 = ctypes.WinDLL('kernel32', use_last_error=True)
PROCESS_QUERY_INFORMATION = 1024
PROCESS_VM_READ = 16
MEM_COMMIT = 4096

class MEMORY_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [('BaseAddress', ctypes.c_void_p), ('AllocationBase', ctypes.c_void_p), ('AllocationProtect', wt.DWORD), ('RegionSize', ctypes.c_size_t), ('State', wt.DWORD), ('Protect', wt.DWORD), ('Type', wt.DWORD)]

class PROCESSENTRY32(ctypes.Structure):
    _fields_ = [('dwSize', wt.DWORD), ('cntUsage', wt.DWORD), ('th32ProcessID', wt.DWORD), ('th32DefaultHeapID', ctypes.POINTER(ctypes.c_ulong)), ('th32ModuleID', wt.DWORD), ('cntThreads', wt.DWORD), ('th32ParentProcessID', wt.DWORD), ('pcPriClassBase', ctypes.c_long), ('dwFlags', wt.DWORD), ('szExeFile', ctypes.c_char * 260)]

def find_pid(name):
    snap = k32.CreateToolhelp32Snapshot(2, 0)
    pe = PROCESSENTRY32()
    pe.dwSize = ctypes.sizeof(PROCESSENTRY32)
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
    mbi = MEMORY_BASIC_INFORMATION()
    while addr < 2147483648:
        r = k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi))
        if not r or mbi.RegionSize == 0:
            break
        if mbi.State == MEM_COMMIT and mbi.Protect & 6 != 1:
            yield (int(mbi.BaseAddress or 0), int(mbi.RegionSize))
        addr = int(mbi.BaseAddress or 0) + int(mbi.RegionSize)

def ok_cp932(w):
    hi, lo = (w >> 8, w & 255)
    return (129 <= hi <= 159 or 224 <= hi <= 252) and (64 <= lo <= 126 or 128 <= lo <= 252)

def scan_tables(h, minrun=150):
    hits = []
    for base, size in regions(h):
        if size > 100663296:
            continue
        data = read(h, base, size)
        if not data or len(data) < minrun * 2:
            continue
        n = len(data) // 2
        vals = struct.unpack_from('<%dH' % n, data, 0)
        i = 0
        while i < n:
            if ok_cp932(vals[i]):
                j = i
                while j < n and ok_cp932(vals[j]):
                    j += 1
                if j - i >= minrun:
                    hits.append((base + i * 2, j - i, data[i * 2:i * 2 + 40]))
                i = j
            else:
                i += 1
    hits.sort(key=lambda x: -x[1])
    return hits

def main():
    proc = 'VAMPIRESWEETIE.exe'
    if '--proc' in sys.argv:
        proc = sys.argv[sys.argv.index('--proc') + 1]
    pid = find_pid(proc)
    if not pid:
        print('进程未运行')
        return 2
    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not h:
        print('OpenProcess 失败 err=%d' % ctypes.get_last_error())
        return 3
    print('== VM 状态')
    for name, ad in (('script_base 0x4f11a8', 5181864), ('pc 0x4f11ac', 5181868)):
        b = read(h, ad, 4)
        if b:
            v = struct.unpack('<I', b)[0]
            print('  %-22s = 0x%08x' % (name, v))
            nb = read(h, v, 96)
            if nb:
                print('     附近: %s' % nb.hex(' '))
    if '--scan' in sys.argv:
        print('== 扫描「连续合法 cp932 u16」run（≥150）')
        hits = scan_tables(h)
        print('  命中 %d 段' % len(hits))
        for base, n, samp in hits[:20]:
            print('   @%08x  %5d 项  %s' % (base, n, samp.hex(' ')))
    k32.CloseHandle(h)
    return 0
if __name__ == '__main__':
    sys.exit(main())
