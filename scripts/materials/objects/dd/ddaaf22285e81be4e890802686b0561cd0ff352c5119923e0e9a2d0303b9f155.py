raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import ctypes, ctypes.wintypes as wt, time, os, sys, struct, zlib
GAMEDIR = _ptp_config.value('input_d2e6d7665e')
EXE = sys.argv[2] if len(sys.argv) > 2 else os.path.join(GAMEDIR, 'OmegaVampire.exe')
WAIT = float(sys.argv[1]) if len(sys.argv) > 1 else 6.0
OUT = _ptp_config.value('input_e2b5e067d2')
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
MARK_ASCII = [b'MALIE_NAME', b'_ms_message', b'MALIE_', b'g_index', b'maliescenario']
MARK_U16 = ['g_index', 'MALIE_NAME', '守矢', '刑一', 'ヴァンパイア', 'オメガ', '源馬', '白狼']
MARK_U32 = [struct.pack('<I', 2147483666)]
ZLIB_HDRS = [b'x\x9c', b'x\x01', b'x\xda', b'x^', b'x^']

def launch():
    si = STARTUPINFOW()
    si.cb = ctypes.sizeof(si)
    pi = PROCESS_INFORMATION()
    cmd = ctypes.create_unicode_buffer('"%s"' % EXE)
    ok = k32.CreateProcessW(None, cmd, None, None, False, 0, None, GAMEDIR, ctypes.byref(si), ctypes.byref(pi))
    if not ok:
        print('CreateProcess failed', ctypes.get_last_error())
        sys.exit(1)
    print('launched pid', pi.dwProcessId, 'handle', pi.hProcess)
    return pi

def alive(h):
    code = wt.DWORD()
    k32.GetExitCodeProcess(h, ctypes.byref(code))
    return code.value == 259

def scan(h):
    addr = 0
    limit = 2147483648
    buf = ctypes.create_string_buffer(1 << 20)
    zfound = []
    regions = 0
    total = 0
    while addr < limit:
        mbi = MBI64()
        r = k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi))
        if not r:
            break
        base = mbi.BaseAddress
        size = mbi.RegionSize
        if mbi.State == MEM_COMMIT and (not mbi.Protect & (PAGE_GUARD | PAGE_NOACCESS)) and (size > 0):
            regions += 1
            off = 0
            chunk_start = None
            data = bytearray()
            while off < size:
                n = min(1 << 20, size - off)
                read = ctypes.c_size_t(0)
                ok = k32.ReadProcessMemory(h, ctypes.c_void_p(base + off), buf, n, ctypes.byref(read))
                if ok and read.value:
                    data += buf.raw[:read.value]
                    total += read.value
                    off += read.value
                else:
                    off += n
                    if data:
                        yield_scan(base, bytes(data), zfound)
                        data = bytearray()
                    continue
            if data:
                yield_scan(base, bytes(data), zfound)
        nxt = base + (size if size else 4096)
        addr = nxt if nxt > addr else addr + 4096
    print('regions scanned', regions, 'bytes read', total)
    return zfound

def yield_scan(base, data, zfound):
    hits = []
    for m in MARK_ASCII:
        i = data.find(m)
        if i >= 0:
            hits.append(('ascii', m, base + i))
    for s in MARK_U16:
        b = s.encode('utf-16-le')
        i = data.find(b)
        if i >= 0:
            hits.append(('u16', s, base + i))
    for m in MARK_U32:
        i = data.find(m)
        if i >= 0:
            hits.append(('u32', '80000012', base + i))
    if hits:
        first = min((h[2] for h in hits))
        rel = first - base
        snip = data[max(0, rel - 64):rel + 512]
        fn = os.path.join(OUT, 'hit_%08x.bin' % (first & 4294967295))
        open(fn, 'wb').write(snip)
        print('MARK', [h[1] if isinstance(h[1], str) else h[1].decode('latin1') for h in hits], 'at', hex(first), '-> saved', fn)
        print('     around:', snip[:80])
    for zh in ZLIB_HDRS:
        s0 = 0
        cnt = 0
        while True:
            p = data.find(zh, s0)
            if p < 0:
                break
            s0 = p + 1
            cnt += 1
            if cnt > 4:
                break
            try:
                o = zlib.decompressobj(15)
                out = o.decompress(data[p:p + (1 << 22)], 40000000)
                if len(out) > 1000000:
                    fn = os.path.join(OUT, 'zlib_%08x.bin' % (base + p & 4294967295))
                    open(fn, 'wb').write(out)
                    print('  ZLIB at', hex(base + p), '->', len(out), 'bytes saved', fn, 'head', out[:16].hex())
                    zfound.append((base + p, len(out), fn))
            except Exception:
                pass

def main():
    pi = launch()
    t0 = time.time()
    while time.time() - t0 < WAIT:
        time.sleep(0.5)
        if not alive(pi.hProcess):
            print('process exited early after %.1fs' % (time.time() - t0))
            break
    print('alive:', alive(pi.hProcess))
    print('=== scanning ===')
    zf = scan(pi.hProcess)
    print('zlib findings:', zf)
    k32.TerminateProcess(pi.hProcess, 0)
    k32.CloseHandle(pi.hProcess)
    k32.CloseHandle(pi.hThread)
    print('terminated')
main()
