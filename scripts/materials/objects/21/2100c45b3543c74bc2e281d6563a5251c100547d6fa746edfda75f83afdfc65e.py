"""窗口工具：列窗口 / 截图 / 发送按键 / 点击（Windows user32）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import ctypes, ctypes.wintypes as wt, sys, time, os
u32 = ctypes.WinDLL('user32', use_last_error=True)
g32 = ctypes.WinDLL('gdi32', use_last_error=True)

def wins(pid):
    res = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(h, l):
        p = wt.DWORD()
        u32.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid:
            cls = ctypes.create_unicode_buffer(256)
            u32.GetClassNameW(h, cls, 256)
            tl = ctypes.create_unicode_buffer(512)
            u32.GetWindowTextW(h, tl, 512)
            r = wt.RECT()
            u32.GetWindowRect(h, ctypes.byref(r))
            vis = u32.IsWindowVisible(h)
            res.append((h, cls.value, tl.value, r.left, r.top, r.right, r.bottom, vis))
        return True
    u32.EnumWindows(cb, 0)
    return res

def shot(hwnd, path):
    r = wt.RECT()
    u32.GetWindowRect(hwnd, ctypes.byref(r))
    w, hgt = (r.right - r.left, r.bottom - r.top)
    hdc = u32.GetWindowDC(hwnd)
    mdc = g32.CreateCompatibleDC(hdc)
    bmp = g32.CreateCompatibleBitmap(hdc, w, hgt)
    g32.SelectObject(mdc, bmp)
    u32.PrintWindow(hwnd, mdc, 0)

    class BIH(ctypes.Structure):
        _fields_ = [('biSize', wt.DWORD), ('biWidth', wt.LONG), ('biHeight', wt.LONG), ('biPlanes', wt.WORD), ('biBitCount', wt.WORD), ('biCompression', wt.DWORD), ('biSizeImage', wt.DWORD), ('biXPelsPerMeter', wt.LONG), ('biYPelsPerMeter', wt.LONG), ('biClrUsed', wt.DWORD), ('biClrImportant', wt.DWORD)]
    bi = BIH(ctypes.sizeof(BIH), w, -hgt, 1, 32, 0, 0, 0, 0, 0, 0)
    buf = ctypes.create_string_buffer(w * hgt * 4)
    g32.GetDIBits(mdc, bmp, 0, hgt, buf, ctypes.byref(bi), 0)
    import struct
    hdr = b'BM' + struct.pack('<IHHI', 14 + 40 + len(buf.raw), 0, 0, 54) + struct.pack('<IiiHHIIiiII', 40, w, -hgt, 1, 32, 0, len(buf.raw), 0, 0, 0, 0)
    open(path, 'wb').write(hdr + buf.raw)
    g32.DeleteObject(bmp)
    g32.DeleteDC(mdc)
    u32.ReleaseDC(hwnd, hdc)
    return (w, hgt)

def key(vk, up=False):
    u32.keybd_event(vk, 0, 2 if up else 0, 0)

def press(vk, hold=0.05):
    key(vk)
    time.sleep(hold)
    key(vk, True)

def click(hwnd, x, y):
    r = wt.RECT()
    u32.GetWindowRect(hwnd, ctypes.byref(r))
    u32.SetForegroundWindow(hwnd)
    time.sleep(0.2)
    u32.SetCursorPos(r.left + x, r.top + y)
    time.sleep(0.1)
    u32.mouse_event(2, 0, 0, 0, 0)
    time.sleep(0.05)
    u32.mouse_event(4, 0, 0, 0, 0)
if __name__ == '__main__':
    pid = int(sys.argv[1])
    cmd = sys.argv[2]
    if cmd == 'list':
        for h, c, t, l, tp, rr, b, v in wins(pid):
            print(h, v, repr(c), repr(t), (l, tp, rr - l, b - tp))
    elif cmd == 'shot':
        hwnd = int(sys.argv[3], 0)
        print(shot(hwnd, sys.argv[4]))
    elif cmd == 'key':
        for h, c, t, l, tp, rr, b, v in wins(pid):
            if v and t:
                u32.SetForegroundWindow(h)
                break
        time.sleep(0.3)
        for _ in range(int(sys.argv[3])):
            press(13)
            time.sleep(float(sys.argv[4]) if len(sys.argv) > 4 else 0.6)
        print('sent')
    elif cmd == 'click':
        hwnd = int(sys.argv[3], 0)
        x = int(sys.argv[4])
        y = int(sys.argv[5])
        click(hwnd, x, y)
        print('clicked')
