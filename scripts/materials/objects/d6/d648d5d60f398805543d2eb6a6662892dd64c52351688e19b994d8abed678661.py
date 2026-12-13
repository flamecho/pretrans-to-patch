"""Check actual translated glyphs against the native 20px GDI text cell."""
from collections import Counter
import ctypes as C
import hashlib
import json
from pathlib import Path
import struct
import sys
import unicodedata
WORK = Path(__file__).resolve().parent
REPORT = WORK.parent / '解析报告/GrimmDC_PC_汉化_20261206'
FONT = WORK / 'patch-payload/fonts/GrimmDC-SourceHanSansSC-Regular.otf'
FACE = 'GrimmDC Source Han Sans SC'
FONT_SIZE = 20
CELL_HEIGHT = 20
CANVAS_HEIGHT = 80
TEXT_Y = 20
import json as _json

def jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding='utf8').splitlines()]

def actual_characters():
    chars = set()
    corrections = {row['index']: row for row in jsonl(WORK / 'story-translation-corrections.jsonl')}
    for row in jsonl(WORK / 'story-translations-frozen.jsonl'):
        chars.update(corrections.get(row['index'], {}).get('translation_candidate_body', row.get('translation_candidate_body') or ''))
    for row in jsonl(WORK / 'notice-translation-candidates.jsonl'):
        chars.update(row.get('translation_candidate') or '')
    corrections_vm = {row['offset']: row for row in jsonl(WORK / 'vm-translation-corrections.jsonl')}
    for row in jsonl(WORK / 'vm-surface-translations-frozen.jsonl'):
        chars.update(corrections_vm.get(row['offset'], {}).get('translation_candidate', row.get('translation_candidate') or ''))
    chars.update('亨利艾塔绝对迷宫格林七把钥匙与乐园少女DirectorCut版花梨娱乐')
    return sorted((ch for ch in chars if unicodedata.category(ch) not in ('Cc', 'Cf')))

def bind(dll, name, restype, argtypes):
    fn = getattr(dll, name)
    fn.restype = restype
    fn.argtypes = argtypes
    return fn

