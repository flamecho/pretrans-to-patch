"""起游戏（目录由 argv[1] 指定）-> 读窗口/控件文字并做 cp932 还原 -> dump 已加载的 .tpm 模块映像。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import ctypes, ctypes.wintypes as wt, subprocess, time, sys, os, struct
CWD = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.environ.get('VNTRANS_HOME', os.getcwd()), '_run_ginkoku', 'silverblue')
EXE = os.path.join(CWD, 'silverblue.exe')
OUT = os.path.join(os.environ.get('VNTRANS_HOME', os.getcwd()), _ptp_config.value('input_e3886f1326'), 'dump')
os.makedirs(OUT, exist_ok=True)
print('目录', CWD, '| exe 存在', os.path.exists(EXE), '| version.dll', os.path.exists(os.path.join(CWD, 'version.dll')))
u = ctypes.windll.user32
k32 = ctypes.WinDLL('kernel32', use_last_error=True)
CB = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
pr = subprocess.Popen([EXE], cwd=CWD)
print('pid', pr.pid, flush=True)
time.sleep(10)
if pr.poll() is not None:
    print('!! 退出 code=', pr.returncode)
    sys.exit(2)

def fix(s):
    try:
        return s.encode('gbk', errors='ignore').decode('cp932', errors='ignore')
    except Exception:
        return ''
res = []

@CB
def cb(h, l):
    p = ctypes.c_ulong()
    u.GetWindowThreadProcessId(h, ctypes.byref(p))
    if p.value == pr.pid:
        n = u.GetWindowTextLengthW(h)
        b = ctypes.create_unicode_buffer(n + 2)
        u.GetWindowTextW(h, b, n + 2)
        cls = ctypes.create_unicode_buffer(80)
        u.GetClassNameW(h, cls, 80)
        res.append((cls.value, b.value, u.IsWindowVisible(h)))

        @CB
        def cb2(h2, l2):
            n2 = u.GetWindowTextLengthW(h2)
            b2 = ctypes.create_unicode_buffer(n2 + 2)
            u.GetWindowTextW(h2, b2, n2 + 2)
            c2 = ctypes.create_unicode_buffer(80)
            u.GetClassNameW(h2, c2, 80)
            if b2.value:
                res.append((c2.value, b2.value, True))
            return True
        u.EnumChildWindows(h, cb2, None)
    return True
u.EnumWindows(cb, None)
print('窗口/控件文字:')
for c, t, v in res:
    print(f"  [{('V' if v else '-')}] {c:20s} | {t}")
    f = fix(t)
    if f and f != t:
        print(f'        cp932→ {f}')

class MODULEENTRY32(ctypes.Structure):
    _fields_ = [('dwSize', wt.DWORD), ('th32ModuleID', wt.DWORD), ('th32ProcessID', wt.DWORD), ('GlblcntUsage', wt.DWORD), ('ProccntUsage', wt.DWORD), ('modBaseAddr', ctypes.c_void_p), ('modBaseSize', wt.DWORD), ('hModule', wt.HMODULE), ('szModule', ctypes.c_char * 256), ('szExePath', ctypes.c_char * 260)]
snap = k32.CreateToolhelp32Snapshot(24, pr.pid)
me = MODULEENTRY32()
me.dwSize = ctypes.sizeof(MODULEENTRY32)
mods = []
if k32.Module32First(snap, ctypes.byref(me)):
    while True:
        mods.append((me.szModule.decode('mbcs', 'ignore'), me.modBaseAddr, me.modBaseSize))
        if not k32.Module32Next(snap, ctypes.byref(me)):
            break
k32.CloseHandle(snap)
print('模块数', len(mods))
tpms = [m for m in mods if m[0].lower().endswith(('.tpm',))]
print('tpm:', ', '.join((f'{n}@{hex(b or 0)}+{s}' for n, b, s in tpms)) or '（无）')
print('非系统 dll:', ', '.join((n for n, b, s in mods if not os.path.dirname(n) and n.lower().endswith('.dll') and (not n.isupper())))[:300])
h = k32.OpenProcess(1040, False, pr.pid)

def rd(addr, n):
    buf = ctypes.create_string_buffer(n)
    got = ctypes.c_size_t(0)
    ok = k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, n, ctypes.byref(got))
    return buf.raw[:got.value] if ok else b''
for nm, base, size in tpms:
    img = rd(base, size)
    p = os.path.join(OUT, os.path.basename(nm).lower().replace('.tpm', '') + '_mem.bin')
    open(p, 'wb').write(img)
    print('dump', nm, 'base', hex(base or 0), 'size', size, '读到', len(img), '->', os.path.basename(p))
    i = img.find(b' Encryption control block')
    print('  控制块字符串', hex(i) if i >= 0 else '未找到')
    if i >= 0:
        print('  后 48B', img[i + 25:i + 73].hex(' '))
    if len(img) > 512:
        pe = struct.unpack_from('<I', img, 60)[0]
        nsec = struct.unpack_from('<H', img, pe + 6)[0]
        opt = pe + 24
        for k in range(nsec):
            s = opt + 224 + 40 * k
            name = img[s:s + 8].rstrip(b'\x00').decode('latin1')
            vsz, va, rsz, ro = struct.unpack_from('<IIII', img, s + 8)
            ch = struct.unpack_from('<I', img, s + 36)[0]
            print(f'    {name:10s} VA={va:#08x} vsz={vsz:8d} raw={rsz:8d} ch={ch:#x}')
print('alive', pr.poll() is None)
pr.terminate()
