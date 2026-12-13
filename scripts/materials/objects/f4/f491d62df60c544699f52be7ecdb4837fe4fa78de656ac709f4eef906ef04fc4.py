"""Inspect only this project's native file chooser; never launch a game."""
import _ptp_source_config_af7950bb33 as _ptp_config
import ctypes as ct
from ctypes import wintypes as wt
import json
from pathlib import Path
import sys
import time
WORK = Path(_ptp_config.value('input_5af5402a33'))
sys.path.insert(0, str(WORK / 'gui_tool_v130'))
from gui_harness import Gui, user, ENUMPROC
from PIL import ImageGrab

def label(hwnd):
    length = user.SendMessageW(hwnd, 14, 0, 0)
    buffer = ct.create_unicode_buffer(min(length, 32000) + 1)
    user.SendMessageW(hwnd, 13, len(buffer), ct.addressof(buffer))
    return buffer.value

def controls(hwnd):
    rows = []

    @ENUMPROC
    def child(handle, _):
        name = ct.create_unicode_buffer(200)
        user.GetClassNameW(handle, name, len(name))
        rows.append(dict(handle=handle, id=user.GetDlgCtrlID(handle), cls=name.value, text=label(handle)[:250], visible=bool(user.IsWindowVisible(handle))))
        return True
    user.EnumChildWindows(hwnd, child, 0)
    return rows

def main():
    out = WORK / 'gui_probe_v130_dialog'
    out.mkdir(exist_ok=False)
    gui = Gui(WORK / 'gui_build_v130_b/Jewelic_Nightmare_SC_Patcher.exe')
    dialog = None
    try:
        gui.screenshot(out / '初始.png')
        user.PostMessageW(gui.hwnd, 273, 1003, gui.controls[1003])
        time.sleep(2)
        title = '选择原版 Jewelic Nightmare 日版 ISO（ULJM06326）'
        dialog = user.FindWindowW('#32770', title)
        assert dialog
        before = controls(dialog)
        edits = [row for row in before if row['cls'] == 'Edit' and row['id'] in (1001, 1148)]
        assert len(edits) == 1, edits
        target = WORK / 'gui_tests_v130_b/测试原版.iso'
        value = ct.create_unicode_buffer(str(target))
        user.SendMessageW(edits[0]['handle'], 12, 0, ct.addressof(value))
        entered = controls(dialog)
        user.PostMessageW(dialog, 273, 1, 0)
        time.sleep(2)
        source = gui.text(1001)
        alive = bool(user.FindWindowW('#32770', title))
        after = controls(dialog) if alive else []
        ImageGrab.grab().save(out / '确认之后.png')
        data = dict(before=before, entered=entered, after=after, source=source, expected=str(target), dialog_alive=alive)
        (out / 'probe.json').write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps(data, ensure_ascii=True, indent=2))
    finally:
        if dialog and user.FindWindowW('#32770', '选择原版 Jewelic Nightmare 日版 ISO（ULJM06326）'):
            user.PostMessageW(dialog, 273, 2, 0)
            time.sleep(0.5)
        gui.close()
if __name__ == '__main__':
    main()
