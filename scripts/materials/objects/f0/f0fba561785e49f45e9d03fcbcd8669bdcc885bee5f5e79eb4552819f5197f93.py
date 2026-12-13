"""从运行中的进程按内存区段 dump（Windows，ReadProcessMemory）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import ctypes, ctypes.wintypes as wt, sys, os, struct, zlib, re
PID = int(sys.argv[1])
OUT = _ptp_config.value('input_0d644d8171')
os.makedirs(OUT, exist_ok=True)
k32 = ctypes.WinDLL('kernel32', use_last_error=True)
k32.VirtualQueryEx.restype = ctypes.c_size_t
k32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t]
k32.ReadProcessMemory.restype = wt.BOOL
k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]

class MBI64(ctypes.Structure):
    _fields_ = [('BaseAddress', ctypes.c_ulonglong), ('AllocationBase', ctypes.c_ulonglong), ('AllocationProtect', wt.DWORD), ('__a1', wt.DWORD), ('RegionSize', ctypes.c_ulonglong), ('State', wt.DWORD), ('Protect', wt.DWORD), ('Type', wt.DWORD), ('__a2', wt.DWORD)]
MEM_COMMIT = 4096
PAGE_GUARD = 256
PAGE_NOACCESS = 1
PROCESS_QUERY_INFORMATION = 1024
PROCESS_VM_READ = 16
h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, PID)
if not h:
    print('OpenProcess failed', ctypes.get_last_error())
    sys.exit(1)
print('opened', PID)
idx = open(os.path.join(OUT, 'index.txt'), 'w')
mf = open(os.path.join(OUT, 'mem.bin'), 'wb')
buf = ctypes.create_string_buffer(1 << 20)
addr = 0
total = 0
regions = 0
while addr < 2147483648:
    mbi = MBI64()
    if not k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi)):
        break
    base = mbi.BaseAddress
    size = mbi.RegionSize
    if mbi.State == MEM_COMMIT and (not mbi.Protect & (PAGE_GUARD | PAGE_NOACCESS)) and size:
        off = 0
        start = mf.tell()
        wrote = 0
        b0 = base
        gap = False
        while off < size:
            n = min(1 << 20, size - off)
            got = ctypes.c_size_t(0)
            if k32.ReadProcessMemory(h, ctypes.c_void_p(base + off), buf, n, ctypes.byref(got)) and got.value:
                if gap or wrote == 0:
                    if wrote:
                        idx.write('%016x %x %x\n' % (b0, wrote, start))
                    b0 = base + off
                    start = mf.tell()
                    wrote = 0
                    gap = False
                mf.write(buf.raw[:got.value])
                wrote += got.value
                total += got.value
                off += got.value
            else:
                if wrote:
                    idx.write('%016x %x %x\n' % (b0, wrote, start))
                    wrote = 0
                gap = True
                off += n
        if wrote:
            idx.write('%016x %x %x\n' % (b0, wrote, start))
        regions += 1
    nxt = base + (size if size else 4096)
    addr = nxt if nxt > addr else addr + 4096
idx.close()
mf.close()
print('regions', regions, 'bytes', total)
k32.CloseHandle(h)
