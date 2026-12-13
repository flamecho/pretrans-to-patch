"""Diagnose native mixed-script GDI substitutions without changing glyphs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import ctypes as C
import json
import sys
from fontTools.ttLib import TTFont
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK))
from native_gdi_preview import *
p = WORK / 'font-previews-v2/GrimmDC-Sans-Sample.otf'
assert add_font(str(p), 16, None) > 0
try:
    n = NativeFonts()
    for text in ['…', '……', '「世界……」', 'Aa，。！？——']:
        image, edge, audit = n.render('GrimmDC Sans Sample', 20, text)
        dest = WORK / 'font-previews-v2' / f'punctuation-{len(text)}-{ord(text[0])}.png'
        image.resize((image.width * 8, image.height * 8), Image.Resampling.NEAREST).save(dest)
        print(text, image.getbbox(), str(dest), audit)
    font = n.font('GrimmDC Sans Sample', 20)
    dc = create_dc(None)
    old = select_object(dc, n.handle(font))
    f = TTFont(p)
    text = '…，。！？—'
    indices = (C.c_uint16 * len(text))()
    assert get_indices(dc, text, len(text), indices, 1) != 4294967295
    glyph_outline = api('GetGlyphOutlineW', UINT, HANDLE, UINT, UINT, PTR, UINT, PTR, PTR)
    matrix = C.create_string_buffer(bytes.fromhex('00000100000000000000000000000100'))
    for char, index in zip(text, indices):
        out = C.create_string_buffer(20)
        result = glyph_outline(dc, ord(char), 0, out, 0, None, matrix)
        print('METRIC', char, index, 'expected', f.getGlyphID(f.getBestCmap()[ord(char)]), 'metric', struct.unpack('<IIiihh', out.raw), 'result', result)
    select_object(dc, old)
    delete_dc(dc)
    delete_object(n.handle(font))
finally:
    assert remove_font(str(p), 16, None)
