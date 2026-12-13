"""桌面区域截屏（BitBlt），用于 DirectDraw 窗口。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import ctypes, ctypes.wintypes as wt, sys, struct
u32 = ctypes.WinDLL('user32', use_last_error=True)
g32 = ctypes.WinDLL('gdi32', use_last_error=True)
x, y, w, h, out = (int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
sd = u32.GetDC(0)
mdc = g32.CreateCompatibleDC(sd)
bmp = g32.CreateCompatibleBitmap(sd, w, h)
g32.SelectObject(mdc, bmp)
g32.BitBlt(mdc, 0, 0, w, h, sd, x, y, 13369376)

class BIH(ctypes.Structure):
    _fields_ = [('biSize', wt.DWORD), ('biWidth', wt.LONG), ('biHeight', wt.LONG), ('biPlanes', wt.WORD), ('biBitCount', wt.WORD), ('biCompression', wt.DWORD), ('biSizeImage', wt.DWORD), ('biXPelsPerMeter', wt.LONG), ('biYPelsPerMeter', wt.LONG), ('biClrUsed', wt.DWORD), ('biClrImportant', wt.DWORD)]
bi = BIH(ctypes.sizeof(BIH), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
buf = ctypes.create_string_buffer(w * h * 4)
g32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
hdr = b'BM' + struct.pack('<IHHI', 14 + 40 + len(buf.raw), 0, 0, 54) + struct.pack('<IiiHHIIiiII', 40, w, -h, 1, 32, 0, len(buf.raw), 0, 0, 0, 0)
open(out, 'wb').write(hdr + buf.raw)
print('saved', out, w, h)