def main():
    user = C.WinDLL('user32', use_last_error=True)
    gdi = C.WinDLL('gdi32', use_last_error=True)
    add_font = bind(gdi, 'AddFontResourceExW', C.c_int, [C.c_wchar_p, C.c_uint32, C.c_void_p])
    remove_font = bind(gdi, 'RemoveFontResourceExW', C.c_int, [C.c_wchar_p, C.c_uint32, C.c_void_p])
    create_dc = bind(gdi, 'CreateCompatibleDC', C.c_void_p, [C.c_void_p])
    delete_dc = bind(gdi, 'DeleteDC', C.c_int, [C.c_void_p])
    create_font = bind(gdi, 'CreateFontIndirectW', C.c_void_p, [C.c_void_p])
    delete_obj = bind(gdi, 'DeleteObject', C.c_int, [C.c_void_p])
    select_obj = bind(gdi, 'SelectObject', C.c_void_p, [C.c_void_p, C.c_void_p])
    set_bk_mode = bind(gdi, 'SetBkMode', C.c_int, [C.c_void_p, C.c_int])
    set_text_color = bind(gdi, 'SetTextColor', C.c_uint32, [C.c_void_p, C.c_uint32])
    text_out = bind(gdi, 'TextOutW', C.c_int, [C.c_void_p, C.c_int, C.c_int, C.c_wchar_p, C.c_int])
    create_dib = bind(gdi, 'CreateDIBSection', C.c_void_p, [C.c_void_p, C.c_void_p, C.c_uint32, C.POINTER(C.c_void_p), C.c_void_p, C.c_uint32])

    class LogFont(C.Structure):
        _fields_ = [('height', C.c_long), ('width', C.c_long), ('escapement', C.c_long), ('orientation', C.c_long), ('weight', C.c_long), ('italic', C.c_ubyte), ('underline', C.c_ubyte), ('strikeout', C.c_ubyte), ('charset', C.c_ubyte), ('out_precision', C.c_ubyte), ('clip_precision', C.c_ubyte), ('quality', C.c_ubyte), ('pitch_family', C.c_ubyte), ('face', C.c_wchar * 32)]

    class BitmapInfoHeader(C.Structure):
        _fields_ = [('size', C.c_uint32), ('width', C.c_long), ('height', C.c_long), ('planes', C.c_uint16), ('bit_count', C.c_uint16), ('compression', C.c_uint32), ('size_image', C.c_uint32), ('xppm', C.c_long), ('yppm', C.c_long), ('used', C.c_uint32), ('important', C.c_uint32)]

    class BitmapInfo(C.Structure):
        _fields_ = [('header', BitmapInfoHeader), ('colors', C.c_uint32 * 1)]
    chars = actual_characters()
    assert add_font(str(FONT), 16, None) > 0
    dc = create_dc(None)
    assert dc
    lf = LogFont()
    lf.height, lf.weight, lf.quality, lf.face = (-FONT_SIZE, 400, 5, FACE)
    font = create_font(C.byref(lf))
    assert font
    old_font = select_obj(dc, font)
    width = 64
    bitmap_info = BitmapInfo()
    bitmap_info.header = BitmapInfoHeader(40, width, -CANVAS_HEIGHT, 1, 32, 0, width * CANVAS_HEIGHT * 4, 0, 0, 0, 0)
    bits = C.c_void_p()
    bitmap = create_dib(dc, C.byref(bitmap_info), 0, C.byref(bits), None, 0)
    assert bitmap and bits
    old_bitmap = select_obj(dc, bitmap)
    set_bk_mode(dc, 1)
    set_text_color(dc, 16777215)
    out_of_cell = []
    bounds = []
    try:
        for char in chars:
            C.memset(bits, 0, width * CANVAS_HEIGHT * 4)
            assert text_out(dc, 8, TEXT_Y, char, len(char)), (char, C.get_last_error())
            raw = C.string_at(bits, width * CANVAS_HEIGHT * 4)
            rows = []
            for y in range(CANVAS_HEIGHT):
                coverage = 0
                for x in range(width):
                    blue, green, red, alpha = raw[(y * width + x) * 4:(y * width + x + 1) * 4]
                    coverage += max(red, green, blue)
                rows.append(coverage)
            ink = [y for y, coverage in enumerate(rows) if coverage]
            outside = [y for y in ink if not TEXT_Y <= y < TEXT_Y + CELL_HEIGHT]
            if outside:
                out_of_cell.append({'character': char, 'unicode': f'U+{ord(char):04X}', 'ink_rows': ink, 'outside_rows': outside, 'outside_coverage': sum((rows[y] for y in outside))})
            bounds.append({'character': char, 'unicode': f'U+{ord(char):04X}', 'top': min(ink) if ink else None, 'bottom': max(ink) if ink else None})
    finally:
        select_obj(dc, old_font)
        select_obj(dc, old_bitmap)
        delete_obj(bitmap)
        delete_obj(font)
        delete_dc(dc)
        assert remove_font(str(FONT), 16, None)
    result = {'font_sha256': hashlib.sha256(FONT.read_bytes()).hexdigest(), 'font_face': FACE, 'weight': 400, 'font_size_px': FONT_SIZE, 'cell_height_px': CELL_HEIGHT, 'test_canvas_height_px': CANVAS_HEIGHT, 'tested_actual_characters': len(chars), 'out_of_cell_count': len(out_of_cell), 'out_of_cell': out_of_cell, 'all_ink_within_native_cell': not out_of_cell, 'renderer': 'Windows GDI TextOutW in an 80px top-down DIB using the game LOGFONT parameters', 'game_launched': False, 'runtime_tested': False}
    (REPORT / 'actual-font-cell-bounds.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
