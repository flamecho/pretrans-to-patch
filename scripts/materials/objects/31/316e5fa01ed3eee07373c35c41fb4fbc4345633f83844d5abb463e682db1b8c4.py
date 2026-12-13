"""Capture the game's own CxDec programs from its initialized plugin.

The 32-bit thread calls only the original key generator. It allocates its own
argument/result buffer and copies generated machine code for offline extraction.
No executable or archive is modified on disk.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import argparse, ctypes as C, ctypes.wintypes as W, struct, json, hashlib
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32
from unicorn.x86_const import UC_X86_REG_ESP, UC_X86_REG_EAX
from codex_xp3 import XP3
WORK = Path(__file__).resolve().parent
K = C.WinDLL('kernel32', use_last_error=True)
UP = C.c_size_t
INVALID = C.c_void_p(-1).value

class PROCESSENTRY32W(C.Structure):
    _fields_ = [('dwSize', W.DWORD), ('cntUsage', W.DWORD), ('th32ProcessID', W.DWORD), ('th32DefaultHeapID', UP), ('th32ModuleID', W.DWORD), ('cntThreads', W.DWORD), ('th32ParentProcessID', W.DWORD), ('pcPriClassBase', W.LONG), ('dwFlags', W.DWORD), ('szExeFile', W.WCHAR * 260)]

class MODULEENTRY32W(C.Structure):
    _fields_ = [('dwSize', W.DWORD), ('th32ModuleID', W.DWORD), ('th32ProcessID', W.DWORD), ('GlblcntUsage', W.DWORD), ('ProccntUsage', W.DWORD), ('modBaseAddr', C.c_void_p), ('modBaseSize', W.DWORD), ('hModule', C.c_void_p), ('szModule', W.WCHAR * 256), ('szExePath', W.WCHAR * 260)]

def bind(name, result, *args):
    f = getattr(K, name)
    f.restype = result
    f.argtypes = list(args)
    return f
snapshot = bind('CreateToolhelp32Snapshot', C.c_void_p, W.DWORD, W.DWORD)
procfirst = bind('Process32FirstW', W.BOOL, C.c_void_p, C.POINTER(PROCESSENTRY32W))
procnext = bind('Process32NextW', W.BOOL, C.c_void_p, C.POINTER(PROCESSENTRY32W))
modfirst = bind('Module32FirstW', W.BOOL, C.c_void_p, C.POINTER(MODULEENTRY32W))
modnext = bind('Module32NextW', W.BOOL, C.c_void_p, C.POINTER(MODULEENTRY32W))
close = bind('CloseHandle', W.BOOL, C.c_void_p)
openproc = bind('OpenProcess', C.c_void_p, W.DWORD, W.BOOL, W.DWORD)
readmem = bind('ReadProcessMemory', W.BOOL, C.c_void_p, C.c_void_p, C.c_void_p, UP, C.POINTER(UP))
writemem = bind('WriteProcessMemory', W.BOOL, C.c_void_p, C.c_void_p, C.c_void_p, UP, C.POINTER(UP))
alloc = bind('VirtualAllocEx', C.c_void_p, C.c_void_p, C.c_void_p, UP, W.DWORD, W.DWORD)
free = bind('VirtualFreeEx', W.BOOL, C.c_void_p, C.c_void_p, UP, W.DWORD)
createthread = bind('CreateRemoteThread', C.c_void_p, C.c_void_p, C.c_void_p, UP, C.c_void_p, C.c_void_p, W.DWORD, C.POINTER(W.DWORD))
wait = bind('WaitForSingleObject', W.DWORD, C.c_void_p, W.DWORD)
exitcode = bind('GetExitCodeThread', W.BOOL, C.c_void_p, C.POINTER(W.DWORD))

def processes():
    h = snapshot(2, 0)
    if h == INVALID:
        raise C.WinError(C.get_last_error())
    e = PROCESSENTRY32W()
    e.dwSize = C.sizeof(e)
    out = []
    ok = procfirst(h, C.byref(e))
    while ok:
        if e.szExeFile.lower().startswith('hotokenser'):
            out.append((e.th32ProcessID, e.szExeFile))
        ok = procnext(h, C.byref(e))
    close(h)
    return out

def modules(pid):
    h = snapshot(24, pid)
    if h == INVALID:
        raise C.WinError(C.get_last_error())
    e = MODULEENTRY32W()
    e.dwSize = C.sizeof(e)
    out = []
    ok = modfirst(h, C.byref(e))
    while ok:
        out.append({'name': e.szModule, 'path': e.szExePath, 'base': e.modBaseAddr, 'size': e.modBaseSize})
        ok = modnext(h, C.byref(e))
    close(h)
    return out

class Process:

    def __init__(self, pid):
        self.h = openproc(1082, False, pid)
        if not self.h:
            raise C.WinError(C.get_last_error())

    def read(self, address, size):
        b = C.create_string_buffer(size)
        n = UP()
        if not readmem(self.h, address, b, size, C.byref(n)):
            raise C.WinError(C.get_last_error())
        assert n.value == size
        return b.raw

    def write(self, address, data):
        b = C.create_string_buffer(data)
        n = UP()
        if not writemem(self.h, address, b, len(data), C.byref(n)):
            raise C.WinError(C.get_last_error())
        assert n.value == len(data)

    def u32(self, address):
        return struct.unpack('<I', self.read(address, 4))[0]

    def call_xcode(self, method, obj, key):
        address = alloc(self.h, None, 4096, 12288, 64)
        if not address or address >= 4294967296:
            raise C.WinError(C.get_last_error())
        result = address + 256
        stub = b'h' + struct.pack('<I', result) + b'h' + struct.pack('<I', key) + b'\xb9' + struct.pack('<I', obj) + b'\xb8' + struct.pack('<I', method) + b'\xff\xd01\xc0\xc2\x04\x00'
        self.write(address, stub)
        self.write(result, b'\x00' * 16)
        tid = W.DWORD()
        thread = createthread(self.h, None, 0, address, None, 0, C.byref(tid))
        if not thread:
            free(self.h, address, 0, 32768)
            raise C.WinError(C.get_last_error())
        status = wait(thread, 10000)
        if status != 0:
            close(thread)
            raise RuntimeError(f'Key generator did not return: wait={status}; allocation retained at {address:#x}')
        code = W.DWORD()
        exitcode(thread, C.byref(code))
        close(thread)
        if code.value != 0:
            free(self.h, address, 0, 32768)
            raise RuntimeError(f'Key generator thread exception: {code.value:#x}')
        output = self.read(result, 16)
        free(self.h, address, 0, 32768)
        return output

    def close(self):
        close(self.h)

def execute_program(code, code_address, control, control_address, arg):
    u = Uc(UC_ARCH_X86, UC_MODE_32)
    regions = {}
    for addr, data in [(code_address, code), (control_address, control)]:
        low = addr & ~4095
        high = addr + len(data) + 4095 & ~4095
        for page in range(low, high, 4096):
            if page not in regions:
                u.mem_map(page, 4096)
                regions[page] = True
        u.mem_write(addr, data)
    u.mem_map(268435456, 65536)
    u.mem_map(3735879680, 4096)
    sp = 268468224
    u.mem_write(sp, struct.pack('<II', 3735879680, arg & 4294967295))
    u.reg_write(UC_X86_REG_ESP, sp)
    u.emu_start(code_address, 3735879680, count=10000)
    assert u.reg_read(UC_X86_REG_ESP) in (sp + 4, sp + 8)
    return u.reg_read(UC_X86_REG_EAX)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--probe', action='store_true')
    ap.add_argument('--pid', type=int)
    ap.add_argument('--game', type=Path, default=Path(_ptp_config.value('input_1f69d2fd27')))
    args = ap.parse_args()
    found = []
    for pid, name in processes():
        try:
            mods = modules(pid)
            plugin = next((m for m in mods if m['name'].lower() == 'hotokenser.tpm'), None)
            print('process', pid, name, 'plugin', plugin, flush=True)
            if plugin and (args.pid is None or args.pid == pid):
                found.append((pid, plugin))
        except OSError as e:
            print('process probe', pid, str(e), flush=True)
    if args.probe:
        return
    if len(found) != 1:
        raise SystemExit(f'Expected one initialized game process, found {len(found)}. Start game to title first.')
    pid, plugin = found[0]
    proc = Process(pid)
    base = plugin['base']
    obj = proc.u32(base + 226352)
    control_address = proc.u32(base + 226504)
    if not obj or not control_address:
        raise SystemExit('Plugin has not initialized its key generator; wait for title screen.')
    method = base + 4304
    control = proc.read(control_address, 4096)
    by_seed = {}
    for archive in ('data', 'fgimage', 'voice'):
        xp = XP3(args.game / f'{archive}.xp3')
        for e in xp.entries.values():
            if not e['size_matches']:
                continue
            h = e['adlr']
            for key in (h, (h >> 16 ^ h) & 4294967295):
                by_seed.setdefault(key & 127, key)
    captures = []
    for seed, key in sorted(by_seed.items()):
        output = proc.call_xcode(method, obj, key)
        code_address = proc.u32(obj + 4 + 4 * seed)
        if not code_address:
            raise RuntimeError(f'Generator cache missing seed {seed}')
        code = proc.read(code_address, 128)
        r1 = execute_program(code, code_address, control, control_address, key >> 7)
        r2 = execute_program(code, code_address, control, control_address, ~(key >> 7) & 4294967295)
        k1, k2 = (r2 >> 16, r2 & 65535)
        if k1 == k2:
            k2 += 1
        expected = struct.pack('<II', k1, k2) + bytes([r1 >> 8 & 255, r1 >> 16 & 255, r1 & 255 or 1])
        assert output[:11] == expected, (seed, output.hex(), expected.hex())
        captures.append({'seed': seed, 'key': key, 'address': code_address, 'code': code.hex(), 'result': output.hex()})
        if len(captures) % 16 == 0:
            print('verified original programs', len(captures), '/', len(by_seed), flush=True)
    bundle = {'pid': pid, 'plugin': plugin, 'generator': method, 'object': obj, 'plugin_sha256': hashlib.sha256(Path(plugin['path']).read_bytes()).hexdigest(), 'control_address': control_address, 'control': control.hex(), 'mask': 330, 'offset': 558, 'programs': captures}
    (WORK / 'runtime_programs.json').write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding='utf-8')
    proc.close()
    print('Captured and verified', len(captures), 'programs for offline extraction.', flush=True)
if __name__ == '__main__':
    main()
