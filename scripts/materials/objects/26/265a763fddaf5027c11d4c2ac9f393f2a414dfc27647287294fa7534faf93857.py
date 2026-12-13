"""Check actual hidden-to-expanded EDIT scrolling without writing any ISO."""
import ctypes as ct
from ctypes import wintypes as wt
import json
from pathlib import Path
import sys
import time
WORK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORK / 'gui_tool_v130'))
from gui_harness import Gui, user

class ScrollInfo(ct.Structure):
    _fields_ = [('size', wt.UINT), ('mask', wt.UINT), ('minimum', ct.c_int), ('maximum', ct.c_int), ('page', wt.UINT), ('position', ct.c_int), ('track_position', ct.c_int)]

def info(handle):
    scroll = ScrollInfo(ct.sizeof(ScrollInfo), 23)
    user.GetScrollInfo(handle, 1, ct.byref(scroll))
    return dict(line_count=user.SendMessageW(handle, 186, 0, 0), first_line=user.SendMessageW(handle, 206, 0, 0), minimum=scroll.minimum, maximum=scroll.maximum, page=scroll.page, position=scroll.position)

def main():
    out = WORK / 'gui_probe_v130_log'
    out.mkdir(exist_ok=False)
    gui = Gui(WORK / 'gui_build_v130_b/Jewelic_Nightmare_SC_Patcher.exe')
    try:
        text = (WORK / 'gui_tests_v130_c/界面保存的日志.txt').read_text('utf-8-sig')
        value = ct.create_unicode_buffer(text)
        user.SendMessageW(gui.controls[1010], 12, 0, ct.addressof(value))
        user.SendMessageW(gui.controls[1010], 177, len(text), len(text))
        user.SendMessageW(gui.controls[1010], 183, 0, 0)
        hidden = info(gui.controls[1010])
        user.SendMessageW(user.GetDlgItem(gui.hwnd, 1012), 245, 0, 0)
        time.sleep(0.4)
        expanded = info(gui.controls[1010])
        gui.screenshot(out / '展开日志.png')
        user.SendMessageW(gui.controls[1010], 182, 0, 10000)
        after_scroll = info(gui.controls[1010])
        gui.screenshot(out / '滚动到底.png')
        proof = dict(hidden=hidden, expanded=expanded, after_scroll=after_scroll)
        proof['scrolling_works'] = after_scroll['first_line'] > expanded['first_line']
        (out / 'proof.json').write_text(json.dumps(proof, indent=2), encoding='utf-8')
        print(json.dumps(proof, indent=2))
    finally:
        gui.close()
if __name__ == '__main__':
    main()
